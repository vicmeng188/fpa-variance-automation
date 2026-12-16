"""
Load the CSVs into SQLite -> run variance.sql -> export results -> check them against
independently calculated expectations (E1-E4, worked out by hand in Excel).

Usage (run from this folder):
  python run_pipeline.py                              # run 1: original mapping, October should be held (unmapped 6230)
  python run_pipeline.py --map map_account_v2.csv     # run 2: after adding the mapping, October should publish
  python run_pipeline.py --map map_account_v2.csv --db practice.db   # also save the raw tables for writing your own queries

Uses only the Python standard library (sqlite3, csv); nothing to install.
"""
import argparse
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE.parent / "data"          # synthetic input data
TEST = DATA / "test_inputs"          # file with a planted non-numeric amount
OUT = HERE / "output"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(con, map_path):
    """Create the tables and load all inputs. Actual amounts are stored as text first so SQL can validate them."""
    cur = con.cursor()
    cur.executescript("""
        CREATE TABLE stg_actuals (SourceFile TEXT, RowNo INTEGER, Period TEXT, Entity TEXT,
            CostCentre TEXT, Account TEXT, AccountName TEXT, AmountRaw TEXT,
            ImportedAt TEXT, ValidationStatus TEXT, ErrorReason TEXT);
        CREATE TABLE map_account (Account TEXT PRIMARY KEY, AccountName TEXT, ReportLineID TEXT);
        CREATE TABLE dim_report_line (ReportLineID TEXT PRIMARY KEY, ReportLine TEXT, Section TEXT,
            SortOrder INTEGER, Sign INTEGER);
        CREATE TABLE dim_cost_centre (CostCentre TEXT PRIMARY KEY, CostCentreName TEXT, Department TEXT);
        CREATE TABLE plan (Scenario TEXT, Period TEXT, Entity TEXT, CostCentre TEXT, ReportLineID TEXT,
            Amount REAL, PRIMARY KEY (Scenario, Period, CostCentre, ReportLineID));
        CREATE TABLE calendar (Period TEXT PRIMARY KEY, FiscalYear TEXT, FiscalMonthNo INTEGER);
    """)
    imported_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # import time (UTC)

    # actuals: the four monthly files plus the bad test file
    files = sorted(DATA.glob("actuals_*.csv")) + sorted(TEST.glob("actuals_*.csv"))
    for f in files:
        for i, r in enumerate(read_csv(f), start=2):  # row 1 is the header, so data starts at row 2
            cur.execute("INSERT INTO stg_actuals VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
                        (f.name, i, r["Period"], r["Entity"], r["CostCentre"], r["Account"],
                         r["AccountName"], r["Amount"].strip(), imported_at))

    for r in read_csv(map_path):
        cur.execute("INSERT INTO map_account VALUES (?,?,?)", (r["Account"], r["AccountName"], r["ReportLineID"]))
    for r in read_csv(DATA / "dim_report_line.csv"):
        cur.execute("INSERT INTO dim_report_line VALUES (?,?,?,?,?)",
                    (r["ReportLineID"], r["ReportLine"], r["Section"], int(r["SortOrder"]), int(r["Sign"])))
    for r in read_csv(DATA / "dim_cost_centre.csv"):
        cur.execute("INSERT INTO dim_cost_centre VALUES (?,?,?)", (r["CostCentre"], r["CostCentreName"], r["Department"]))

    # budget and forecast: the source column "Version" is renamed "Scenario"
    # (SharePoint lists already have a hidden system column called Version)
    for name, scen in [("budget_FY2027.csv", "Budget"), ("forecast_FY2027_Q1_3plus9.csv", "Forecast")]:
        for r in read_csv(DATA / name):
            cur.execute("INSERT INTO plan VALUES (?,?,?,?,?,?)",
                        (scen, r["Period"], r["Entity"], r["CostCentre"], r["ReportLineID"], float(r["Amount"])))

    # Australian financial year calendar: FY2027 = 2026-07 to 2027-06
    months = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12",
              "2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06"]
    for n, p in enumerate(months, start=1):
        cur.execute("INSERT INTO calendar VALUES (?,?,?)", (p, "FY2027", n))
    con.commit()


