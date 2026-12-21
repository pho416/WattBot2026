# Stage 18B — Planner Reliability Repair Report (R2) & Stage 18A Closure

Status: **OFFLINE READY — PILOT PREPARED, NOT DISPATCHED** (`$0.00` spent; zero live API calls).

> [!IMPORTANT]
> **Measured offline vs. unverified live behavior:** All verification in this report is offline (historical receipts, synthetic provider responses, and request-assembly checks). **No live planner reliability improvement is claimed** until the bounded 10-question pilot (`STAGE18B_PLANNER_PILOT_MANIFEST.json`) is explicitly authorized and executed.

---

## 1. Stage 18A Closure Checks

### 1.1 Ambiguous Numeric Serialization (`repro/stage15/stage15_runner.py`)
- Removed question-wording heuristics (`_MULTI_VALUE_CUE_RE`) from `normalize_numeric_answer_value`. Scalar-vs-list normalization is now decided strictly from **value shape**, independent of wording or gold labels:
  - Thousands grouping is stripped **only** when a later 3-digit group has a leading zero (e.g. `100,000` -> `100000`, `1,050` -> `1050`, `1,000,000` -> `1000000`), where a list reading would require a non-canonical token like `000`.
  - Genuinely ambiguous thousands-shaped values (`15,100`, `1,234`, `12,345,678`, `-1,234`, `1,234.56`) and 2-token decimal-comma pairs (`14,6`) are **preserved verbatim**.
  - Bare numeric lists whose shape cannot be thousands grouping (`15,14.6` -> `(15,14.6)`, `2006,2024` -> `(2006,2024)`) are wrapped in `Score.py`'s parenthesised `LIST` form.
- Verification:
  - 36/36 focused serializer unit tests pass (`closure_replay/STAGE18A_SERIALIZATION_TESTS.csv`), including idempotence and `raw_answer_value` preservation.
  - Repeated 293-response historical raw M1 replay across 8 checkpoints (`closure_replay/replay_summary.json`): **only `q171` and `q515` changed**, both `val_ok: False -> True`, **0 regressions**.

### 1.2 Lineage Discrepancy (Logged for Stage 18C)
- Offline dry-run lineage revealed that `D_P` contains more supplemental nodes beyond `A_native` than Packer V2's `decision == "included"` count:
  - `q171`: 1 Packer V2 selected vs. 3 packed supplemental (`packed_equals_selected_ordered=false`).
  - Also observed on `q029` (16 vs 26), `q221` (16 vs 25), `q252` (16 vs 24), `q052` (16 vs 25).
- Logged as a **Stage 18C investigation item**. Packing behavior is untouched in Stage 18B.
- **Identity caveat:** Matching pre-visual `receipt.input_sha256` confirms the pre-post-retrieval `BD_C2` body did not change, but does **not** prove complete final M1 request identity (`final_request_sha256` also depends on post-retrieval dense dedup, RAFR visual admission, and request framing).

### 1.3 Implementation Preservation & Git Status
- `outputs/` is gitignored (`.gitignore:26`), so all `outputs/research/stage18a_*` and `outputs/research/stage18b_*` artifacts are ignored by Git.
- Research source and test files (`repro/stage15/stage15_runner.py`, `repro/stage17/submit_pipeline.py`, `repro/stage18a/`, `repro/stage18b/`, `tests/test_stage18a_serializer_lineage.py`, `tests/test_stage18b_planner_ecll.py`) are **untracked** (not ignored).
- Pre-existing tracked modifications (`repro/stage8f/native_ab_runner.py`, `tests/test_native20_run.py`), canonical `configs/inference/candidate.json` (`2b3271a5...1724`), and unpromoted `configs/inference/semantic_candidate.json` (`7b13d2e2...7866`) remain untouched.
- A durable source snapshot is stored in `outputs/research/stage18b_20261127/source_snapshot/` and hashed in `STAGE18B_MANIFEST.json`.

---

## 2. Historical Gate 3 Planner Audit (`STAGE18B_PLANNER_RECEIPTS.csv`)

