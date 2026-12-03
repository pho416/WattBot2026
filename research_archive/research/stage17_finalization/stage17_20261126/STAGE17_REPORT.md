# WattBot 2026 — Stage 17: Answer Reliability & Unified Pipeline Finalization Report

**Date**: 2026-11-26  
**Promoted Experimental Backbone**: **`D_v2_dedup`** (`Kohaku Dense + BM25/BM25L Fusion + Packer V2 + Safe Dense Deduplication + C2 + Vector Ties + M1 reasoning=medium + deterministic_v2`, validated at **0.9279** on 77 Qs with `0` answer regressions and `-25.2%` cost).  
**Status**: **Gate 1 executed & Contract V2 rejected (`\$0.034399`, `0` unresolved); visual admission defects on `q576` repaired & 6-point consistency audit passed (`min_vl_prob=0.0`); `q511` genuine cache-miss live GAVE V6 enrichment verified; Gate 2 preflight verified (`24` logical / `10` unique new / `4` reused Stage 16 M1, `\$0.0130` expected / `\$0.0524` max — NOT executed, awaiting authorization); `33/33` focused tests passed. Fresh 60-question independent validation cohort preserved untouched.**

---

## 1. Residual Failure Diagnosis (6 Answer Failures + 8 Partial Citations on `D_v2_dedup`)

### 1.1 Six Remaining Answer Failures (`71/77` = `92.21%` Answer Accuracy)
| QID | Gold → `D_v2_dedup` Pred | Earliest Supported Mechanism | Stage 17 Disposition |
|---|---|---|---|
| **`q511`** | `0` `['patterson2021']` → `is_blank` | **Historical**: raster chart evidence absent (RAFR/GAVE disabled in Stage 16; initial cache-only provider fell back). **Current**: live GAVE V6 on cache miss enriches `Figure 4` (`Evolved Transformer 29.0` vs `Transformer 28.8 BLEU`). | Evaluated in Gate 2 (3-arm A vs B vs C) |
| **`q565`** | `[1.85,2.1]` → `2.870` (`['xia2024']`) | **Figure-scope ambiguity** (Stage 12 `SCOPED_TIE_2` injects both Fig. 4 `2.870s` and Fig. 5 `1.970s`) | General source/figure-scope binding clause in Contract V2; accept if unresolved |
| **`q220`** | `[3.21,3.35]` `['amazon2023','li2025b']` → `4.53` `['amazon2023','shehabi2024']` | **Source & operand binding** (both `amazon2023` `0.18` and `li2025b` `3.14` present alongside `shehabi2024` `4.35`) | General source/stage binding clause in Contract V2 |
| **`q440`** | `increased water consumption` → `...required for cooling` (`Cit=1.000`) | **Categorical verbosity** (trailing explanatory clause fails exact match) | General categorical conciseness clause in Contract V2 |
| **`q506`** | `system level` → `system-level measurement` (`Cit=1.000`) | **Categorical phrasing** (redundant head noun `"measurement"` fails exact match) | General categorical conciseness clause in Contract V2 |
| **`q482`** | `13` → `13.02` (`['shen2024']`, `Cit=1.000`) | **Gold integer rounding** (`30,000/96/24 = 13.0208` vs `±0.1%` tolerance on `13`) | Precision-cue clause only (no universal integer rounding); accept if unresolved |

### 1.2 Eight Partial-Citation Cases (`val_ok=1`, `Cit F1 < 1.0`)
- **6 of 8 are `REDUNDANT_ONLY`** (`q162, q212, q301, q438, q454, q468`): **100% gold-citation recall**, penalized solely for citing secondary corroborating papers alongside the primary source.
- **2 of 8 are `BOTH_MISSING_AND_REDUNDANT`** (`q016`: missed `amazon2023`, added `guidi2026`; `q576`: missed `luccioni2025c`, added `chen2025grid`).

---

## 2. Independently Configurable Interventions & Unified Submission Pipeline

