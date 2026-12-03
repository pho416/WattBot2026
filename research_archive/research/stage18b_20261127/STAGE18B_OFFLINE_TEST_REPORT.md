# Stage 18B — Focused Offline Test Report

Command executed (using `.venv/bin/python`, `$0.00` API spend, no GPU jobs):

```bash
.venv/bin/python -m pytest \
  tests/test_stage18b_planner_ecll.py \
  tests/test_stage18a_serializer_lineage.py \
  tests/test_stage15_reasoning.py \
  tests/test_stage17_unified.py \
  tests/test_stage16_fusion_packer.py -q
```

Result: **`92 passed in 5.08s`** (`0 failed`, `0 skipped`).

## Breakdown by Workstream

### 1. Stage 18A Closure (`tests/test_stage18a_serializer_lineage.py` + `closure_replay/`)
- **36/36** serializer contract cases pass (`closure_replay/STAGE18A_SERIALIZATION_TESTS.csv`), including:
  - `100,000` -> `100000` (`q171`), `15,14.6` -> `(15,14.6)` (`q515`), both verified against official `data/raw/Score.py::row_bits`.
  - Ambiguous values `15,100`, `1,234`, `12,345,678`, `-1,234`, `1,234.56`, `14,6` preserved verbatim regardless of question wording.
  - Idempotence verified on every case; `raw_answer_value` preserved; `deterministic_v2=False` untouched.
- **293/293** historical raw M1 responses replayed across 8 checkpoints (`closure_replay/replay_summary.json`):
  - Only `q171` and `q515` changed (`val_ok: False -> True`), **0 regressions**.

### 2. Stage 18B-R2 Planner Controls (`tests/test_stage18b_planner_ecll.py`)
- Preset resolution (`P0`, `P1`, `P2`) and independent overrides (`reasoning_enabled`, `max_tokens`) verified.
- `P0` reproduces exact historical Gate 3 `request_sha256` digests on `q004`, `q008`, `q171`, `q515` and matches legacy Stage 17 query extraction on all test inputs.
- Valid multi-query plans, fenced JSON, and **legitimate single-query plans** classify as `planner_status="success"`, `fallback_used=False`.
- Empty response, `finish_reason="length"` truncation, missing JSON array, invalid JSON, empty array, non-string items, provider exceptions, malformed envelopes, and empty `choices` all produce explicit `fallback_used=True`, preserve `[question]`, and persist full telemetry (`raw_response`, `finish_reason`, `usage`, `response_id`, `request_sha256`).
- Historical Gate 3 receipt counts verified against Stage 18.0 audit: `60` total, `21` literal fallbacks (`14` at `completion_tokens == 256`, `7` below `256`).
- `SubmissionPipelineConfig.config_sha256()` confirmed unaffected by planner controls.

### 3. Stage 18B-ECLL Shadow Modules (`tests/test_stage18b_planner_ecll.py`)
- Demand Manifest distinguishes `explicit`, `planner_supported`, `heuristic`, `unknown`, and `not_required`; unresolved demands retain verbatim text; cached plans without status telemetry are explicitly flagged; no network/LLM imports exist in `demand_manifest.py`.
- Evidence Ledger preserves source identity, retrieval order, candidate/selected/packed distinction, `RankTracker` parent hierarchy, C2 authenticated spans, and explicit `unknown` fact/scope/relation fields without mutating input lineage.
- Partial historical traces (`EVIDENCE_TRACE.jsonl`) retain evidence entries while reporting missing locators/stages explicitly.
- Conflict links (`link_conflict`) keep conflicting entries distinguishable without merging or dropping, and default `conflict_status` is `not_assessed` (never assumed compatible).
- Offline dry-run identity check: `q171` and `q515` `request_sha256` and `lineage` are byte-identical between Stage 18A and Stage 18B.

### 4. Existing Regression Suites
- `tests/test_stage15_reasoning.py`, `tests/test_stage16_fusion_packer.py`, and `tests/test_stage17_unified.py` all pass without modification.
