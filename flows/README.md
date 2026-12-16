# Power Automate Flows

Two cloud flows, built in a solution (`FPA Variance Automation`) in a Power Platform developer environment, using SharePoint, Teams and Outlook connectors. The flows themselves are not exported here: a solution export contains environment and connection identifiers. This page describes their structure and the test evidence.

SharePoint objects used:

| Object | Purpose |
|---|---|
| Library folders `Inbox`, `Archive`, `Error` | where the actuals CSV lands, and where it is moved |
| List **Run Log** | one row per file: Title, ReceivedAt (UTC), Period, Status (Archived / Rejected / Failed), ErrorMessage |
| List **Variance Table** | the 416-row variance table from SQL (read only by the flow; the flow never recalculates) |
| List **Approvals** | one row per submission: Period, Decision (Pending / Approved / Rejected / TimedOut / Failed), ApproverComment, Approver, RespondedAt |
| List **Commentary** | one row per period: CommentaryText, Status (Draft / Reviewed), ReviewedBy, ReviewedAt |

## Flow 01: Intake actuals CSV

Trigger: a file is created in `Inbox`.

```
Try
  Get file content -> decode (base64ToString with coalesce for empty files)
  Rules, all evaluated and collected into RejectReasons (not nested):
    1. file name matches actuals_YYYY-MM.csv with a valid month
    2. extension is .csv
    3. header row has the expected columns (Period, Entity, CostCentre, Account, AccountName, Amount)
    4. at least one data row after the header
    5. the period is not already in the Run Log as Archived
  No reasons -> move to Archive, log Archived
  Any reason -> move to Error, log Rejected with all reasons, email the uploader
Catch (runs if Try failed or timed out)
  log Failed with the run ID, terminate as Failed
```

A business rejection is a normal, successful run (green) that tells a person what to fix. Only a system failure turns the run red. Row-level checks such as unmapped accounts are deliberately left to the SQL layer: the flow checks the file, the SQL checks the rows.

### Intake tests (all after the final publish)

| # | File | Expected | Result |
|---|---|---|---|
| V1–V4 | `actuals_2026-07.csv` to `actuals_2026-10.csv` | Archived (October contains unmapped 6230; that is for the SQL layer) | ✅ |
| F1 | `actuals_2026-13.csv` | Rejected: invalid file name | ✅ |
| F2 | `actuals_Oct-2026.csv` | Rejected: invalid file name | ✅ |
| F3 | `actuals_2026-11.csv` (header only) | Rejected: no data rows | ✅ |
| F4 | `actuals_2026-12.csv` (Amount column missing) | Rejected: invalid header | ✅ |
| F5 | `tb_export.txt` | Rejected: not a CSV file (only this reason) | ✅ |
| F6 | `ACTUALS_2026-1.csv` (header only, one-digit month) | Rejected: two reasons listed together | ✅ |
| F7 | `actuals_2026-10.csv` again | Rejected: period already imported | ✅ |
| S1 | `tb_export.txt` again (name clash when moving to Error) | Run fails (red), file stays in Inbox, Failed with run ID | ✅ |

Test files are in [`test_files/`](test_files/); valid monthly files are in [`../data/`](../data/).

## Flow 02: Submit for approval

Manual trigger with one input, Period: an analyst checks the variance table first, then submits.

```
Try
  Four checks, each appending to BlockReasons (flat, not nested, so every reason shows at once):
    Block 1  actuals for the period are not Archived in the Run Log
    Block 2  the variance table has no rows for the period
    Block 3  the period already has a Pending or Approved submission
    Block 4  the commentary for the period is not Reviewed
  Any reason -> Teams message to the submitter listing all reasons; stop (green)
  Otherwise:
    count material lines (IsMaterial = 1, calculated in SQL) and list them
    register a Pending row first (prevents duplicates while waiting)
    Teams adaptive card to the manager: period, material line count, each material line, link to the table
      Reject requires a comment (isRequired + associatedInputs on the card)
      timeout -> TimedOut, notify submitter, stop
    if material lines exist: same card to the CFO after manager approval
      CFO reject or timeout -> record and stop (Terminate Succeeded, so it cannot fall through to "approved")
    record Approved with all approvers; email the month-end pack
Catch
  set the Pending row to Failed with the run ID, notify the submitter, terminate as Failed
```

Why Teams cards: the Approvals connector is blocked by the environment's data loss prevention policy, so the approval gate is built with adaptive cards.

Materiality threshold: |variance %| > 10% **and** |variance| > 50,000. Both conditions are needed so that small amounts with large percentages, or normal movement on large lines, do not trigger escalation. The threshold lives in SQL; the flow only counts.

### Approval tests

One person played submitter, manager and CFO. Timeout was 5 minutes for testing (production: 2 days).

| # | Action | Path covered | Result |
|---|---|---|---|
| A | Submit 2026-11 | inputs missing | ✅ blocked with both reasons (not archived; no variance table); no card; no ledger row |
| B | Submit 2026-10, manager rejects without and then with a reason | reject needs a reason | ✅ blank reason refused by the card; then Rejected with reason, approver and time |
| C | Submit 2026-10, manager approves | approve, no escalation | ✅ no CFO card; Approved; pack emailed |
| D | Submit 2026-10 again | duplicate submission | ✅ blocked: already submitted; no second Pending row |
| E | Submit 2026-09, manager rejects | manager reject | ✅ (the CFO reject path planned here was covered by I) |
| F | Submit 2026-09, manager does not respond | manager timeout | ✅ TimedOut, distinguishable from Pending |
| G | Submit 2026-09, manager and CFO approve | escalation then approve | ✅ CFO card appears; Approved with both approvers |
| H | Submit 2026-08, manager approves, CFO does not respond | CFO timeout | ✅ TimedOut; no pack; run ends at the CFO timeout stop |
| I | Submit 2026-08, manager approves, CFO rejects with a reason | CFO reject | ✅ Rejected with CFO reason; no pack |
| J | Manager card sent to a non-existent address | system failure | ✅ run red; Pending changed to Failed with run ID; submitter notified |
| K | Submit 2026-08 again, both approve | resubmit after failure | ✅ Failed does not block resubmission; Approved |

Bugs found during testing and fixed: placeholder text `[Period]` left in filter queries (two checks found nothing), and an action name containing `?`. The manager-timeout branch initially fell into Catch and marked the row Failed; it now ends with Terminate Succeeded.

### Review gate tests (Block 4)

| # | Commentary status for 2026-10 | Expected | Result |
|---|---|---|---|
| R1 | Draft | blocked: "Commentary not reviewed for this period" | ✅ |
| R2 | Reviewed (reviewer and time recorded) | Block 4 passes; 2026-10 is still blocked by Block 3 because it was already approved earlier | ✅ only "Already submitted" listed |

## Not done / production notes

- Timeouts set back to 2 days; recipients changed from test accounts to the real manager and CFO.
- The month-end pack email should carry a link to the variance table and a summary of material lines rather than attachments.
- In production the variance table would be written by a scheduled job on a shared platform, not loaded by hand.