- **Answer Contract V2** (`repro/stage17/answer_contract_v2.py`): Four independently toggleable, generalizable clauses (`enable_categorical_conciseness`, `enable_minimal_sufficient_citations`, `enable_source_operand_binding`, `enable_precision_cues`) injected cleanly before the JSON schema block. Zero QID rules, zero hard-coded `ref_id`s, zero universal integer rounding.
- **Multimodal Integration (`D_v2_dedup` + RAFR-v1 / `Qwen3-VL-Reranker-2B` / Live GAVE V6)**:
  - *Historical cache-only check*: `q504` enriched (`Fig. 2`); `q001, q003, q007, q014, q021, q511` fell back byte-identically when no historical V6 receipt existed.
  - *Current repaired live path (`min_vl_prob=0.0`)*: `q511` (`patterson2021::p9::fig4`) and `q504` (`wu2021a::p2::fig2`) are both `enriched` through all 4 admission layers; `q576` triggers `corroborate_cited_figure` (`jegham2025` Figs. 4 & 5) and is rejected at Layer 2 (`entity_scope_disjoint`) with byte-identical fallback; `q001, q003, q007, q014, q021` remain byte-identical fallbacks. *(Validation scope is bounded to these tested cases; no claim of corpus-wide visual validation is made prior to Gate 2 & Gate 3.)*
- **Unified End-to-End Submission CLI** (`repro/stage17/submit_pipeline.py`):
  - **Candidate Reproducible Command (Pre-Downstream Selection; `--no-contract-v2` after Gate 1 rejection, `--vl-min-prob 0.0` default)**:
    ```bash
    /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python \
      repro/stage17/submit_pipeline.py \
      --mode test \
      --out-dir outputs/submissions/stage17_final_317q \
      --budget-cap 1.35 \
      --packer-v2 --dense-dedup --rafr-visual --live-v6 --vl-reranker --no-contract-v2
    ```
    *(Add `--dry-run` for zero-spend offline assembly verification; dry-run outputs are physically isolated in `checkpoint_test_dry_run.jsonl` / `submission_test_dry_run.csv`.)*

---

## 3. Validation Manifests & Synchronized Budget Reconciliation

| Gate | Manifest | Scope & Reuse | New Unique Calls | Expected / Actual Cost | Conservative Max | Status |
|---|---|---|---:|---:|---:|---|
| **Gate 1 — Dev Contract V2 Ablation** | `STAGE17_DEV_CONTRACT_V2_MANIFEST.json` | 24q (`24` Stage 16 `D_v2_dedup` baselines reused) | 24 (dispatched) | **\$0.034399** (actual) | \$0.1248 | **EXECUTED & REJECTED** (`0` unresolved) |
| **Gate 2 — 3-Arm Visual (`A` vs `B: A1-E0` vs `C: GAVE V6`)** | `STAGE17_VISUAL_COMPARISON_MANIFEST.json` | 8q × 3 arms = **24 logical** (`4` Stage 16 M1 reused: `q511:A`, `q576:A=B=C`; `10` deduped control twins) | **10** | **\$0.0130** | **\$0.0524** | **PREFLIGHT VERIFIED — AWAITING AUTH** |
| **Gate 3 — Fresh Unexposed Independent Validation** | `STAGE17_FRESH_IND_VAL_MANIFEST.json` | **60q** (stratified from 101 unexposed `train_QA.csv` Qs; `0` overlap with Gate 2) | 60 (+ planner) | **\$0.1050** | \$0.3720 | **PRESERVED UNTOUCHED** |
| **Gate 4 — Full 317-Question Kaggle Test Submission** | `data/raw/test_Q.csv` | 317q | 317 (+ planner) | **\$0.6800** | \$1.3500 | **PENDING SELECTION** |

- **Account Reconciliation** (`STAGE17_BUDGET_AND_READINESS.json`): Live OpenRouter remaining balance = **\$1.700589** (**\$1.433792** net spendable after **\$0.266797** historical unresolved buffer; Stage 15, Stage 16, and Stage 17 Gate 1 unresolved = **\$0.000000**).
- **Focused Tests**: `pytest -q tests/test_stage17_unified.py tests/test_stage16_fusion_packer.py tests/test_stage15_reasoning.py tests/test_stage14_v6.py tests/test_stage14_rafr.py` → **33/33 passed**.

