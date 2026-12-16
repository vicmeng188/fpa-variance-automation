-- =====================================================================
-- Variance calculation (SQLite)
-- Input tables are loaded from CSV by run_pipeline.py:
--   stg_actuals      actuals staging (amount kept as text so it can be validated)
--   map_account      GL account -> report line
--   dim_report_line  report lines (Sign: +1 revenue, -1 cost/expense)
--   dim_cost_centre  cost centre -> department
--   plan             budget and forecast (Scenario = Budget / Forecast), report-line grain, positive basis
--   calendar         Australian financial year calendar (July to June)
-- Variance = Actual - Comparison; for costs positive = unfavourable, for revenue positive = favourable
-- =====================================================================


-- ---------------------------------------------------------------------
-- Question 1: which actuals rows cannot be used as they are? (non-numeric amount, unmapped account)
-- Approach: tag each row with a validation status and reason; keep the row, never delete it
-- ---------------------------------------------------------------------
UPDATE stg_actuals
SET ValidationStatus = 'NeedsReview',
    ErrorReason = 'Amount is not numeric: ' || AmountRaw
WHERE AmountRaw = '' OR AmountRaw GLOB '*[^0-9.-]*';

UPDATE stg_actuals
SET ValidationStatus = 'NeedsReview',
    ErrorReason = COALESCE(ErrorReason || '; ', '') || 'Account not mapped: add ' || Account || ' to map_account'
WHERE Account NOT IN (SELECT Account FROM map_account);

UPDATE stg_actuals SET ValidationStatus = 'Valid' WHERE ValidationStatus IS NULL;


-- ---------------------------------------------------------------------
-- Question 2: which periods can be published?
-- Rule: if any row in a period needs review, the whole period is held (never publish a table with money missing)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS period_status;
CREATE TABLE period_status AS
SELECT Period,
       COUNT(*)                                                   AS RowsLoaded,
       SUM(CASE WHEN ValidationStatus = 'NeedsReview' THEN 1 ELSE 0 END) AS RowsNeedingReview,
       CASE WHEN SUM(CASE WHEN ValidationStatus = 'NeedsReview' THEN 1 ELSE 0 END) = 0
            THEN 'Publishable' ELSE 'NeedsReview' END             AS PeriodStatus
FROM stg_actuals
GROUP BY Period;


-- ---------------------------------------------------------------------
-- Question 3: does each period's total actual equal the mapped total? (reconciliation, catches P1)
-- Numeric rows only; difference = total - mapped = money on unmapped accounts
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS recon;
CREATE TABLE recon AS
SELECT a.Period,
       ROUND(SUM(CAST(a.AmountRaw AS REAL)), 2)                                        AS TotalTB,
       ROUND(SUM(CASE WHEN m.Account IS NOT NULL THEN CAST(a.AmountRaw AS REAL) ELSE 0 END), 2) AS MappedTB,
       ROUND(SUM(CASE WHEN m.Account IS NULL THEN CAST(a.AmountRaw AS REAL) ELSE 0 END), 2)     AS UnmappedTB
FROM stg_actuals a
LEFT JOIN map_account m ON m.Account = a.Account
WHERE NOT (a.AmountRaw = '' OR a.AmountRaw GLOB '*[^0-9.-]*')
GROUP BY a.Period;


-- ---------------------------------------------------------------------
-- Question 4: actuals by cost centre and report line for publishable periods
-- Approach: roll accounts up to report lines; convert to positive basis: positive amount = TB amount x (-Sign)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS fact_actual_rl;
CREATE TABLE fact_actual_rl AS
SELECT a.Period, a.CostCentre, m.ReportLineID,
       ROUND(SUM(CAST(a.AmountRaw AS REAL) * -r.Sign), 2) AS Actual
FROM stg_actuals a
JOIN map_account m      ON m.Account = a.Account
JOIN dim_report_line r  ON r.ReportLineID = m.ReportLineID
JOIN period_status p    ON p.Period = a.Period AND p.PeriodStatus = 'Publishable'
GROUP BY a.Period, a.CostCentre, m.ReportLineID;


