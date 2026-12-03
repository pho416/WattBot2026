# Stage 18A — Output Contract Repair & Evidence Lineage

Status: **PASS** (offline, $0, no model/GPU inference; one CPU/offline dry-run assembly with `CUDA_VISIBLE_DEVICES=`).

## D1 root cause (official `Score.py`, identical at `Score.py` and `data/raw/Score.py`)
- Numeric scalar: `both_numeric` uses `float()`, so `"100,000"` fails → falls to text compare vs `100000` → wrong (q171).
- Lists: gold `(a,b)` is a LIST (all required, `listish_kind`=="list"); a bare `15,14.6` is not a collection → `val_ok=False` (q515).
- Raw M1 checkpoints (gate3 `checkpoint_validate.jsonl`) confirm raw `answer_value` was `"100,000"` / `"15,14.6"`.

## Fix — `normalize_numeric_answer_value` (under `deterministic_v2` only)
- Strict thousands regex `[+-]?[1-9]\d{0,2}(,\d{3})+(\.\d+)?` on the *whole* value → commas removed.
- Whole-value bare numeric list (`NUM(,NUM)+`) → `(a,b,...)` (Score.py LIST form), original token text preserved.
- Single-comma thousands-shaped values (`15,100`) are ambiguous; left untouched if the question has a multi-value cue (`values|both|respectively|each of`). Documented limitation.
- Untouched: prose, identifiers, booleans, scientific, plain decimals, negatives, `[..]`/`(..)`/`{..}` structured values, abstentions.
- No unit gate: the shape rule is the gate (a unit gate would not protect prose any better and would miss unitless counts).
- `raw_answer_value` (verbatim model value) is added to the parsed dict when `deterministic_v2=True`; `deterministic_v2=False` output is byte-identical to before.
- Idempotent: outputs are fixed points (tested over 28 cases).
- Answer Contract V2 untouched/not revived; no reasoning or generation code changed.

## Lineage logging
`repro/stage18a/lineage.py` (new) + 6 hook lines in `submit_pipeline.py`; schema in `STAGE18A_LINEAGE_SCHEMA.json`. Hooks only *observe* returned objects (the packer wrapper binds the result to a variable and returns the same object). Verified: pre-RAFR request body digest `receipt.input_sha256` of dry-run q171 and q515 **equals the historical Gate 3 value** → model-visible context unchanged. Lineage ≈13–16 KB/question, no document text.

## Modified files (hashes)
| File | Change | Lines (post-edit) | sha256 before → after |
|---|---|---|---|
| `repro/stage15/stage15_runner.py` (untracked) | new `_NUM_TOKEN/_THOUSANDS_RE/_BARE_NUM_LIST_RE/_MULTI_VALUE_CUE_RE` + `normalize_numeric_answer_value`; call in `parse_native_answer`; `raw_answer_value` | 265–295 (helper), 312, 350–351, 362–372 | 263da27f…8a9e → 000c59bc…85b0 |
| `repro/stage17/submit_pipeline.py` (untracked) | import; `LineageRecorder` hooks in `run_unified_pipeline` | 57, 684, 739, 749, 767, 841, 851–860, 892, 970 | 1b1da9f4…ef1 → 9ba64eb6…2569 |
| `repro/stage18a/lineage.py` (new) | `LineageRecorder`, `node_locator` | all | bfefd194…d805 |
| `repro/stage18a/serialization_cases.py` (new) | 28 contract cases | all | bf0a28e4…1ce0 |
| `repro/stage18a/replay_historical.py` (new) | historical replay + CSV | all | 3fca427b…b1ce0 (full hashes in manifest) |
| `tests/test_stage18a_serializer_lineage.py` (new) | 36 tests | all | 860c684a…ac58 |

Unchanged (hash verified): `configs/inference/candidate.json` `2b3271a5…1724`; `semantic_candidate.json` `7b13d2e2…7866` (unpromoted). Tracked modifications still only `repro/stage8f/native_ab_runner.py`, `tests/test_native20_run.py` (pre-existing); no other tracked files touched.

## Results
- q171: `100,000`→`100000`, official `val_ok` False→True. q515: `15,14.6`→`(15,14.6)`, False→True.
- Historical raw-M1 replay: 293 records / 8 checkpoints, **2 changed (q171, q515), 0 regressions** (see regression report).
- Tests: 36 new pass; with `test_stage15_reasoning`, `test_stage17_unified`, `test_stage16_fusion_packer` → 60 passed.

## Notes / caveats
- Interpreter: `.venv/bin/python` symlinks outside the workspace sandbox; tests ran with that interpreter via an approved unsandboxed call.
- `pytest tests -k ...` over the whole directory stops on a collection error in `tests/test_metrics.py` (unrelated; not investigated, not touched).
- Dry-run lineage found a real observation: q171 D_P has 3 nodes beyond the dense backbone but Packer V2 selected 1 (`packed_equals_selected_ordered=false`), i.e. another stage adds nodes; flagged for 18C, not changed.
- Stage 18B not started.