---

## 5. Critical Submission-Path Visual & Resume Verification (GPU154)

Auditing the unified entrypoint revealed three critical submission-path defects that have now been repaired and verified live on GPU154 (zero paid API calls):

1. **Live GAVE V6 on Receipt-Cache Miss (`repro/stage17/live_visual_runtime.py`)**: Previously `submit_pipeline.py` used a cache-only receipt provider, causing every unseen figure (including `q511` and all unseen `test_Q.csv` figures) to fail at `skipped_no_receipt`. Now `make_unified_v6_receipt_provider()` treats historical receipts strictly as optional acceleration caches and automatically invokes the live Stage 14 GAVE V6 stack (`figure_bytes` -> `PP-OCRv5` in `venv-paddle` -> `ChartDete/CACHED` structural & bar detectors in `wattbot-chartdete-env` -> frozen `Qwen3.5-9B` in `venv-vlm` across 2 idle GPUs with per-step NVML polling) on any cache miss.
2. **Live `Qwen3-VL-Reranker-2B` Execution**: Wired `candidate_reranker` into `repro/stage14_rafr/rafr_adapter.py` and `run_live_vl_reranker()` into `submit_pipeline.py`, so `--vl-reranker` executes `Qwen/Qwen3-VL-Reranker-2B` (`rev 4bd860ac...`) on CUDA in `venv-vlm` to rerank bounded RAFR candidates before V6 perception (evaluation path and submission path execute identical components).
3. **Genuine Cache-Miss Live Verification on `q511` (`patterson2021::p9::fig4`)**:
   - Executed `submit_pipeline.py --mode validate --qids q511 --dry-run --packer-v2 --dense-dedup --rafr-visual --live-v6 --vl-reranker --contract-v2` into `live_v6_cache_miss_q511` (`0` paid API calls, `109.6s` total):
     - `Qwen3-VL-Reranker-2B`: `cache_hit=False`, `scored_count=5`, `12.96s`, ranked `patterson2021::p9::fig4` #1 (`vl_prob=0.8056`).
     - Live GAVE V6: `PP-OCRv5` (`7.11s`) -> `ChartDete` structural (`14.47s`) -> `ChartDete` bar (`14.38s`) -> `Qwen3.5-9B` (`32.64s`, `status=ok`, `eos=True`), total `68.69s`.
     - Admitted `Figure 4` (`status=enriched`), extracting the exact relation proving gold `False` (`0`): *"At x=220, the Evolved Transformer series is positioned above the Transformer series on the WMT'14 EN-DE BLEU axis"* (`29.0` vs `28.8` BLEU).
4. **Checkpoint/Resume Safety & Dry-Run Isolation**: Dry-run outputs are physically separated into `checkpoint_{mode}_dry_run.jsonl` / `submission_{mode}_dry_run.csv`, and `load_validated_checkpoint()` fails closed on any `dry_run` mismatch, `config_sha256` mismatch, or missing `request_sha256`.

---

## 4. Section 7 Integration-Driven Repairs & End-to-End Verification

Integration testing of `repro/stage17/submit_pipeline.py` exposed four concrete defects that were repaired and re-verified offline before freezing `STAGE17_FROZEN_UNIFIED_CONFIG.json`:

