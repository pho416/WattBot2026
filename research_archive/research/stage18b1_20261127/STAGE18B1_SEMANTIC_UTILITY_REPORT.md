# Stage 18B.1 — Semantic Query Utility & Pre-Dispatch Verification Report

## 1. Pre-Dispatch Verification Closure

### 1.1 Planner Execution Identity
- `SubmissionPipelineConfig.config_sha256()` remains unchanged for Stage 17 checkpoint compatibility.
- `P0`, `P1`, and `P2` are strictly distinguishable across all six required layers:
  1. **Effective planner config hash** (`PlannerConfig.config_sha256()`):
     - `P0`: `bf4c46a45034c65c8ade3dd63b20180747eae1d75e9268cefed9ed169437f9ce` (`reasoning` omitted, `max_tokens=256`, legacy coercion)
     - `P1`: `3cc0b534e80c92607b5e0e080ab12fb83b06c1a5266c7ff09b0227796561f0b6` (`reasoning={"enabled": false}`, `max_tokens=256`, strict schema)
     - `P2`: `6d8cb8b9f35797c322f6d718c0cf9216f8d78ca355a91a130e98939ee7fa6abd` (`reasoning={"enabled": false}`, `max_tokens=512`, strict schema)
     *(Full 64-char SHA-256 digests recorded in `STAGE18B1_PILOT_MANIFEST.json`.)*
  2. **Request hash (`request_sha256`)**: verified 3 distinct digests (`P0 != P1 != P2`) on all 10 cohort questions, and `P0` matched the historical Gate 3 ledger `request_sha256` 10/10.
  3. **Planner cache isolation**: updated `submit_pipeline.py::load_planner_cache` and `durable_planner_cache` so non-`P0` runs write to `planner_cache_{mode}_{name}_{sha[:12]}.jsonl` with `planner_config_sha256` and skip entries tagged with a different config hash (unit-tested in `test_planner_cache_isolation_across_configs`).
  4. **Pilot isolation**: `repro/stage18b/run_planner_pilot.py` forced fresh live generation for all 20 `P1`/`P2` requests with zero cache reuse.
  5. **Provider payload**: verified `deepseek/deepseek-v4.1-flash-1017` supports `reasoning` in `openrouter_models_snapshot.json`, and every `P1`/`P2` payload sent `"reasoning": {"enabled": false}` — confirmed live by **`reasoning_tokens = 0` on 20/20 responses**.

### 1.2 Serializer Closure Clarification (D1)
- `normalize_numeric_answer_value` in `repro/stage15/stage15_runner.py` uses **value shape only** — zero question-ID checks, zero gold-answer access, zero question-wording heuristics.
- **Why `100,000` is normalized while `15,100`, `1,234`, `12,345,678` are preserved:**
  - `100,000` has a post-comma group starting with `0` (`000`). In standard decimal notation, `000` is not a canonical standalone list element, so a thousands-grouped scalar is the only canonical reading.
  - `15,100`, `1,234`, and `12,345,678` have valid canonical integers on every side of the comma (`15` and `100`; `1` and `234`; `12`, `345`, and `678`). Without external answer-type metadata (not provided by `test_Q.csv`), a value-only serializer cannot distinguish a thousands-grouped scalar from a bare comma-separated numeric list.
- **Remaining D1 ambiguity (explicitly accepted):** A genuine thousands-grouped scalar whose post-comma groups all start with `[1-9]` (e.g., `1,234` or `12,345,678`) will NOT be stripped by D1. No further wording heuristics or serializer optimization campaign is opened.

---

## 2. Per-Question Semantic Utility Evaluation (`P0` vs `P1` vs `P2`)

All 20 live `P1`/`P2` requests returned valid JSON and valid schema (`finish_reason="stop"`, `reasoning_tokens=0`, completion tokens `6–43`). **Syntax was 100%, but semantic utility revealed two concrete non-budget failure modes:**

