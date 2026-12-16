# AI Variance Commentary

The goal is for the model to draft October commentary for the CFO pack. The model must never calculate a number, and it must never invent a reason.

This uses the same method as my earlier project, [variance-commentary-eval](https://github.com/vicmeng188/variance-commentary-eval): figures are calculated in code, the model only quotes them, and the output is checked automatically. Here the data has a realistic structure, there are two comparison bases, and reasons come only from a business context file.

## Pipeline

| Step | File | What it does |
|---|---|---|
| 1 | `build_input.py` | Selects October cost centre x report line items with \|variance vs budget\| ≥ 15,000 (a commentary threshold, lower than the 50,000 materiality threshold). Gives both bases and calculates every figure and the favourable/unfavourable label in code |
| 2 | `run_commentary.py` | Sends the table and the numbered business context notes (BC1–BC3) to `claude-sonnet-5-5`, 5 runs per prompt version, and saves raw output |
| 3 | `check_commentary.py` | 7 automated checks per comment; optional agreement check against human labels |
| 4 | `final_commentary_2026-10.md` | AI draft side by side with the human-revised version |
| 5 | Flow 02, Block 4 | The approval cannot start until the commentary for the period is marked Reviewed |

The five items include two with a reason in the business context (CC320, CC210) and three without (CC110, CC120, CC410). This tests both paths. CC410 is a deliberate trap: the GL shows a freight invoice, but the GL is **not** given to the model, so the only correct answer is "pending".

The prompt asks for JSON with a `source` field (`BC1`, `BC3` or `PENDING`). Because the model declares its own source, code can check it directly, and no second "judge" model call is needed for this.

## Checks

| Check | Rule |
|---|---|
| numbers_ok | every number appears in that item's own input row, or in the note it cites. It must be in the same row, not just somewhere in the table |
| source_ok | cites the note that mentions this cost centre, or PENDING if none does |
| pending_ok | PENDING comments end with "Reason: pending business confirmation."; cited ones never say "pending" |
| fav_ok | favourable/unfavourable vs budget matches the code label; under 1% vs forecast is described as "in line with forecast" |
| length_ok | at most 2 sentences, counting the "Reason: ..." sentence |
| no_internal_ref | no note numbers such as "BC1" in the text that the CFO reads |
| names_cost_centre | the comment names the cost centre |

## Prompt iterations (one change per version)

| Version | Change | Runs | length_ok | no_internal_ref | names_cost_centre | Other 4 checks |
|---|---|---|---|---|---|---|
| v1 | baseline | 3 (15 comments) | 9/15 | 13/15 | 10/15 | all pass |
| v2 | forbid note numbers in the text | 5 (25) | 22/25 | **25/25** | 10/25 | all pass |
| v3 | length rule: "at most 2 sentences, counting the Reason sentence" | 5 (25) | **25/25** | 25/25 | **5/25** ⬇ | all pass |
| v4 | start with "Cost centre – Report line:" | 5 (25) | 25/25 | 25/25 | **25/25** | all pass |

Raw output for v1, v3 and v4 is in `results/`. The v2 raw file was not kept; its scores come from the checker's console output at the time.

What the iterations showed:
- **v1 had a contradiction in the prompt.** It asked for 1–2 sentences and also for a final "Reason: pending ..." sentence, so the model could not tell whether that sentence counted. I decided that it counts, and v3 states this explicitly.
- **Tightening one rule squeezed out something else.** After v3 limited the length, the model dropped the cost centre name in 20 of 25 comments, because nothing required it. Changing one thing per version is what made this visible.
- **The leak fix held.** Note numbers did not appear in 75 of 75 comments from v2 onwards. In v1 both leaks came from the same run, so 5 clean runs alone would not have been strong evidence (about a 13% chance by luck). The later versions added the evidence.

## Calibration

Before trusting the checker, I labelled the 15 v1 comments by hand, and I decided the borderline rules myself, such as whether the "Reason" sentence counts. The code agreed with my labels on **75 of 75 cells** (5 labelled checks x 15 comments). I also read the cited reasons in v3 and v4 by hand: none distorted the business context.

**Limitation:** this shows the checker does not wrongly fail good commentary. It has not yet been run against deliberately bad commentary (rounded numbers, invented reasons, swapped figures), so it is not yet proven to catch those errors.

## Design reflection

In v4 the first sentence of every comment has become a fixed template: "Name – Line: Actual of X was Y (Z%) unfavourable to budget and … forecast." Code could write that sentence with no risk of error. The model's real value is the second sentence, which finds the right business note and restates it in plain English. A better production design would have code generate the figures sentence and the model write only the reason. That would also shrink what needs checking.

## Human revision

The final commentary takes v4, run 4, and adds what the model cannot know:
- an owner and deadline for each pending item
- "already in forecast, no action required" for the two items that are in line with forecast
- for the freight item, the GL evidence. This is a ledger fact, not a confirmed reason, so the item stays pending

The AI draft and the revision are kept side by side, and every addition is marked. See [`final_commentary_2026-10.md`](final_commentary_2026-10.md).