1. **Citation Validation & Authenticated `ref_url` / `supporting_materials` Grounding**: Replaced placeholder `"provided"` CSV fields with `validate_and_ground_citations()` backed by `data/raw/metadata.csv` (122 corpus documents, UTF-8 BOM safe) and the serialized prompt's visible `[ref_id=...]` set — dropping unknown or out-of-context hallucinated IDs, resolving real `ref_url` lists, populating document-title `supporting_materials`, and preserving strict `is_blank` NA blanking.
2. **Multi-Query Planner Cache Schema & Live Budgeted Fallback**: Fixed `load_planner_cache()` to parse both Stage 13 `EVAL_MANIFEST.json` (`questions[*].planner.queries`) and Native20c `PLANNER_FREEZE.json` (`plans[*].queries`) — restoring all 77 frozen 3-query sets — and wired budgeted live 1–3 query decomposition (`_generate_live_planner_queries`, durably persisted to `planner_cache_{mode}.jsonl` under `Stage15BudgetLedger`) so live validation/test runs never silently degrade to single-query retrieval.
3. **RAFR / V6 Receipt Cache & Optional VL-Reranker Wiring**: Added `--v6-receipt-dir` and `--vl-reranker` CLI hooks and recorded `vl_reranker_enabled`, `visible_ref_ids`, `planner_mode`, and `byte_identical_fallback` in per-question receipts.
4. **Source-Precision Audit on `q482`**: Verified original wording (*"estimate the total wall-clock time in days required to pre-train the JetMoE-8B model"*) and `shen2024` passages (`30,000 H100 GPU hours`, `96 H100s`). `30,000 / 96 / 24 = 13.02083...`; no generalizable rule justifies forcing integer rounding to `13` under `Score.py`'s `±0.1%` tolerance. Accepted cleanly as a scorer mismatch rather than adding a harmful rounding heuristic.
5. **Verified Offline E2E & Exact Resume (`e2e_verify_v2`, `q021, q222, q504, q565`)**:
   - **Run 1 (Fresh)**: `processed_new=4`, `exported_rows=4`, `spend_usd=0.000000` (`q222` & `q565` loaded 3 cached planner queries; `q504` RAFR enriched `Fig. 2`; `q021/q222/q565` byte-identical nonvisual fallbacks; `q565` vector `SCOPED_TIE_2`; all 4 Contract V2 clauses active).
   - **Run 2 (Resume on identical `--out-dir`)**: `processed_new=0`, `exported_rows=4`, `spend_usd=0.000000`.

---

## 8. Targeted Visual Admission Correctness Audit (`q576` Root-Cause Repair)

Replaying `q576` with `min_vl_prob=0.0` (disabled) against cached perception artifacts exposed two generalizable correctness defects in RAFR (unrelated to reranker thresholds):

1. **Stage 0 Visual-Need Trigger (`rafr_ranker.py`)**: Bare `\bfigure\b` matched numeric prose idioms (*"the per-search figure ... is 0.3 Wh"*), falsely classifying `q576` as `explicit_visual`. Repaired to require visual figure syntax (`fig(?:ure)?\.?\s*\d+` or `(?:in|from|on|of|by|shown in|depicted in|according to) (?:the |this )?figure`).
2. **Layer 2 Question Relevance (`rafr_adapter.py`)**: Even when triggered, `pronk2025::p5::fig4` (3B open models in Joules: `pythia-2.8B, bloom-3b, dolly-v2-3B, RedPajama-3B`) passed Layer 2 on `q576` (`GPT-4o` vs `conventional search` in `Wh`) with `matched_entities=[]` and `matched_measures=[]` solely via generic word `"times"` (`len(overlap)==1`) plus bare `unit_measure_matched` (`J` ↔ `energy_use`).
   - **Before**: Any 1-token overlap (including filler words like `"times"`) or bare unit match admitted the chart regardless of disjoint named entities.
   - **After**: Excluded generic non-domain filler words (`_GENERIC_OVERLAP_TERMS`) from substantive Layer 2 overlap and added conservative `entity_scope_disjoint` rejection when the question names concrete entities (`GPT-4o`, excluding broad tokens like `AI`/`Wh`), `matched_entities=[]`, chart observations enumerate named entities, and substantive overlap `< 2`.
3. **Verification with `min_vl_prob=0.0` Disabled**:
   - **`q576`**: Direct Layer 2 on `pronk2025::p5::fig4` now rejects (`admitted=False`, `entity_scope_disjoint:question_entities=['GPT-4o', 'GPT'],matched_entities=[]`); E2E `q576` falls back byte-identically.
   - **Preserved Positive Controls**: `q511` (`enriched Figure 4`), `q504` (`enriched Fig. 2`), and complementary-terminology unit test (`Llama-3 electricity demand` vs chart `Llama-3` + `kW` wall-plug draw → `admitted=True`).
   - **Rejected Negative Controls**: `q001, q003, q007, q014, q021` (all byte-identical `fallback`).
   - **`--vl-min-prob` Default**: Set to `0.0` (disabled by default; `0.35` retained only as an optional experimental efficiency flag). Gate 2 manifest requests (`24` logical / `10` unique new) remain unchanged. Focused pytest suite: **`33/33` passed**. *(Candidate configuration remains pre-final pending Gate 2 & Gate 3 downstream selection.)*