| QID | Group | P0 (Historical) | P1 (`reasoning=off, 256`) | P2 (`reasoning=off, 512`) | Semantic Utility Assessment |
|---|---|---|---|---|---|
| **`q451`** | A (token-exhausted) | Literal fallback (`ct=256`) | 2 queries (`ct=17`): GPU/node/system power measurement levels & hierarchy | 2 queries (`ct=17`): power measurement layer GPU/node level & accelerator/node levels | **Restored (P1 ≈ P2).** Both preserve intent, entity (`GPU`/`accelerator`), metric (`power consumption`), and multi-level scope. Minor term assumption (`node`/`system`) is useful for retrieval. |
| **`q057`** | A (token-exhausted) | Literal fallback (`ct=256`) | 1 query (`ct=16`, Cohere): `["False: one energy figure per request cannot separate prompt vs generation energy"]` | 3 queries (`ct=31`, DigitalOcean): prompt vs generation tokens, prompt processing vs decoding, long prompts vs long outputs | **P1 semantic failure (direct-answer leakage); P2 restored.** P1 emitted a `"False: ..."` answer assertion instead of neutral search queries. Because `ct=16` vs `31`, this was upstream provider variance, **not** a 256-token budget limit. |
| **`q138`** | A (token-exhausted) | Literal fallback (`ct=256`) | 1 query (`ct=6`, Novita): `["electricity generation"]` | 1 query (`ct=6`, Crusoe): `["electricity generation"]` | **Semantic failure in BOTH P1 and P2 (direct-answer leakage).** Both were hijacked by the question's `"Answer with a noun phrase of at most three words."` instruction and emitted a guessed answer instead of queries about closed-loop data center cooling water footprint. |
| **`q149`** | B (sub-256 unresolved) | Literal fallback (`ct=123`) | 3 queries (`ct=36`): ChatGPT `3 Wh`, GPT-4o `0.42 Wh`, comparison | 3 queries (`ct=39`): ChatGPT `3 Wh`, GPT-4o `0.42 Wh`, ChatGPT vs GPT-4o comparison | **Restored (P1 ≈ P2).** Both preserve both entities, both quantitative anchors, and comparison target. *(Historical `ct=123` cause remains undiagnosed.)* |
| **`q156`** | B (sub-256 unresolved) | Literal fallback (`ct=52`) | 3 queries (`ct=35`): global-average overhead multiplier, measured GPT-3 facility multiplier, comparison | 3 queries (`ct=34`): global-average multiplier, measured PUE GPT-3 facility, comparison | **Restored (P1 ≈ P2).** Both cover global-average vs measured GPT-3 facility operands. P2 introduces `"PUE"` (plausible domain synonym, minor assumption). *(Historical `ct=52` cause remains undiagnosed.)* |
| **`q515`** | B (sub-256 unresolved) | Literal fallback (`ct=52`) | 3 queries (`ct=36`): Wisconsin peak 2006 GW, 2024 GW, 2006–2024 decline | 3 queries (`ct=41`): Wisconsin peak 2006/2024 GW, decline, 17.1 GW projection | **Restored (P1 ≈ P2).** Both preserve entity, metric, unit (`GW`), and both target years (`2006`, `2024`). *(Historical `ct=52` cause remains undiagnosed.)* |
| **`q008`** | C (control) | 3 queries (`ct=141`) | 3 queries (`ct=35`): GPT-4o mini, GPT-4o comparison, efficiency | 3 queries (`ct=35`): identical to P1 | **Control preserved (P1 = P2).** Full entity, metric, and comparison preservation. |
| **`q015`** | C (control) | 3 queries (`ct=105`) | 3 queries (`ct=29`): Great Lakes Basin drinking water population | 3 queries (`ct=27`): Great Lakes Basin drinking water / public water supply population | **Control preserved (P1 ≈ P2).** Full entity, metric, and scope preservation. |
| **`q025`** | C (control) | 3 queries (`ct=139`) | 3 queries (`ct=43`, Cohere): 2020 Amazon/Microsoft/Meta/Google PPAs + big tech + hyperscalers | 1 query (`ct=14`, ModelRun): single combined query with all entities/year/metric | **P1 preserves 3-query control; P2 valid single-query plan.** P2's single query preserves all entities/year/metric but reduces lexical recall diversity relative to P0/P1. |
| **`q009`** | D (retrieval-depth diagnostic) | 3 queries (`ct=160`): household-years, U.S. households energy, GPT-3 training electricity | 1 query (`ct=11`): `["GPT-3 training electricity consumption household-years"]` | 1 query (`ct=11`): identical to P1 | **Valid single-query plan, but weaker cross-paper decomposition than P0.** Unlike P0, neither P1 nor P2 splits GPT-3 training energy from U.S. household electricity usage. This is distinct from (and would compound) the known lexical candidate-depth limitation. |

## 3. ECLL Evidence Demand Manifest Observational Diagnostics
- Running `build_demand_manifest` in shadow mode flagged `D1` as `unresolved` on `q057` (P1) and `q138` (P1 & P2) — aligning with the manual direct-answer-leakage finding — while also flagging `q015` facets as `unresolved` because the deterministic extractor lacks a `"drinking water population"` measure regex. This confirms that heuristic demand resolution is **observational only**, not a semantic ground truth or filter.