def export(con, table, filename, order_by=""):
    """Export one result table to CSV"""
    cur = con.execute(f"SELECT * FROM {table} {order_by}")
    cols = [c[0] for c in cur.description]
    OUT.mkdir(exist_ok=True)
    with open(OUT / filename, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(cur.fetchall())


def one(con, sql, *args):
    row = con.execute(sql, args).fetchone()
    return row[0] if row else None


def check(label, got, expected):
    ok = got is not None and abs(got - expected) < 0.005
    print(f"  [{'OK ' if ok else 'BAD'}] {label}: pipeline {got} | expected {expected}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default=str(DATA / "map_account.csv"), help="mapping table file")
    ap.add_argument("--db", default=None, help="also save the raw loaded tables to this SQLite file (variance.sql not run)")
    args = ap.parse_args()
    map_path = Path(args.map)
    if not map_path.is_absolute():
        map_path = HERE / map_path if (HERE / map_path).exists() else DATA / map_path

    if args.db:
        db_path = HERE / args.db
        db_path.unlink(missing_ok=True)
        raw = sqlite3.connect(db_path)
        load(raw, map_path)
        raw.close()
        print(f"Saved raw tables to {db_path.name} (variance.sql not run)")

    con = sqlite3.connect(":memory:")
    load(con, map_path)
    con.executescript((HERE / "variance.sql").read_text(encoding="utf-8"))

    # ---- export ----
    export(con, "variance_table", "variance_table.csv", "ORDER BY Period, Scenario, CostCentre, ReportLineID")
    export(con, "stg_actuals", "validation_report.csv",
           "WHERE ValidationStatus = 'NeedsReview' ORDER BY SourceFile, RowNo")
    export(con, "period_status", "period_status.csv", "ORDER BY Period")
    export(con, "recon", "recon.csv", "ORDER BY Period")
    export(con, "ytd_variance", "ytd_variance.csv", "ORDER BY AsAtPeriod, Scenario, CostCentre, ReportLineID")
    export(con, "drivers", "drivers.csv", "ORDER BY ProfitImpact")

    # ---- summary ----
    print(f"Mapping table: {map_path.name}")
    print("Period status:")
    for p, n, bad, s in con.execute("SELECT * FROM period_status ORDER BY Period"):
        print(f"  {p}: {s} ({n} rows, {bad} need review)")
    print("Rows needing review:")
    for f, rn, acct, reason in con.execute(
            "SELECT SourceFile, RowNo, Account, ErrorReason FROM stg_actuals WHERE ValidationStatus='NeedsReview'"):
        print(f"  {f} row {rn} account {acct}: {reason}")
    print(f"Variance table rows: {one(con, 'SELECT COUNT(*) FROM variance_table')}, "
          f"material: {one(con, 'SELECT SUM(IsMaterial) FROM variance_table')}")

    # ---- check against independent expectations ----
    print("Tie-out checks:")
    results = [check("E1 Oct unmapped amount (total - mapped)",
                     one(con, "SELECT UnmappedTB FROM recon WHERE Period='2026-10'"),
                     0.0 if one(con, "SELECT COUNT(*) FROM map_account WHERE Account='6230'") else 38000.0)]
    oct_ok = one(con, "SELECT PeriodStatus FROM period_status WHERE Period='2026-10'") == "Publishable"
    if oct_ok:
        q = "SELECT {c} FROM variance_table WHERE Period='2026-10' AND Scenario='Budget' AND CostCentre=? AND ReportLineID=?"
        ytd = ("SELECT {c} FROM ytd_variance WHERE AsAtPeriod='2026-10' AND Scenario='Budget' "
               "AND CostCentre='CC320' AND ReportLineID='RL08'")
        results += [
            check("E2 Oct CC320 RL08 actual", one(con, q.format(c="Actual"), "CC320", "RL08"), 66593.39),
            check("E2 Oct CC320 RL08 variance vs budget", one(con, q.format(c="Variance"), "CC320", "RL08"), 47593.39),
            check("E3 YTD CC320 RL08 actual", one(con, ytd.format(c="YTDActual")), 124122.68),
            check("E3 YTD CC320 RL08 variance vs budget", one(con, ytd.format(c="YTDVariance")), 48122.68),
            check("E4 Oct CC110 RL01 actual", one(con, q.format(c="Actual"), "CC110", "RL01"), 2932113.19),
            check("E4 Oct CC110 RL01 variance vs budget", one(con, q.format(c="Variance"), "CC110", "RL01"), -67886.81),
        ]
    else:
        print("  October is held (needs review); check E2-E4 after fixing the mapping")
    print("All checks agree" if all(results) else "Mismatch found - investigate before publishing")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