---

## 9. Final Visual Admission Consistency Check (All 6 Checks Passed, Zero Paid Calls)

1. **`q576` Trigger Path Resolved**: Before the Stage 0 repair, `"the per-search figure ... is 0.3 Wh"` falsely matched bare `\bfigure\b` → `explicit_visual`. After the repair, `q576` no longer matches `explicit_visual`; its actual runtime receipt triggers `corroborate_cited_figure` solely because retrieved `jegham2025` prose explicitly cites Figures 4 & 5 (`cited_figures_in_prompt: {"jegham2025": ["4", "5"]}`).
2. **All 4 Admission Layers Verified on Positives (`apply_unified_post_retrieval`)**:
   - **`q511`**: `status=enriched`, `Figure 4` — Layer 1 authenticated; Layer 2 `passed=True` (`ent=['Transformer', 'Evolved Transformers', 'WMT', 'EN', 'DE', 'BLUE']`); Layer 3 `bound_or_partial`; Layer 4 `partial_or_operand_contribution`.
   - **`q504`**: `status=enriched`, `Fig. 2` — Layer 1 authenticated; Layer 2 `passed=True` (`ent=['Yr1-Q1', 'Yr2-Q2', 'AI', 'Facebook', 'Year']`); Layer 3 `bound_or_partial`; Layer 4 `partial_or_operand_contribution`.
3. **`q576` Rejection with `min_vl_prob=0.0`**: Through `apply_unified_post_retrieval` using cached `live_control_q576` receipts (`pronk2025::p4::fig3`, `fig2`, `p5::fig4`), Layer 1 rejects `fig3`/`fig2` (`invalid_raw_evidence_schema`) and Layer 2 rejects `fig4` (`admitted=False`, `entity_scope_disjoint:question_entities=['GPT-4o', 'GPT'],matched_entities=[]`, `matched_terms=[]`) → `status=fallback`, `byte_identical_fallback=True`.
4. **Multi-Entity & Complementary-Terminology Preservation**: Verified `admitted=True` with zero contradictions on multi-entity partial operand (`Llama-3` vs `GPT-4o`, chart showing `Llama-3` MWh), multi-entity family alias (`Gemma2` vs `BLOOM`, chart showing `BLOOM-176B` t CO2eq), and entity-free complementary unit (`hyperscale data center WUE` vs chart `Site A` `0.36 L/kWh`).
5. **`vl_reranker_min_prob=0.0` Consistency**: Verified `0.0` across `SubmissionPipelineConfig.vl_min_prob`, `submit_pipeline.py --vl-min-prob`, `run_live_vl_reranker(min_vl_prob=0.0)`, and `STAGE17_FROZEN_UNIFIED_CONFIG.json`.
6. **Gate 1 Untouched & Gate 2 Manifest Integrity**: Gate 1 (`GATE1_PAIRED_SUMMARY.json` / `BUDGET_LEDGER.json`) verified untouched (`n=24`, `$0.034399`, `0` unresolved); all **`24/24`** Gate 2 Arm A/B/C `request_sha256` hashes in `STAGE17_VISUAL_COMPARISON_MANIFEST.json` verified exact-match (`10` unique new calls, `4` Stage 16 M1 reused logical requests, `0` drift). Fresh 60-question independent validation cohort preserved untouched.

---

## 10. Gate 2 Executed Results — Three-Arm Visual Comparison (**Arm B `RAFR + A1-E0` Selected**)

Executed `repro/stage17/run_gate2_visual_comparison.py` under dedicated ledger `gate2_visual_eval/BUDGET_LEDGER.json` (**`\$0.006889`** actual spend / `\$0.0524` cap, `10/10` completed, `0` unresolved; `209,012` prompt / `3,385` completion / `2,104` reasoning tokens; mean latency `7.74s`, total `77.36s`; `24/24` exact manifest hashes verified, `4` Stage 16 M1 logical responses reused, `10` control twins deduplicated):

