# Variance Commentary – October 2026 (vs Budget and Q1 Forecast)

- AI draft: prompt v4, run 4 (`results/run_v4.jsonl`), claude-sonnet-5-5. All 7 automated checks passed (25/25 across 5 runs).
- Human revision: reviewed and approved by Vic on 2026-12-15. The wording of the additions was drafted with Claude.
- Additions made by the reviewer are shown in **bold**. Everything else is the unedited AI draft.
- Scope: cost centre × report line items with |variance vs budget| ≥ 15,000. Figures are calculated in SQL/Python; the model only quotes them.

| Item | AI draft | Human revision |
|---|---|---|
| V1 | Pharmacy Sales – Gross Sales: Actual of 2,932,113.19 is -67,886.81 (-2.3%) unfavourable to both budget and forecast. Reason: pending business confirmation. | Pharmacy Sales – Gross Sales: Actual of 2,932,113.19 is -67,886.81 (-2.3%) unfavourable to both budget and forecast. Reason: pending business confirmation**; Commercial Finance to confirm drivers with the Pharmacy Sales lead by working day 5.** |
| V2 | Regulatory Affairs – Professional Fees: Actual of 66,593.39 is +47,593.39 (+250.5%) unfavourable to budget and in line with forecast (+93.39, +0.1%). Reason: RegPath Consulting supported the TGA submission in August, work that was not in the original budget and was added in the Q1 reforecast, and the invoice arrived in October after the August accrual had been reversed in September. | (AI draft unchanged) **This is a known, timing-related item already reflected in the forecast; no action required.** |
| V3 | Brand Marketing – Marketing & Promotion: Actual of 144,820.06 is +37,820.06 (+35.3%) unfavourable to budget and in line with forecast (-179.94, -0.1%). Reason: an HCP digital education campaign ran in October and was approved in the Q1 reforecast. | (AI draft unchanged) **Approved spend already reflected in the forecast; no action required.** |
| V4 | Hospital Sales – Gross Sales: Actual of 1,426,865.24 is +26,865.24 (+1.9%) favourable to both budget and forecast. Reason: pending business confirmation. | Hospital Sales – Gross Sales: Actual of 1,426,865.24 is +26,865.24 (+1.9%) favourable to both budget and forecast. Reason: pending business confirmation**; Commercial Finance to confirm drivers with the Hospital Sales lead by working day 5.** |
| V5 | Warehouse & Logistics – Cost of Goods Sold: Actual of 52,400.00 is +17,400.00 (+49.7%) unfavourable to both budget and forecast. Reason: pending business confirmation. | Warehouse & Logistics – Cost of Goods Sold: Actual of 52,400.00 is +17,400.00 (+49.7%) unfavourable to both budget and forecast. Reason: pending business confirmation**. The GL shows a consolidated freight inwards invoice of 52,400.00 (AP-INV-77920, 27 October); Supply Chain Finance to confirm with Warehouse & Logistics whether this is a timing item or a rate increase by working day 5.** |

## Why each addition was made

- **V1, V4, V5 (owner and deadline)**: the AI draft says the reason is pending but not who is following up. A CFO's next question would be "who is chasing this?". The AI cannot know owners, so a person adds them.
- **V2, V3 (no action required)**: both are unfavourable to budget but in line with forecast. The addition tells the CFO these are known items, not new problems. "Not expected to recur" was deliberately **not** added for V2: the business context says the swing is timing-related and already in the forecast, but does not say similar consulting costs will not happen again.
- **V5 (GL evidence)**: the model was not given the GL detail, so it correctly wrote "pending" rather than guessing. The reviewer looked at the GL and added what the ledger shows (one invoice of 52,400.00). This is a ledger fact, not a confirmed business reason, so the item stays pending until Supply Chain Finance confirms.

## Not checked by the automated script

The human revision is not run through `check_commentary.py`. The script checks the AI draft; responsibility for the revised text sits with the reviewer.
