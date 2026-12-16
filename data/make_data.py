"""
Synthetic data generator (Contoso Pharma AU, FY2027). All data is fictional.
- Actuals: 2026-07 to 2026-10, one CSV per month, grain = month x cost centre x GL account,
  trial-balance signs (debit positive, credit negative)
- Budget: all 12 months of FY2027, grain = month x cost centre x report line, all positive
- Forecast: Q1 "3+9" (Jul-Sep actuals, Oct-Jun forecast), same grain as budget
- GL detail: only the postings behind the planted issues
Planted issues:
  P1 unmapped new account 6230 Digital Marketing (Oct, CC210, 38,000)
  P2 cross-month accrual and reversal (CC320, 6310: Aug accrual 45,000 -> Sep reversal -> Oct invoice 47,500)
  P3 one-off cost (CC510, 6300: Sep patent dispute legal fees 120,000)
  Also: CC410 freight is high in Oct; the business context deliberately gives no reason
Run: python make_data.py   (writes to this folder)
"""
import csv
import random
from pathlib import Path

OUT = Path(__file__).parent
random.seed(2027)  # fixed seed so every run produces the same data

ENTITY = "AU01"
ACTUAL_MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10"]
FY_MONTHS = ACTUAL_MONTHS + ["2026-11", "2026-12", "2027-01", "2027-02",
                             "2027-03", "2027-04", "2027-05", "2027-06"]

# ---------- master data ----------
def read_csv(name):
    with open(OUT / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

acct_map = {r["Account"]: r for r in read_csv("map_account.csv")}          # account -> report line
rl_sign = {r["ReportLineID"]: int(r["Sign"]) for r in read_csv("dim_report_line.csv")}

# ---------- "normal" monthly amount per cost centre x account (budget basis, positive) ----------
# revenue and COGS sit only in the sales cost centres; freight sits in the warehouse
BASE = {
    "CC110": {"4000": 3_000_000, "4100": 240_000, "4110": 45_000, "5000": 1_200_000,
              "6000": 210_000, "6010": 25_000, "6020": 25_000, "6030": 11_000,
              "6100": 14_000, "6110": 9_000, "6120": 6_000, "6220": 18_000},
    "CC120": {"4010": 1_400_000, "4100": 112_000, "4110": 21_000, "5000": 560_000,
              "6000": 140_000, "6010": 15_000, "6020": 16_500, "6030": 7_500,
              "6100": 9_000, "6110": 6_000, "6120": 4_000},
    "CC210": {"6000": 95_000, "6020": 11_000, "6030": 5_000, "6200": 60_000,
              "6210": 35_000, "6220": 12_000, "6310": 8_000},
    "CC220": {"6000": 70_000, "6020": 8_000, "6030": 3_800, "6210": 28_000,
              "6100": 7_000, "6110": 5_000},
    "CC310": {"6000": 80_000, "6020": 9_200, "6030": 4_300, "6400": 6_000},
    "CC320": {"6000": 90_000, "6020": 10_300, "6030": 4_900, "6310": 15_000, "6300": 4_000},
    "CC410": {"6000": 75_000, "6020": 8_600, "6030": 4_000, "5010": 35_000,
              "6500": 48_000, "6510": 9_000, "6600": 22_000},
    "CC420": {"6000": 55_000, "6020": 6_300, "6030": 3_000, "6900": 2_500},
    "CC510": {"6000": 120_000, "6020": 13_800, "6030": 6_500, "6300": 5_000,
              "6320": 12_000, "6500": 30_000, "6900": 3_000},
    "CC520": {"6000": 65_000, "6020": 7_500, "6030": 3_500, "6310": 6_000, "6900": 2_000},
    "CC610": {"6000": 85_000, "6020": 9_800, "6030": 4_600, "6400": 42_000,
              "6410": 18_000, "6600": 15_000},
    "CC620": {"6000": 78_000, "6020": 9_000, "6030": 4_200, "6400": 25_000, "6310": 10_000},
}

def tb_sign(account):
    """TB sign: revenue (credit) is negative, everything else positive"""
    return -1 if account in ("4000", "4010") else 1

def noisy(x):
    """add +/-6% noise to mimic normal month-to-month movement"""
    return round(x * random.uniform(0.94, 1.06), 2)

# ---------- 1. actuals (TB basis) ----------
actuals = {m: [] for m in ACTUAL_MONTHS}
for m in ACTUAL_MONTHS:
    for cc, accts in BASE.items():
        for a, base in accts.items():
            amt = noisy(base)
            # P2: CC320 consulting - Aug accrual, Sep reversal, late invoice in Oct (on top of normal monthly fees)
            if cc == "CC320" and a == "6310":
                amt = {"2026-07": noisy(base), "2026-08": noisy(base) + 45_000.00,
                       "2026-09": noisy(base) - 45_000.00, "2026-10": noisy(base) + 47_500.00}[m]
            # P3: CC510 one-off legal fees of 120,000 in Sep
            if cc == "CC510" and a == "6300" and m == "2026-09":
                amt = noisy(base) + 120_000.00
            # unexplained variance: CC410 freight high in Oct
            if cc == "CC410" and a == "5010" and m == "2026-10":
                amt = 52_400.00
            actuals[m].append([m, ENTITY, cc, a, acct_map[a]["AccountName"], round(tb_sign(a) * amt, 2)])
# P1: new account 6230 in Oct (not in the mapping table)
actuals["2026-10"].append(["2026-10", ENTITY, "CC210", "6230", "Digital Marketing", 38_000.00])

for m, rows in actuals.items():
    with open(OUT / f"actuals_{m}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Period", "Entity", "CostCentre", "Account", "AccountName", "Amount"])
        w.writerows(rows)