| Arm (`8q`, `24` logical requests, identical `M1` + `deterministic_v2` + `--no-contract-v2`) | Official Weighted | Answer Accuracy | Citation F1 | NA Accuracy | Delta vs A |
|---|---:|---:|---:|---:|---:|
| **A**: `D_v2_dedup` (nonvisual baseline) | 0.872917 | 0.875000 (`7/8`) | 0.833333 | 1.000000 | — |
| **B**: `D_v2_dedup + RAFR + A1-E0` | **0.991667** | **1.000000 (`8/8`)** | **0.958333** | **1.000000** | **+0.118750** |
| **C**: `D_v2_dedup + RAFR + GAVE V6` | 0.872917 | 0.875000 (`7/8`) | 0.833333 | 1.000000 | +0.000000 |

- **Visual Admission & Per-Question Outcomes**:
  - **`q511`** (`patterson2021::p9::fig4`, gold `0` `['patterson2021']`): Arm A `is_blank` (`0.0/0.0`); **Arm B (`A1-E0`, enriched `Figure 4`) → `0` `['patterson2021']` (`1.0/1.0` — RECOVERED!)**; Arm C (`GAVE V6`, enriched `Figure 4`) → `is_blank` (`0.0/0.0`). `A1-E0` captured the global trend across `x=50..250`, whereas `GAVE V6` reported only a single-point relation at `x=220`, causing `M1` to abstain.
  - **`q504`** (`wu2021a::p2::fig2`, gold `2.9` `['wu2021a']`): All 3 arms (`A`, `B` enriched, `C` enriched) scored `2.9` `['wu2021a']` (`1.0/1.0`).
  - **6 Controls (`q576, q001, q003, q007, q014, q021`)**: `6/6` byte-identical `fallback` across Arms A, B, and C with **zero regressions** (`q001=53`, `q003=Alphabet`, `q007=5`, `q014=3.67`, `q021=is_blank` all `1.0/1.0`; `q576=0` `1.0/0.6667`).
- **Recommended Perception Configuration**: **Select `RAFR-v1 + Qwen3-VL-Reranker-2B (min_vl_prob=0.0) + A1-E0` (Arm B)** over `GAVE V6` (Arm C) and nonvisual (Arm A): `+0.118750` official weighted score (`8/8` accuracy, `0` control regressions) and `2.5×` faster local perception (`27.3s` vs `68.7s`, single VLM pass without PP-OCRv5/ChartDete dependency). *(Note: bounded 8-question comparison with `q511` as the discriminating visual case; full generalization remains to be measured on the untouched 60-question Gate 3 cohort.)*

---

## 11. Gate 3 Independent Validation Preparation (Zero Paid Calls, Zero Gold Inspection)

Prepared frozen **v2** manifest `STAGE17_GATE3_IND_VAL_MANIFEST_V2.json` and isolated output directory `gate3_ind_val_60q/` using the **exact same 60 genuinely unexposed question IDs** (`cohort_ids_sha256=2bf30c80...`, `0` overlap with Gate 1 & Gate 2, `0` gold labels read):

- **Compatibility & Wiring**: Upgraded `STAGE17_FRESH_IND_VAL_MANIFEST.json` (v1 had no frozen Gate 2 config) to `STAGE17_GATE3_IND_VAL_MANIFEST_V2.json` pinned to `config_sha256=060b937a...`: `D_v2_dedup + RAFR-v1 (repaired 4-layer admission) + Qwen3-VL-Reranker-2B (min_vl_prob=0.0) + A1-E0 (live on cache miss, isolated from GAVE V6 caches) + M1 reasoning=medium + deterministic_v2=True + --no-contract-v2`.
- **Historical Compatibility**: `0` compatible historical planner outputs and `0` compatible historical M1 responses (all 60 questions genuinely unexposed → `60` budgeted 3-query planner calls + `60` answer calls = `120` unique calls, `0` duplicates).
- **Recalculated Live Cost & Reservation** (live OpenRouter pricing verified 2026-11-27: `\$0.025/M` prompt, `\$0.25/M` completion, `\$0.0015/M` cache read; live balance `\$1.693699`, net spendable `\$1.426902` after `\$0.266797` historical buffer, `\$0.000000` unresolved across Stages 15, 16, Gate 1, Gate 2):
  - **Expected cost (live pricing)**: **`\$0.0530`**
  - **Conservative fail-closed max (live pricing)**: **`\$0.2243`**
  - **Recommended `--budget-cap` (Stage 15 worst-case drift pricing used by `Stage15BudgetLedger` pre-call reservation)**: **`\$0.3939`**
