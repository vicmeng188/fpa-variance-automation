# SQL Tie-Out and Tests

`variance.sql` answers seven business questions in order: which rows can't be used, which periods can be published, does the reconciliation balance, what are actuals by report line, what are the current-period variances and which are material, what is YTD, and which variances drive profit.

## Independent tie-out (E1–E4)

Before trusting the SQL, the expected answers were worked out by hand in Excel with SUMIFS and VLOOKUP. `run_pipeline.py` checks the SQL against them on every run.

Positive basis; variance = actual − comparison.

| # | Question | Expected | SQL |
|---|---|---|---|
| E1 | October total actuals − mapped actuals | +38,000 with the original mapping (account 6230); 0 after the fix | ✅ |
| E2 | October CC320 RL08 actual vs budget 19,000 | 66,593.39; +47,593.39 (unfavourable). About 250% over, but under 50,000, so not material | ✅ |
| E3 | YTD Jul–Oct CC320 RL08 actual vs budget | budget 76,000; actual 124,122.68; +48,122.68 (unfavourable) | ✅ |
| E4 | October CC110 RL01 actual vs budget 3,000,000 | 2,932,113.19; −67,886.81 (unfavourable) | ✅ |

The first hand calculation of E3 was wrong in two ways, and the SQL caught both. Only account 6310 had been summed, although report line RL08 also includes 6300 legal fees. The sign was also reversed (budget − actual). Two independent methods disagreeing is the point of a tie-out.

A second independent check: a separate query for report line RL08 in October, written without looking at `variance.sql`, matched all five cost centres (for example CC320: 66,593.39 / 19,000 / 47,593.39 / 250.5%).

## Materiality boundary fix

**Bug:** `ABS(k.Actual - k.Comparison) > 50000` compared floating-point numbers directly. `SELECT ABS(115447.63 - 65447.63) > 50000;` returns 1. The value displays as 50000.0, but it is stored as slightly more than 50,000, which breaks the rule that exactly 50,000 is not material.

**Fix:** round to cents before comparing: `ABS(ROUND(k.Actual - k.Comparison, 2)) > 50000`.

| # | Actual | Comparison | Variance | Expected IsMaterial | Result |
|---|---|---|---|---|---|
| B1 | 115,447.63 | 65,447.63 | exactly 50,000.00 | 0 | 0 ✅ |
| B2 | 115,447.64 | 65,447.63 | 50,000.01 (about 76%) | 1 | 1 ✅ |

Regression: after the fix the full pipeline still produces 416 rows, identical to before, with E1–E4 all agreeing and 1 material line.

## Outputs (`output/`, from the run with `map_account_v2.csv`)

| File | Rows | Notes |
|---|---|---|
| `variance_table.csv` | 416 | 4 months x 2 scenarios; loaded into the SharePoint list the approval flow reads |
| `period_status.csv` | 5 | Jul–Oct publishable; Nov NeedsReview |
| `recon.csv` | 5 | UnmappedTB = 0 for every month after the mapping fix |
| `validation_report.csv` | 1 | the "apple" row |
| `ytd_variance.csv` | 416 | cumulative from July, as at each month |
| `drivers.csv` | 32 | October vs budget by department x report line, with ProfitImpact |
