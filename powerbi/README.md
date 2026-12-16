# Power BI Report (local)

**This is a local Power BI Desktop report.** The Power Automate flow cannot refresh it. In production the same model would be published as a semantic model with scheduled cloud refresh, and the measures below would be defined once in it and shared by every report.

Source: `../sql/output/variance_table.csv` plus the dimension files in `../data/`.

The `.pbix` file is not included: its data model stores local file paths and cannot be fully reviewed before publishing. Everything needed to rebuild it is below: the model, every DAX measure, and the page layout.

## Model

Star schema with one fact table at the lowest grain and three dimensions. All relationships are one-to-many and filter in one direction, from dimension to fact.

```
dim_cost_centre ─┐
                 ├─< variance_table >── dim_report_line
dim_calendar ────┘
```

- **variance_table** (fact): Period (month-start date), Scenario, CostCentre, ReportLineID, Actual, Comparison, Variance, VariancePct, IsMaterial
- **dim_calendar**: built in DAX, one row per day for FY2027, marked as the date table; FiscalYear, FiscalMonthNo (July = 1), MonthLabel (`yyyy-mm`). Daily grain is needed for time-intelligence functions such as `DATESYTD`.
- **dim_cost_centre**: cost centre -> department
- **dim_report_line**: report line name, section, sort order, Sign

Two design decisions:
- The SQL outputs `ytd_variance` and `drivers` are **not** loaded. They are pre-aggregated results, so loading them would duplicate logic and they would not respond to slicers. YTD and drivers are DAX measures, and the SQL tables are used only for tie-out.
- Auto date/time is switched off: its hierarchy labels July as "Qtr 3" (calendar quarter), which is wrong for an Australian financial year.

```dax
dim_calendar =
ADDCOLUMNS(
    CALENDAR(DATE(2026, 7, 1), DATE(2027, 6, 30)),
    "FiscalYear", "FY" & (YEAR([Date]) + IF(MONTH([Date]) >= 7, 1, 0)),
    "FiscalMonthNo", MOD(MONTH([Date]) - 7, 12) + 1,
    "MonthLabel", FORMAT([Date], "yyyy-mm")
)
```

## Measures

A trap worth noting: the fact table holds each actual **twice**, once in the Budget row and once in the Forecast row. A plain `SUM(Actual)` returns 68,591,431.56, which is double the true 34,295,715.78. So the measures lock the scenario with `CALCULATE`.

```dax
Actual Amt        = CALCULATE(SUM(variance_table[Actual]), variance_table[Scenario] = "Budget")
Budget Amt        = CALCULATE(SUM(variance_table[Comparison]), variance_table[Scenario] = "Budget")
Forecast Amt      = CALCULATE(SUM(variance_table[Comparison]), variance_table[Scenario] = "Forecast")

Var vs Budget     = [Actual Amt] - [Budget Amt]
Var % vs Budget   = DIVIDE([Var vs Budget], [Budget Amt])
Var vs Forecast   = [Actual Amt] - [Forecast Amt]
Var % vs Forecast = DIVIDE([Var vs Forecast], [Forecast Amt])

Actual YTD        = CALCULATE([Actual Amt], DATESYTD(dim_calendar[Date], "6/30"))
Budget YTD        = CALCULATE([Budget Amt], DATESYTD(dim_calendar[Date], "6/30"))
Var YTD vs Budget = [Actual YTD] - [Budget YTD]

Actual PM         = CALCULATE([Actual Amt], PREVIOUSMONTH(dim_calendar[Date]))
Actual MoM        = [Actual Amt] - [Actual PM]

-- Profit impact: variance x Sign per report line, then summed (positive = favourable).
-- Summing raw variances across revenue and cost lines has no business meaning; this does.
Profit Impact vs Budget     = SUMX(dim_report_line, [Var vs Budget] * dim_report_line[Sign])
Profit Impact vs Forecast   = SUMX(dim_report_line, [Var vs Forecast] * dim_report_line[Sign])
Profit Impact YTD vs Budget = SUMX(dim_report_line, [Var YTD vs Budget] * dim_report_line[Sign])

Fav/Unfav vs Budget =
VAR pi = [Profit Impact vs Budget]
RETURN IF(ISBLANK(pi), BLANK(),            -- blank when there is no data, so empty combinations don't appear as rows
          SWITCH(TRUE(), pi > 0, "Favourable", pi < 0, "Unfavourable", "On budget"))

Row Count      = COUNTROWS(variance_table)
-- Returns 0 rather than blank; used on a card only (in a table it would create rows for empty combinations)
Material Lines = COALESCE(CALCULATE(COUNTROWS(variance_table), variance_table[IsMaterial] = 1,
                                    variance_table[Scenario] = "Budget"), 0)

Bar Colour PI vs Budget = IF([Profit Impact vs Budget] < 0, "#D64550", "#2E8B57")
```

## Report pages

**Management.** Slicers for month (single select) and department. Four KPI cards: profit impact vs budget (month), vs forecast (month), vs budget (YTD), and material variances. Below them: profit impact by report line, sorted, red/green, as the drivers chart; profit impact by department; and monthly profit impact Jul–Oct. The monthly chart is excluded from the month slicer through Edit interactions so the trend always shows.

**Exceptions.** Period control (rows loaded, rows needing review, status), reconciliation (total, mapped, unmapped), rows needing review (the "apple" row), known GL items (accrual, reversal, invoice, one-off legal fees, the 6230 campaign, freight invoice), and material variances. A note records that account 6230 was unmapped in October and has since been mapped. These tables are deliberately not related to the model: they are small, read row by row, and do not need to respond to slicers.

## Tie-out to SQL

Every expected value was calculated in Python from the SQL output before being compared with Power BI.

| Check | Power BI | Matches SQL |
|---|---|---|
| Actual / Budget / Forecast, all periods | 34,295,715.78 / 34,035,200.00 / 34,281,194.78 | ✅ |
| Oct 2026 CC320 RL08 vs budget | 66,593.39 / 19,000.00 / +47,593.39 / 250.49% | ✅ |
| CC320 RL08 YTD to October | 124,122.68 / 76,000.00 / +48,122.68 | ✅ |
| Oct 2026 CC110 RL01 vs budget | −67,886.81, Unfavourable | ✅ |
| Sep 2026 CC510 RL08 vs budget | +120,045.14 / 706.15% (SQL stores 706.1 at 1 dp) | ✅ |
| Row count / material lines | 416 / 1 | ✅ |
| Profit impact vs budget, Jul / Aug / Sep / Oct | −94,972.54 / −98,778.27 / +9,117.09 / −182,064.14 | ✅ |
| Profit impact YTD vs budget, October | −366,697.86 | ✅ |
| Profit impact vs forecast, October | −96,564.14 | ✅ |
| Profit impact by department, October | sums to −182,064.14 | ✅ |

Two observations from the report:
- **September is favourable overall (+9.1K) but contains a material −120K line.** Large items can offset each other in a total, and the material variance card catches this.
- **September is 0.00 vs forecast** because a 3+9 forecast locks July–September to actuals.
