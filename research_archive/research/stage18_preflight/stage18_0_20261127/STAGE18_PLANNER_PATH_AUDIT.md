# Stage 18.0 — Planner Execution-Path Forensic Audit (`P0-3`)

## 1. Executive Resolution of the Configuration Discrepancy

A critical discrepancy existed between prior configuration reports (`reasoning_enabled=false`, `max_output_tokens=512`) and Stage 17 Gate 3 execution (`max_tokens=256`, internal reasoning active, `21/60` single-query literal fallbacks). Static code inspection and ledger verification **100% resolve this discrepancy**: **three separate planner implementations** coexist in the repository, and Stage 17 Gate 3 executed the third (hardcoded) implementation rather than Kohaku's `LLMQueryPlanner`:

| Planner Implementation | Source Location | Model | `max_tokens` / `max_output_tokens` | Reasoning Setting | Actually Executed in Gate 3? |
|---|---|---|---|---|---|
| **1. Stage 8F/9 Kohaku `LLMQueryPlanner`** | `repro/stage8f/native_multiarm_runner.py:L57,L244-L245,L718,L983` | `deepseek/deepseek-v4.1-flash-1017` | **`512`** (`PLANNER_LIMIT`) | **`{"enabled": False}`** (enforced at `L1232`) | **No** (used to build historical Stage 13 `EVAL_MANIFEST.json` & `PLANNER_FREEZE.json` caches only) |
| **2. `semantic_candidate` Runtime Planner** | `configs/inference/semantic_candidate.json:L8,L47-L53` | `deepseek/deepseek-v4.1-flash-1017` | **`2048`** (`semantic_runtime.planner`) | **`reasoning_enabled: false`** | **No** (unpromoted semantic runtime) |
| **3. Stage 17 Live Fallback Planner** | `repro/stage17/submit_pipeline.py:L544-L616` (`_generate_live_planner_queries`) | `deepseek/deepseek-v4.1-flash-1017` | **`256`** (hardcoded at `L558`) | **OMITTED from `req_body` (`L555-L563`)** — OpenRouter defaults DeepSeek v4.1 Flash to **reasoning ON** | **YES — all `60/60` Gate 3 questions** (since none were in Stage 13 / Native20c caches) |

---

## 2. Reconstructed End-to-End Planner Execution Path in Gate 3

```text
Question (train_QA.csv row)
  |
  v  repro/stage17/submit_pipeline.py:L812-L829
Cache Lookup: load_planner_cache([S13_DIR/EVAL_MANIFEST.json, N20_DIR/PLANNER_FREEZE.json, planner_cache_validate.jsonl])
  |-- (All 60 Gate 3 IDs missed historical caches -> planner_mode = "live_generated")
  v  repro/stage17/submit_pipeline.py:L544-L575 (_generate_live_planner_queries)
Request Payload Construction:
  {
    "model": "deepseek/deepseek-v4.1-flash-1017",
    "temperature": 0.0,
    "max_tokens": 256,                      # <-- HARDCODED 256 (vs 512 in Stage 8F)
    # "reasoning": OMITTED!                 # <-- Implicitly enables reasoning on OpenRouter!
    "messages": [
      {"role": "system", "content": _PLANNER_SYSTEM_PROMPT},
      {"role": "user", "content": question}
    ]
  }
  |
  v  L566-L589
Budget Reservation (Stage15BudgetLedger, arm_id="unified_stage17_planner") -> HTTP POST OpenRouter (timeout=90s)
  |
  v  L599-L607
Provider Response Handling:
  - Extracts choices[0].message.content (NOTE: raw response, finish_reason, and reasoning_tokens are NOT logged!)
  - Settles ledger with prompt_tokens, completion_tokens, actual_cost_usd, status="completed"
  |
  v  L609-L616
Parser & Silent Fallback:
  start = content.find("["); end = content.rfind("]")
  parsed = json.loads(content[start : end + 1]) if start != -1 and end > start else []
  qs = [str(x).strip() for x in parsed if str(x).strip()][:3]
  return qs or [question]                   # <-- SILENT FALLBACK: no error flag, no fallback tag!
  |
  v  L827-L829, L862-L863
Persisted to planner_cache_validate.jsonl as {"question_id": qid, "planner_queries": queries}
Recorded in checkpoint_validate.jsonl receipt ONLY as planner_mode="live_generated", planner_query_count=len(queries)
  |
  v  L836
Passed to Builder.build(q, queries, td_path / qid) -> Dense (Jina v3) + Lexical Fusion (BM25 + BM25L RRF)
```

---

## 3. Forensic Audit of All 60 Gate 3 Planner Receipts (and the 21/60 Fallbacks)

Inspecting all 60 `unified_stage17_planner` entries in `gate3_ind_val_60q/ledger_validate.json` against `planner_cache_validate.jsonl` and `submission_validate.csv` (`VERIFIED`) reveals that **the 21 single-query literal fallbacks do NOT share a single mechanism** — they split cleanly into **two distinct classes**:

| Outcome Category | Count | Share of 60 | `completion_tokens` | Exact QIDs | Verified Diagnosis |
|---|---:|---:|---|---|---|
| **A. Generation / 256-Token Reasoning Truncation (`SILENT_FALLBACK`)** | **`14`** | `23.3%` | **`== 256`** (exact cap on all 14) | `q004, q023, q032, q057, q134, q138, q153, q171, q219, q293, q334, q425, q451, q499` | **VERIFIED** (`14/14` hit `max_tokens=256` exactly while reasoning was implicitly enabled, exhausting the token budget before closing a JSON array; `L616` silently returned `[question]`). Includes audited failures **`q451`, `q057`, `q138`**, and `q171`. |
| **B. Sub-256-Token Single Literal Question (`SILENT_FALLBACK` or Literal Echo)** | **`7`** | `11.7%` | **`< 256`** (`52` on 4 Qs: `q156, q266, q471, q515`; `123` on `q149`; `204` on `q191`; `227` on `q392`) | `q149, q156, q191, q266, q392, q471, q515` | **PARTIALLY VERIFIED** (`raw_content` & `finish_reason` were not persisted by `_generate_live_planner_queries`). All 7 settled `status="completed"` with `qs == [question]` below `max_tokens=256`. Four (`q156, q266, q471, q515`) consumed **identical `completion_tokens=52`**, strongly indicating either a short non-JSON/empty content response triggering `qs=[] -> [question]` or a literal 1-element array echo. Includes audited failure **`q156`** (and `q515`). |
| **C. Successful 3-Query Decomposition** | **`39`** | `65.0%` | `66–249` (median `~155`) | Remaining 39 Gate 3 QIDs | **VERIFIED** (`len(queries) == 3`, valid JSON array parsed). |
| **D. Provider / HTTP / API Failures** | **`0`** | `0.0%` | — | None | **VERIFIED** (`60/60` settled `status="completed"`). |
| **E. 2-Query or Partial Decompositions** | **`0`** | `0.0%` | — | None | **VERIFIED** (`0` questions produced 2 queries or non-literal 1 query). |

### Key Analytical Finding on the "21/60 Truncations" Claim
- The earlier Gate 3 summary conflated all `21` 1-query fallbacks as `256`-token truncations.
- **Exact verified split**: **`14 / 60`** were `max_tokens=256` token-budget truncations, and **`7 / 60`** were **sub-256-token** fallbacks (`52`–`227` tokens) whose exact parse-vs-echo failure mode is **UNVERIFIED** because `_generate_live_planner_queries` discarded raw planner `content`, `reasoning_tokens`, and `finish_reason`!

---

## 4. Audit of Fallback & Observability Behavior

Verified directly in `repro/stage17/submit_pipeline.py:L599-L616` and `L826-L864`:
1. **Silent substitution**: Line `616` (`return qs or [question]`) silently substitutes `[question]` with **zero** warning, exception, or `planner_fallback=True` field.
2. **Misleading success telemetry**: Both `planner_cache_validate.jsonl` (which stores only `{"question_id", "planner_queries"}`) and `checkpoint_validate.jsonl` (`planner_mode="live_generated"`, `planner_query_count=1`) report a fallen-back call identically to a valid live planner output, and `ledger_validate.json` settles `status="completed"`.
3. **Unlogged diagnostics**: `_generate_live_planner_queries` does not record `finish_reason`, `reasoning_tokens`, `raw_content`, or `parse_status`, making post-hoc distinction between JSON parse failure, empty content, and literal echo impossible on the 7 sub-256 cases.
4. **No schema validation**: `L612-L613` accepts any JSON list (even `[]`, `[question]`, or strings containing non-query prose) without checking `isinstance(parsed, list)` or `finish_reason == "stop"`.

---

## 5. Evidence-Backed Recommendation for Workstream `R2` (Design Only — Not Implemented)

Because **both** `14/60` token-budget truncations **and** `7/60` sub-256 silent fallbacks occurred, disabling reasoning alone is **necessary but not sufficient**. The evidence supports a **5-part `R2` design** aligning Stage 17 with Stage 8F Kohaku's proven planner contract:

1. **Explicitly disable internal reasoning**: Add `"reasoning": {"enabled": False}` to `_generate_live_planner_queries` (matching `repro/stage8f/native_multiarm_runner.py:L718` and `configs/inference/candidate.json:L8`).
2. **Raise `max_tokens` from `256` to `512`**: Match Kohaku's `PLANNER_LIMIT` (`max_output_tokens=512`) so verbose multi-clause scientific questions never clip JSON closing brackets.
3. **Structured JSON / schema completeness validation**: Enforce `finish_reason == "stop"`, `isinstance(parsed, list)`, `1 <= len(qs) <= 3`, and verify non-empty query strings; optionally add `"response_format": {"type": "json_object"}` with `{"queries": [...]}` (or strict array extraction with `json.loads` validation) to eliminate the `52`-token sub-256 parse/echo failures.
4. **Explicit, non-silent fallback semantics**: When fallback to `[question]` occurs, explicitly record `planner_status` (`"ok"` vs `"fallback_truncated"` vs `"fallback_parse_error"` vs `"fallback_empty"`), `finish_reason`, `reasoning_tokens`, and `raw_planner_content` in `planner_cache_{mode}.jsonl` and `checkpoint_{mode}.jsonl` — never silently tag a failed call as `"live_generated"` with `len=1`.
5. **Preserve original question explicitly alongside decomposed subqueries** (or verify on dev whether `[question] + subqueries[:2]` vs `subqueries[:3]` avoids any degradation on direct-quote questions like `q171`/`q515`).
