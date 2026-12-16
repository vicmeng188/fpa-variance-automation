# 2-Minute Demo Script

A single general version. Adapt it for each company before an interview.

**1. The problem (15 s)**
"Month-end variance reporting is repetitive, and the mistakes are subtle. A new account goes missing from the mapping, an accrual reversal makes one month look terrible, or someone writes a reason nobody confirmed. I built a pipeline where each of those is caught by a rule, not by luck."

**2. Numbers in code (25 s)**
*Show `run_pipeline.py` output.*
"Actuals arrive as a trial-balance CSV. SQL validates every row, maps accounts to report lines and reconciles. Here October is held because 38,000 sits on an account that isn't mapped yet. Nothing is dropped silently. After I map it, the variance table ties out exactly to my independent Excel calculations."

**3. Approval flow (30 s)**
*Show the Teams card and the approval ledger.*
"The Power Automate flow only reads the variance table; it never recalculates. Before it asks anyone, it checks four things: actuals are archived, the table exists, the period isn't already submitted, and the commentary has been reviewed. Material lines go to the CFO after the manager. Reject needs a reason, timeouts are recorded, and a system failure is caught and logged."

**4. AI commentary (30 s)**
*Show the prompt-version table and the final commentary.*
"The AI drafts the commentary, but it only quotes figures from code and only uses reasons from the business partners' notes. If there's no reason, it says 'pending'. I iterated the prompt one change at a time and checked every draft automatically. The checks matched my own labels on all 75 cells. Then a person adds what AI can't know: owners, deadlines, what's already in the forecast."

**5. Report and boundaries (20 s)**
*Show the Power BI management page.*
"Power BI shows profit impact by line and department. September looks favourable overall but hides a 120K one-off, which is why material lines have their own card. This is a local report; in production it would be a published semantic model with cloud refresh, and the SQL would run on a scheduled shared platform."
