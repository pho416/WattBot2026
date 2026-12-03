# API visual re-extraction for the 59 answered test questions (2026-12-04)

**Set** (`IDS.txt`), 59 questions:
- all answered final rows whose final record has `live_a1_e0_failed` (gpu_unavailable);
- minus q379 and q412 (already recovered);
- minus q346 and q373 (already re-extracted for their own question).

**Context:** the exact final A context, verified by visible ref_id sets (59/59).

**Method:** RAFR, unchanged, with the API A1-E0 backend (qwen/qwen3.5-9b, frozen prompt, receipts reused only for the same question). If a figure is admitted, one production M1 call on the enriched context.

**Decision rule, fixed before running:** audit only; no submission row changes.

## Results (59/59 completed)
**Visual stage:**
- 16 questions: no figure passed admission, so the answer is unchanged by construction.
- 43 questions: a figure was admitted (enriched) and the question was re-answered with one M1 call.

**Outcomes of the 43 re-answers:**
| Outcome | Count | Questions |
|---|---|---|
| Identical value | 39 | |
| Same number, different formatting | 1 | q539 (17.90 → 17.9) |
| Changed | 3 | q550, q495, q481 |

**The 3 changes:**
- **q550** (max batch size, Mixtral on A100-40GB): 4 → **7**. Read from the Fig. 13 ground-truth point. This is a plausible visual correction.
- **q495** (average GPU power during active training): 600 → **630**. The text says "over 600 W", and the figure estimate is about 630 W.
- **q481** (BERT 79 h, 64 V100, CO2 in lbs): 1438 → is_blank.
  - This is single-sample variation on a question the verifier already overrides.
  - The figure does not change the evidence.

**Caveat:** each re-answer is a single sample at temperature 0, whereas the final answer is an E5 vote. Disagreement is therefore weak evidence.

**No row changed:**
- the pre-declared rule is audit-only;
- there is no gold-free acceptance criterion for answered rows;
- the exposed visual-trigger set showed 15/15 → 15/15.

## Budget
- USD 0.070522 of 0.10 (`SHARED_CAP.json`), 150 calls.
- The first parallel pass stopped early because of stacked conservative M1 reservations (0.0418 each). The run resumed on one worker with a strict 0.01 bound: provider max_price × max_tokens ≤ 0.0064.
