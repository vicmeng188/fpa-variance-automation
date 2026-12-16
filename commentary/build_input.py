"""
Step 1: select the variance lines that need commentary and build the model's input table.
Rules (all applied in code; the model does no selection or calculation):
  - Period: 2026-10
  - Grain: cost centre x report line
  - Commentary threshold: |variance vs budget| >= 15,000
  - Each line carries both bases: vs budget and vs forecast
Run: python build_input.py   (from this folder)
Output: commentary_input.csv
"""
import csv
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE.parent / "data"
SQL_OUT = HERE.parent / "sql" / "output"

PERIOD = "2026-10"
COMMENT_THRESHOLD = 15000  # commentary threshold (set by company policy in practice)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def money(x):
    """signed amount with thousands separator and 2 decimals, e.g. +47,593.39"""
    return f"{x:+,.2f}"


def plain(x):
    """unsigned amount, e.g. 66,593.39"""
    return f"{x:,.2f}"


def pct(var, base):
    """variance %, 1 decimal place; n/a when the comparison is 0"""
    return "n/a" if base == 0 else f"{var / base * 100:+.1f}%"


def fav(var, sign):
    """favourable/unfavourable: profit impact = variance x Sign, positive = favourable"""
    pi = var * sign
    if pi > 0:
        return "Favourable"
    if pi < 0:
        return "Unfavourable"
    return "On plan"


# 1. dimensions: cost centre name/department, report line name/Sign
cc = {r["CostCentre"]: r for r in read_csv(DATA / "dim_cost_centre.csv")}
rl = {r["ReportLineID"]: r for r in read_csv(DATA / "dim_report_line.csv")}

# 2. variance table: take the budget and forecast rows for each (cost centre, report line)
vt = [r for r in read_csv(SQL_OUT / "variance_table.csv") if r["Period"] == PERIOD]
budget = {(r["CostCentre"], r["ReportLineID"]): r for r in vt if r["Scenario"] == "Budget"}
forecast = {(r["CostCentre"], r["ReportLineID"]): r for r in vt if r["Scenario"] == "Forecast"}

# 3. apply the commentary threshold, sort by absolute variance, largest first
keys = [k for k, r in budget.items() if abs(float(r["Variance"])) >= COMMENT_THRESHOLD]
keys.sort(key=lambda k: -abs(float(budget[k]["Variance"])))

# 4. build the input table: every figure is calculated and formatted here; the model only quotes them
rows = []
for i, (c, l) in enumerate(keys, start=1):
    b, f = budget[(c, l)], forecast[(c, l)]
    sign = int(rl[l]["Sign"])
    actual = float(b["Actual"])
    bud, var_b = float(b["Comparison"]), float(b["Variance"])
    fc, var_f = float(f["Comparison"]), float(f["Variance"])
    rows.append({
        "ItemID": f"V{i}",
        "Period": PERIOD,
        "CostCentre": c,
        "CostCentreName": cc[c]["CostCentreName"],
        "Department": cc[c]["Department"],
        "ReportLine": rl[l]["ReportLine"],
        "LineType": rl[l]["Section"],
        "Actual": plain(actual),
        "Budget": plain(bud),
        "VarVsBudget": money(var_b),
        "VarVsBudgetPct": pct(var_b, bud),
        "VsBudget": fav(var_b, sign),
        "Forecast": plain(fc),
        "VarVsForecast": money(var_f),
        "VarVsForecastPct": pct(var_f, fc),
        "VsForecast": fav(var_f, sign),
    })

out = HERE / "commentary_input.csv"
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

print(f"Wrote {out.name}: {len(rows)} rows ({PERIOD}, |variance vs budget| >= {COMMENT_THRESHOLD:,})")
for r in rows:
    print(r["ItemID"], r["CostCentre"], r["ReportLine"], r["VarVsBudget"], r["VsBudget"], "| vs F", r["VarVsForecast"], r["VsForecast"])
