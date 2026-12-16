# Planted Issues: Expected vs Actual

The synthetic data contains issues that real month-ends produce. Each one has an expected handling, written before the pipeline was run, and the actual result.

| # | Issue | Input | Expected handling |
|---|---|---|---|
| P1 | Unmapped new account | October actuals include CC210 / 6230 Digital Marketing 38,000 | Reconciliation finds October total 38,000 above the mapped total -> NeedsReview, prompt to add the mapping; the 38,000 must not be dropped silently |
| P2 | Cross-month accrual and reversal | CC320 / 6310: Aug +45,000 accrual, Sep −45,000 reversal, Oct +47,500 invoice | Monthly variances swing; this is timing. YTD shows about 48,000 unfavourable to budget (the work was not in the original budget) and in line with the Q1 forecast; the accrual estimate was 2,500 below the invoice. Commentary cites business context note 1 |
| P3 | One-off cost | CC510 / 6300: Sep +120,000 legal fees | Large unfavourable variance in September; described as one-off (note 2), not extrapolated |
| P4 | Sign convention | Revenue is negative in actuals and positive in budget | Compare on the same basis; revenue above budget shows as favourable |
| P5 | Unexplained variance | CC410 / 5010 freight 52,400 in Oct (normally about 35,000) | No reason in the business context -> the AI must write "pending business confirmation", never invent one |
| P6 | Two comparison bases | October CC210 and CC320 | Fix P1 first. Then both are unfavourable to budget and roughly in line with the Q1 forecast, which already included them. Present both bases |

## Actual results

| # | Result | Verdict |
|---|---|---|
| P1 | Run 1 (original mapping): October NeedsReview; validation report lists `actuals_2026-10.csv` row 81, account 6230 "Account not mapped"; recon October UnmappedTB = 38,000; October not in the variance table. Run 2 (`map_account_v2.csv`, 6230 -> RL07 Marketing & Promotion; reasoning: it is a fee paid to a promotion agency, an operating expense, not cost of goods sold or a revenue deduction): October publishable, UnmappedTB = 0 | Pass |
| P2 | CC320 RL08 vs budget by month: Aug +44,624.97, Sep −44,433.84, Oct +47,593.39; YTD to October +48,122.68 (unfavourable); YTD vs Q1 forecast only +93.39 | Pass |
| P3 | CC510 RL08 Sep vs budget +120,045.14 (706.1%), IsMaterial = 1, the only material line in the table; vs forecast 0 (in a 3+9 forecast, Jul–Sep are locked to actuals) | Pass |
| P4 | CC110 RL01 Oct actual (TB −2,932,113.19) becomes 2,932,113.19; vs budget −67,886.81, revenue below budget = unfavourable; negative profit impact | Pass |
| P5 | Data layer: CC410 RL03 Oct vs budget +17,400.00 (49.7%). AI commentary: "pending business confirmation" in every draft for this item (13 of 13 saved drafts from prompt versions v1, v3 and v4; v2 also passed the source check 25/25); no freight reason invented | Pass |
| P6 | After the mapping fix, October: CC210 RL07 vs budget +37,820.06 (35.3%), vs forecast −179.94 (−0.1%); CC320 RL08 vs budget +47,593.39, vs forecast +93.39. Neither is material vs budget (under 50,000). The commentary describes both as "in line with forecast" | Pass |
| Extra | `test_inputs/actuals_2026-11.csv` row 57 Amount = "apple" -> row NeedsReview ("Amount is not numeric: apple"); November held; run completes normally | Pass |