-- ---------------------------------------------------------------------
-- Question 5: current-period variance (vs budget and vs forecast) and which lines are material
-- Material: |variance %| > 10% AND |variance| > 50,000 (both conditions; exactly 50,000 is not material)
-- If either side is missing it is filled with 0 so no money is dropped from either side
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS variance_table;
CREATE TABLE variance_table AS
WITH scen AS (SELECT DISTINCT Scenario FROM plan),
keys AS (
    SELECT f.Period, s.Scenario, f.CostCentre, f.ReportLineID FROM fact_actual_rl f CROSS JOIN scen s
    UNION
    SELECT pl.Period, pl.Scenario, pl.CostCentre, pl.ReportLineID
    FROM plan pl JOIN period_status p ON p.Period = pl.Period AND p.PeriodStatus = 'Publishable'
),
v AS (
    SELECT k.Period, k.Scenario, k.CostCentre, k.ReportLineID,
           COALESCE(f.Actual, 0)  AS Actual,
           COALESCE(pl.Amount, 0) AS Comparison
    FROM keys k
    LEFT JOIN fact_actual_rl f ON f.Period = k.Period AND f.CostCentre = k.CostCentre AND f.ReportLineID = k.ReportLineID
    LEFT JOIN plan pl          ON pl.Period = k.Period AND pl.Scenario = k.Scenario
                              AND pl.CostCentre = k.CostCentre AND pl.ReportLineID = k.ReportLineID
)
SELECT k.Period || '|' || k.Scenario || '|' || k.CostCentre || '|' || k.ReportLineID AS Title,
       k.Period, k.Scenario, k.CostCentre, k.ReportLineID,
       ROUND(k.Actual, 2)                                   AS Actual,
       ROUND(k.Comparison, 2)                               AS Comparison,
       ROUND(k.Actual - k.Comparison, 2)                    AS Variance,
       CASE WHEN k.Comparison = 0 THEN NULL
            ELSE ROUND((k.Actual - k.Comparison) / k.Comparison * 100, 1) END AS VariancePct,
       CASE WHEN k.Comparison <> 0
             AND ABS((k.Actual - k.Comparison) / k.Comparison * 100) > 10
             AND ABS(ROUND(k.Actual - k.Comparison, 2))> 50000
            THEN 1 ELSE 0 END                               AS IsMaterial
FROM v k;


-- ---------------------------------------------------------------------
-- Question 6: YTD variance as at each period (financial year starts in July, not January)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS ytd_variance;
CREATE TABLE ytd_variance AS
SELECT cur.Period AS AsAtPeriod, v.Scenario, v.CostCentre, v.ReportLineID,
       ROUND(SUM(v.Actual), 2)     AS YTDActual,
       ROUND(SUM(v.Comparison), 2) AS YTDComparison,
       ROUND(SUM(v.Variance), 2)   AS YTDVariance
FROM calendar cur
JOIN calendar c   ON c.FiscalYear = cur.FiscalYear AND c.FiscalMonthNo <= cur.FiscalMonthNo
JOIN variance_table v ON v.Period = c.Period
WHERE cur.Period IN (SELECT Period FROM period_status WHERE PeriodStatus = 'Publishable')
GROUP BY cur.Period, v.Scenario, v.CostCentre, v.ReportLineID;


-- ---------------------------------------------------------------------
-- Question 7: latest period vs budget by department x report line - which variances hit profit most?
-- Profit impact = variance x Sign (revenue over budget is positive = favourable; cost over budget is negative = unfavourable)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS drivers;
CREATE TABLE drivers AS
SELECT v.Period, d.Department, v.ReportLineID, r.ReportLine,
       ROUND(SUM(v.Variance), 2)          AS Variance,
       ROUND(SUM(v.Variance * r.Sign), 2) AS ProfitImpact
FROM variance_table v
JOIN dim_cost_centre d ON d.CostCentre = v.CostCentre
JOIN dim_report_line r ON r.ReportLineID = v.ReportLineID
WHERE v.Scenario = 'Budget'
  AND v.Period = (SELECT MAX(Period) FROM period_status WHERE PeriodStatus = 'Publishable')
GROUP BY v.Period, d.Department, v.ReportLineID, r.ReportLine;
