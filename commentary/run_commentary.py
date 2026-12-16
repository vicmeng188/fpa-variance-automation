"""
Step 2: ask the model to draft the commentary and save every raw response.
This script only generates and saves; checking is done separately in check_commentary.py.

Inputs:
  prompts/prompt_<version>.txt          prompt
  commentary_input.csv                  the 5 variance lines from build_input.py
  ../data/business_context_2026-10.md   business context notes (numbered 1, 2, 3 -> BC1, BC2, BC3)
Output:
  results/run_<version>.jsonl           one line per run: time, version, run number, raw model text

Before running: pip install anthropic, and set the ANTHROPIC_API_KEY environment variable
Run: python run_commentary.py v4        (argument = prompt version; reads prompts/prompt_v4.txt, writes results/run_v4.jsonl)
"""
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

HERE = Path(__file__).parent
PROMPT_VERSION = sys.argv[1] if len(sys.argv) > 1 else "v1"   # prompt version from the command line
MODEL = "claude-sonnet-5-5"   # same model as the earlier variance-commentary-eval project
RUNS = 5                      # same input 5 times: some v1 problems appeared only in some runs

prompt = (HERE / "prompts" / f"prompt_{PROMPT_VERSION}.txt").read_text(encoding="utf-8")

# 1. variance table as plain text; the model sees exactly the figures in the CSV
with open(HERE / "commentary_input.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
cols = list(rows[0].keys())
table = "\n".join([" | ".join(cols)] + [" | ".join(r[c] for c in cols) for r in rows])

# 2. business context: numbered notes only, "1. ..." becomes "BC1: ..."; the file's header text is not sent
bc_lines = []
for line in (HERE.parent / "data" / "business_context_2026-10.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^(\d+)\.\s+(.*)", line)
    if m:
        bc_lines.append(f"BC{m.group(1)}: {m.group(2).replace('**', '')}")
context = "\n".join(bc_lines)

user_message = f"VARIANCE TABLE:\n{table}\n\nBUSINESS CONTEXT:\n{context}"

# 3. call the model; append each result immediately so earlier runs survive an error
client = anthropic.Anthropic()
out_dir = HERE / "results"
out_dir.mkdir(exist_ok=True)
out_file = out_dir / f"run_{PROMPT_VERSION}.jsonl"

with open(out_file, "a", encoding="utf-8") as out:
    for run in range(1, RUNS + 1):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        # the response may start with a thinking block; keep only the text blocks
        text = "".join(b.text for b in resp.content if b.type == "text")
        out.write(json.dumps({
            "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "prompt_version": PROMPT_VERSION,
            "model": MODEL,
            "run": run,
            "raw": text,
        }, ensure_ascii=False) + "\n")
        print(f"Run {run} done, {len(text)} characters")

print(f"Saved to {out_file}")
print("\n--- Input sent to the model (for checking) ---\n" + user_message)
