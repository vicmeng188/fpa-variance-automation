# FP&A Variance Automation: Month-End Budget vs Actual Pipeline

A working month-end pipeline for a fictional Australian pharma company (Contoso Pharma AU, FY2027). Actuals arrive as a CSV. Code calculates the variances. A Power Automate flow takes the result through a Teams approval, with CFO escalation for material lines. AI drafts the variance commentary, and a person reviews it before anything is released. Power BI gives management a report to explore the numbers.

**All data is synthetic.** The project runs in a Power Platform developer environment with SharePoint and Teams. There is no real ERP and no real company data.

## The business problem

Month-end variance reporting is repetitive and easy to get subtly wrong. Typical mistakes:
- a new GL account is not in the mapping, so its money quietly disappears from the report
- an accrual reversal makes one month look terrible and the next look great
- a one-off cost is explained as a trend
- someone writes a confident reason that nobody actually confirmed

This pipeline is built so that each of those mistakes is caught by a rule, not by luck.

## Architecture

```mermaid
flowchart LR
    A[ERP actuals CSV] -->|dropped in| B[SharePoint Inbox]
    B --> C["Flow 01 Intake<br/>file checks, archive or reject, run log"]
    C --> D["SQL + Python (local SQLite)<br/>validate, map, reconcile,<br/>variance, YTD, materiality"]
    D -->|variance table| E[SharePoint list]
    D --> F["AI commentary draft<br/>numbers from code,<br/>reasons only from business context"]
    F --> G{{"Human review<br/>(Status = Reviewed)"}}
    E --> H["Flow 02 Submit for approval<br/>4 blocking checks"]
    G --> H
    H --> I{{"Manager approval<br/>(Teams card)"}}
    I -->|material lines| J{{"CFO approval<br/>(Teams card)"}}
    I -->|no material lines| K[Month-end pack email]
    J --> K
    D -.->|CSV| L["Power BI Desktop<br/>local report"]
```

Hexagons are the points where a person decides. Two honest boundaries:
- **The flow cannot reach the local SQLite database or the local .pbix file.** In this project the variance table is calculated locally and loaded into a SharePoint list, and the flow only reads that list.
- **Power BI here is a local report.** In production it would be a published semantic model with scheduled cloud refresh, so the report updates without anyone opening a file.

## What is in this repo

| Folder | What it covers |
|---|---|
| [`data/`](data/) | Synthetic actuals, budget, Q1 forecast, mapping tables, GL detail, business context notes, data dictionary, planted issues |
| [`flows/`](flows/) | Design of the two Power Automate flows, test files and results (12 intake cases, 11 approval cases, 2 review-gate cases) |
| [`sql/`](sql/) | `variance.sql` (7 business questions), the Python runner, outputs and independent tie-out checks |
| [`powerbi/`](powerbi/) | Star schema, DAX measures, report pages, tie-out to SQL |
| [`commentary/`](commentary/) | AI commentary: input builder, four prompt versions, automated checker, results, human-revised final version |
| [`docs/`](docs/) | 2-minute demo script |

## Results at a glance

| Area | Result |
|---|---|
| Intake flow | 12 test cases (valid files, bad names, header-only, missing column, wrong file type, duplicate period, system failure): all as expected |
| Approval flow | Approve, reject with mandatory reason, manager and CFO timeouts, CFO escalation, blocked when inputs are missing, duplicate submission blocked, system failure handled, blocked until commentary is reviewed |
| SQL | 416-row variance table; matches independent Excel calculations (E1–E4) exactly; 1 material line |
| Power BI | Every tie-out point matches SQL (totals, single cells, YTD, 416 rows, 1 material line, monthly profit impact) |
| AI commentary | Prompt v4: 7 automated checks pass 25/25 across 5 runs; the code checks agreed with human labels on 75 of 75 cells |

## The planted issues and how they were handled

