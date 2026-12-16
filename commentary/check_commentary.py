"""
Step 3: check the model's commentary in code, and compare with human labels.

Checks (each comment scores 1 = pass / 0 = fail):
  numbers_ok        every number in the comment appears in that item's own input row, or in the business
                    context note it cites
  source_ok         the cited source is correct: the note that mentions this cost centre, or PENDING if none does
  pending_ok        if source is PENDING the comment must end "Reason: pending business confirmation.";
                    if a note is cited, "pending" must not appear
  fav_ok            the favourable/unfavourable word vs budget matches the label calculated in code;
                    if |variance % vs forecast| < 1% the comment says "in line with forecast"
  length_ok         at most 2 sentences (the "Reason: ..." sentence counts; reviewer's decision)
  no_internal_ref   no internal note numbers such as "BC1" in the text (they belong only in "source")
  names_cost_centre the comment names the cost centre
Not checked: whether the reason is distorted (a semantic judgement, left to human review)

Run: python check_commentary.py results/run_v1.jsonl human_labels_v1.csv
Output: results/checks_<version>.csv, plus agreement with the human labels if given
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
run_file = Path(sys.argv[1])
labels_file = Path(sys.argv[2]) if len(sys.argv) > 2 else None
PENDING_END = "Reason: pending business confirmation."

# input data: one row per ItemID
with open(HERE / "commentary_input.csv", newline="", encoding="utf-8") as f:
    items = {r["ItemID"]: r for r in csv.DictReader(f)}

# business context: note number -> text
bc = {}
for line in (HERE.parent / "data" / "business_context_2026-10.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^(\d+)\.\s+(.*)", line)
    if m:
        bc[f"BC{m.group(1)}"] = m.group(2)

# expected answer (derived in code): which note mentions this cost centre
expected_source = {}
for iid, r in items.items():
    hits = [k for k, t in bc.items() if r["CostCentre"] in t]
    expected_source[iid] = hits[0] if hits else "PENDING"

# number extraction: skip digits that follow a letter (Q1, BC1 and similar labels)
NUM = re.compile(r"(?<![A-Za-z\d])[+-]?\$?\d[\d,]*(?:\.\d+)?%?")


def norm(tok):
    """normalise: drop $ and a leading plus; keep minus, thousands separators, decimals and %"""
    return tok.replace("$", "").lstrip("+")


def numbers_in(text):
    return {norm(t).rstrip(",") for t in NUM.findall(text)}


def sentences(text):
    # remove decimal points inside numbers, then split on . ! ?
    t = re.sub(r"(?<=\d)\.(?=\d)", "", text)
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


rows_out = []
for line in run_file.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    rec = json.loads(line)
    try:
        parsed = json.loads(rec["raw"])
    except json.JSONDecodeError:
        rows_out.append({"run": rec["run"], "ItemID": "ALL", "json_ok": 0})
        continue
    for it in parsed:
        iid, text, src = it["ItemID"], it["comment"], it["source"]
        row = items[iid]

        # allowed numbers: every field of this row + the cited note (only if it is cited)
        allowed = set()
        for v in row.values():
            allowed |= numbers_in(v)
        if src in bc:
            allowed |= numbers_in(bc[src])
        bad = sorted(numbers_in(text) - allowed)

        # favourable/unfavourable: the vs-budget label must appear; < 1% vs forecast must say "in line"
        low = text.lower()
        fav_ok = row["VsBudget"].lower() in low
        if abs(float(row["VarVsForecastPct"].rstrip("%"))) < 1.0:
            fav_ok = fav_ok and "in line with forecast" in low

        if src == "PENDING":
            pending_ok = text.strip().endswith(PENDING_END)
        else:
            pending_ok = "pending" not in low

        rows_out.append({
            "run": rec["run"], "ItemID": iid, "json_ok": 1,
            "numbers_ok": int(not bad),
            "source_ok": int(src == expected_source[iid]),
            "pending_ok": int(pending_ok),
            "fav_ok": int(fav_ok),
            "length_ok": int(len(sentences(text)) <= 2),
            "no_internal_ref": int(not re.search(r"\bBC\d", text)),
            "names_cost_centre": int(row["CostCentreName"].lower() in low),
            "bad_numbers": " ".join(bad),
            "sentence_count": len(sentences(text)),
        })

version = run_file.stem.replace("run_", "")
out = HERE / "results" / f"checks_{version}.csv"
fields = list(rows_out[0].keys())
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows_out)

checks = ["numbers_ok", "source_ok", "pending_ok", "fav_ok", "length_ok", "no_internal_ref", "names_cost_centre"]
print(f"{len(rows_out)} comments checked, saved to {out.name}")
for c in checks:
    print(f"  {c:18} {sum(r[c] for r in rows_out)}/{len(rows_out)}")
for r in rows_out:
    if r["bad_numbers"]:
        print(f"  ! run {r['run']} {r['ItemID']} numbers with no source: {r['bad_numbers']}")

# compare with human labels, cell by cell, for the checks that were labelled
if labels_file:
    with open(labels_file, newline="", encoding="utf-8") as f:
        human = {(int(h["run"]), h["ItemID"]): h for h in csv.DictReader(f)}
    print("\nAgreement with human labels:")
    for c in ["numbers_ok", "source_ok", "length_ok", "no_internal_ref", "names_cost_centre"]:
        diff = [(r["run"], r["ItemID"], r[c], int(human[(r["run"], r["ItemID"])][c]))
                for r in rows_out if r[c] != int(human[(r["run"], r["ItemID"])][c])]
        print(f"  {c:18} agree {len(rows_out) - len(diff)}/{len(rows_out)}" +
              "".join(f"\n      disagreement: run {a} {b} code={x} human={y}" for a, b, x, y in diff))