# ---------- 2. budget (report-line basis, positive) ----------
def to_rl(cc_accts):
    """roll a cost centre's account amounts up to report lines (positive basis)"""
    out = {}
    for a, v in cc_accts.items():
        rl = acct_map[a]["ReportLineID"]
        out[rl] = out.get(rl, 0) + v
    return out

budget_rows = []
for m in FY_MONTHS:
    for cc, accts in BASE.items():
        for rl, v in to_rl(accts).items():
            budget_rows.append(["Budget", m, ENTITY, cc, rl, round(v, 2)])

# ---------- 3. forecast 3+9 ----------
# Jul-Sep: actuals rolled up to report lines (mapped accounts only), converted to positive basis
def actual_rl(m):
    agg = {}
    for _, _, cc, a, _, amt in actuals[m]:
        if a not in acct_map:
            continue
        rl = acct_map[a]["ReportLineID"]
        agg[(cc, rl)] = agg.get((cc, rl), 0) + amt * tb_sign(a)
    return agg

fcst_rows = []
for m in FY_MONTHS:
    if m in ("2026-07", "2026-08", "2026-09"):
        for (cc, rl), v in actual_rl(m).items():
            fcst_rows.append(["Forecast_Q1_3+9", m, ENTITY, cc, rl, round(v, 2)])
    else:
        for cc, accts in BASE.items():
            rls = to_rl(accts)
            # items known at forecast time: CC320 late invoice in Oct, CC210 digital campaign in Oct
            if m == "2026-10" and cc == "CC320":
                rls["RL08"] = rls.get("RL08", 0) + 47_500
            if m == "2026-10" and cc == "CC210":
                rls["RL07"] = rls.get("RL07", 0) + 38_000
            for rl, v in rls.items():
                fcst_rows.append(["Forecast_Q1_3+9", m, ENTITY, cc, rl, round(v, 2)])

for name, rows in [("budget_FY2027.csv", budget_rows), ("forecast_FY2027_Q1_3plus9.csv", fcst_rows)]:
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Version", "Period", "Entity", "CostCentre", "ReportLineID", "Amount"])
        w.writerows(rows)

# ---------- 4. GL detail (planted issues only) ----------
gl = [
    ["2026-08-31", "JE-26080412", "2026-08", "CC320", "6310", 45000.00, "Accrual - TGA submission consulting (Aug work, invoice not received)"],
    ["2026-09-01", "JE-26090003", "2026-09", "CC320", "6310", -45000.00, "Reversal of Aug accrual JE-26080412"],
    ["2026-10-14", "AP-INV-77815", "2026-10", "CC320", "6310", 47500.00, "RegPath Consulting invoice 2208 - TGA submission (Aug work)"],
    ["2026-09-22", "AP-INV-77302", "2026-09", "CC510", "6300", 120000.00, "Legal fees - patent dispute settlement (one-off)"],
    ["2026-10-09", "AP-INV-77711", "2026-10", "CC210", "6230", 38000.00, "HCP digital education campaign - Oct"],
    ["2026-10-27", "AP-INV-77920", "2026-10", "CC410", "5010", 52400.00, "Freight inwards - October consolidated invoice"],
]
with open(OUT / "gl_detail_traps.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["PostingDate", "DocumentNo", "Period", "CostCentre", "Account", "Amount", "Description"])
    w.writerows(gl)

# ---------- 5. self-check: total vs mapped actuals per month (P1 should show 38,000 in Oct) ----------
for m in ACTUAL_MONTHS:
    total = sum(r[5] for r in actuals[m])
    mapped = sum(r[5] for r in actuals[m] if r[3] in acct_map)
    print(m, "rows", len(actuals[m]), "| total", round(total, 2), "| mapped", round(mapped, 2),
          "| unmapped", round(total - mapped, 2))