| # | Issue | How the pipeline handles it |
|---|---|---|
| P1 | New account 6230 (38,000) not in the mapping | Reconciliation shows 38,000 unmapped; October is held until the mapping is fixed. Mapped to Marketing & Promotion after a judgement call |
| P2 | August accrual, September reversal, October invoice | Month-by-month variances swing; YTD shows the real story (about 48,000 unfavourable to budget, in line with forecast) |
| P3 | One-off legal fees of 120,000 (September) | The only material line in the table; triggers CFO approval; the Power BI exceptions page links it to the GL invoice marked one-off |
| P4 | Revenue is negative in the trial balance, positive in the budget | Converted with the report line sign before comparison; revenue below budget shows as unfavourable |
| P5 | Freight is high but nobody has explained why | The AI writes "pending business confirmation" instead of guessing; the reviewer adds the GL evidence and an owner |
| P6 | Two comparison bases | Commentary gives both: CC320 and CC210 are unfavourable to budget but in line with forecast (already known) |
| Extra | Amount "apple" in a November file | Row flagged NeedsReview; the whole period is held |

## Design choices

- **Numbers live in code, not in the flow or the model.** The flow only counts material lines that SQL has already flagged; the model only quotes figures it is given. Changing the materiality threshold means changing one line of SQL, not editing the flow.
- **Hold the whole period if any row fails.** A variance report with money missing is worse than a late one.
- **The AI is allowed to say "I don't know".** Reasons may only come from the business context notes. The prompt asks for structured JSON with a `source` field, so code can check every cited source without a second model call.
- **Change one thing at a time.** The prompt went through four versions, each with exactly one change, so every improvement (and one side effect) can be traced to its cause. See [`commentary/`](commentary/).
- **Teams adaptive cards instead of the Approvals connector.** The Approvals connector was blocked by the environment's data loss prevention policy. The cards enforce "reason required on reject" themselves.

## Known limitations

- Developer environment with synthetic data; no ERP connection; one entity and one currency (no FX, no consolidation).
- The variance table is calculated locally and loaded into SharePoint, which is a manual step. In production the SQL would run on a shared, scheduled platform.
- Approval tests were run by one person playing submitter, manager and CFO; test timeouts were 5 minutes (production would be 2 days).
- Validation gaps found in review and documented rather than fixed (see [`data/data_dictionary.md`](data/data_dictionary.md#known-limitations)): the numeric check lets `12-5` through; a line with zero budget can never be material; an unpublishable month silently lowers YTD.
- The commentary checker has been shown not to flag good commentary. It has **not** yet been tested on deliberately bad commentary, so it is not yet proven to catch every error type.
- Only 5 variance lines and 3 business context notes were tested.

## How this was built

I built this as a structured learning project with Claude (Anthropic) as a coach and coding partner. To be clear about who did what:

- **Me:** built, configured and tested all Power Automate flows and SharePoint lists; built the Power BI model, measures and report pages and tied them out; worked out the expected results in Excel independently; made the business judgement calls (mapping account 6230, materiality design, what the CFO needs from commentary, the sentence rule); fixed the materiality floating-point bug myself and wrote an independent SQL query to check one report line; reviewed and approved every design and revision.
- **Claude:** proposed most of the designs for me to accept or change; wrote the SQL, Python and DAX; generated the synthetic data; drafted the prompts and checks; drafted the wording of the human revision that I approved. In the final stage Claude also created the commentary list and the review gate in the flow through the browser, with my permission, and I tested them.

## Running it

```bash
cd sql
python run_pipeline.py                            # October held: account 6230 is unmapped
python run_pipeline.py --map map_account_v2.csv   # October publishes; all tie-out checks agree

cd ../commentary
python build_input.py                             # 5 lines over the commentary threshold
python run_commentary.py v4                       # needs ANTHROPIC_API_KEY
python check_commentary.py results/run_v4.jsonl
```

Python 3 standard library only, apart from the `anthropic` package for the commentary step.