Auditing all 60 Gate 3 planner entries from `planner_cache_validate.jsonl` and `ledger_validate.json` without rewriting or fabricating missing fields:

| Classification | Count | Notes |
|---|---:|---|
| `success` | 39 | 2–3 non-literal queries returned |
| `fallback_completion_budget_exhausted` | 14 | `completion_tokens == 256` and literal `[question]` returned |
| `fallback_below_budget_cause_unresolved` | 7 | `completion_tokens < 256` (`q149, q156, q191, q266, q392, q471, q515`); original causes remain **unresolved** because `raw_response` and `finish_reason` were not persisted |

Historical Stage 8F Kohaku `LLMQueryPlanner` used `reasoning={"enabled": False}` and `max_output_tokens=512` (`repro/stage8f/native_multiarm_runner.py:L57,L718,L1232`). That is supporting precedent only — it does **not** prove `P2` is optimal on the live OpenRouter route until measured.

---

## 3. Planner Controls Implementation (`repro/stage18b/planner_controls.py` + `repro/stage17/submit_pipeline.py`)

Independently configurable presets and CLI overrides (`--planner-config`, `--planner-reasoning`, `--planner-max-tokens`):

| Preset | `reasoning` in request | `max_tokens` | Non-string coercion | Purpose |
|---|---|---|---|---|
| **`P0`** (default) | Omitted (provider default) | `256` | `True` (legacy) | Reproduces historical Stage 17 request SHA-256 and parser behavior byte-for-byte |
| **`P1`** | `{"enabled": false}` | `256` | `False` (strict schema) | Isolates disabling default reasoning at the same 256-token budget |
| **`P2`** | `{"enabled": false}` | `512` | `False` (strict schema) | Tests disabling reasoning + 512-token budget |

Key guarantees:
- **Never silently classifies fallback as success:** every call emits a `wattbot-planner-receipt-v1` record persisted to `planner_receipts_{mode}.jsonl` containing `planner_status`, `fallback_used`, `fallback_reason` (closed vocabulary), `schema_validation_status`, `raw_response_available`, `raw_response`, `finish_reason`, `usage` (including `reasoning_tokens` and `cost`), `response_id`, `request_sha256`, and `planner_config`.
- **Single-query plans are valid:** `["water use effectiveness AWS"]` is classified `planner_status="success"`, `fallback_used=False`.
- **Original question preserved on fallback:** any empty, truncated, malformed JSON, or invalid-schema output falls back explicitly to `[question]`.
- **`SubmissionPipelineConfig.config_sha256()` unchanged:** planner controls are passed outside the M1/retrieval config dataclass so existing Stage 17 checkpoints remain compatible.

---

## 4. Bounded 10-Question Planner Pilot (PREPARED — NOT DISPATCHED)

Defined in `STAGE18B_PLANNER_PILOT_MANIFEST.json` and `STAGE18B_PLANNER_PILOT_BUDGET.csv` using **exposed Gate 3 development questions only** (zero-touch validation IDs untouched):

- **Token-exhausted fallbacks (3):** `q004`, `q023`, `q032`
- **Sub-256 unresolved fallbacks (3):** `q149`, `q156`, `q515`
- **Successful controls (4):** `q008`, `q009`, `q015`, `q025`
- **Arms:** `P1` and `P2` (20 planner-only requests total; `P0` is referenced from historical receipts).
- **Model:** `deepseek/deepseek-v4.1-flash-1017` (`prompt=$0.000000036/tok`, `completion=$0.0000005/tok` from `openrouter_models_snapshot.json`).
- **Conservative budget reservation (`conservative_reservation_usd`):**
  - `P1` (10 reqs): **`$0.002091224`**
  - `P2` (10 reqs): **`$0.003371224`**
  - Combined (20 reqs): **`$0.005462448`** (suggested hard cap: **`$0.011`**).
- **Execution note:** When authorized, dispatch via a planner-only runner (not full `submit_pipeline.py`, which would also trigger M1 answer calls).