- **Focused Tests**: `34/34` passed (`tests/test_stage17_unified.py` + Stage 14–16 suites). Stopping here and awaiting explicit Gate 3 spending authorization.

---

## 12. Gate 3 Official Independent Validation Results (60 Unexposed Questions)

Executed `repro/stage17/run_gate3_ind_val.py` strictly blind through `submit_pipeline.py` (`config_sha256=060b937a...`: `D_v2_dedup + RAFR-v1 repaired 4-layer admission + Qwen3-VL-Reranker-2B (min_vl_prob=0.0) + live A1-E0 + M1 reasoning=medium + deterministic_v2=True + --no-contract-v2`) into isolated `gate3_ind_val_60q/`:

- **Budget, Tokens & Runtime** (`gate3_ind_val_60q/ledger_validate.json`):
  - **API Calls**: `120/120` completed (`60` planner + `60` M1 answer), **`0` unresolved**.
  - **Actual Spend**: **`\$0.078162 / \$0.3939`** authorized (`\$0.006316` planner + `\$0.071846` answer).
  - **Tokens & Latency**: `1,605,482` answer prompt / `28,483` completion / `21,318` reasoning tokens; mean answer latency **`3.80s`**.
  - **Runtime Defect Repaired During Resume (`58/60 → 60/60`)**: `q555` exceeded the historical 256 KB route/C2 pre-dedup limit; added `route_byte_bound` catch in `fusion_packer_v2.py` and oversized pre-dedup wrapper in `submit_pipeline.py` (preserving exact `config_sha256`, zero duplicate billing on the 58 resumed questions).
- **Official `Score.py` Metrics (`60` Unexposed Questions)**:
  - **Official Weighted Score**: **`0.813556`**
  - **Answer Accuracy**: **`0.800000` (`48/60`)**
  - **Citation Precision**: **`0.816667`** | **Citation Recall**: **`0.822222`** | **Citation F1**: **`0.817778`**
  - **NA Accuracy**: **`1.000000`** (`2/2` NA, `10/10` boolean)
- **Accuracy by Category**: `is_NA` `100.0%` (`2/2`), `boolean` `100.0%` (`10/10`), `table_flagged` `87.5%` (`7/8`, `0.9375` Cit F1), `other_num_or_cat` `79.5%` (`31/39`, `0.8718` Cit F1), `math_flagged` `60.0%` (`6/10`), `multi_doc` `55.6%` (`5/9`), `figure_flagged` `50.0%` (`1/2`: `q264` solved, `q410` abstained).
- **Visual Outcomes**: `23` triggered, `20` `Qwen3-VL-Reranker-2B` executed, `20` live `A1-E0` executed, **`15` enriched**, **`45` byte-identical fallbacks**.
- **Failure Mechanism Breakdown (`12` Answer Failures + `5` Partial Citations)**:
  - `2` deterministic formatting/serialization defects (correct values & gold citations!): `q171` (`100,000` vs `100000`, `['agl2025']`), `q515` (`15,14.6` vs `(15,14.6)`, `['wpf2026']`).
  - `1` rounding/precision tolerance (`q052`: `2.907` vs `2.9`, `['luccioni2024']`).
  - `6` source/multi-doc retrieval or binding mismatches (`q009, q029, q156, q176, q221, q451`).
  - `3` false abstentions (`q189, q252, q410`).
  - `5` partial citations on correct answers (`q057, q086, q138, q150, q190`).
