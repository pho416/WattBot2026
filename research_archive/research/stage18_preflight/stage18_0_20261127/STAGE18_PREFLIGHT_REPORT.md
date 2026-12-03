# WattBot 2026 — Stage 18.0 Read-Only Preflight Audit & Baseline Freeze Report

**Audit Date (UTC)**: `2026-11-27`  
**Repository Root**: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`  
**Mode**: **STRICTLY READ-ONLY PREFLIGHT** (`0` source modifications, `0` paid API calls, `0` model inference, `0` GPU jobs, `0` unexposed gold labels inspected).

---

## 1. Executive Findings

1. **Canonical & Experimental Baselines Verified — With 5 Explicit Discrepancies Recorded**:
   - Git branch `main`, commit `7af8d62b0d0ffe5bb77478c2308bd76bd66f18a3` (2 pre-existing tracked diffs: `repro/stage8f/native_ab_runner.py`, `tests/test_native20_run.py`).
   - Canonical `configs/inference/candidate.json` (`sha256=2b3271a5...`) remains untouched at the Stage 9 baseline (`reasoning_enabled=false`, `native_max_output_tokens=4096`). `configs/inference/semantic_candidate.json` (`sha256=7b13d2e2...` — exact hash recorded in `STAGE18_BASELINE_FREEZE.json`) remains unpromoted and disconnected from Stage 17.
   - Stage 17 Gate 3 executed `repro/stage17/submit_pipeline.py` with `config_sha256=060b937a4e8a72aa51a5e96fb6ab727ee5622d1f0538ad45b1bbe96ff35b0d2a` (`D_v2_dedup + RAFR-v1 + Qwen3-VL-Reranker-2B [vl_min_prob=0.0] + A1-E0 + M1 [reasoning=medium, max_tokens=8192, temp=0.0, deterministic_v2=True] + --no-contract-v2`), scoring **`0.813556`** on 60 questions (`48/60 = 80.0%` Acc, `0.8178` CitF1, `2/2 = 100%` NA; `$0.078162`, `0` unresolved).
   - **Critical CLI Discrepancy (`DISC-1`)**: `submit_pipeline.py` defaults `--rafr-visual=False` and `--vl-reranker=False` (`L993, L996`), whereas Gate 3 explicitly passed `--rafr-visual --vl-reranker`. Reproducing the Gate 3 baseline requires explicit CLI flags.

2. **P0-1 Causal Reconstruction Verified (`12` Answer Failures + `5` Partial Citations = `17` Audited Cases)**:
   - All 17 primary mechanisms from the Stage 17 forensic audit are independently verified against retained checkpoints, FTS5/BM25L SQLite replays, A1-E0 JSON receipts, PNG renders, `stage15_runner.py`, and `Score.py` (`14/17` `VERIFIED`, `3/17` `PARTIALLY_VERIFIED` [`q029, q176, q057`] due to ephemeral `D_P`/`BD_C2` prompt bodies).
   - **Verified Negative Findings (Scoped Strictly to the Audited Gate 3 Cohort)**: `0` primary `PACKING_OMISSION`, `0` primary `EVIDENCE_PROPAGATION`, `0` primary `C2_RECOVERY_FAILURE`, `0` Safe Dense Dedup evidence losses, `0` `ARITHMETIC` errors, and `0` valid `metadata.csv` citation IDs dropped by `validate_and_ground_citations`.

3. **P0-2 Historical Experiments Prevent Duplication in Stage 18**:
   - Stage 13 **already tested and rejected**: raw BM25 depths `32/64/96` (`R2@64`: `0/50` independent gains, `72%` off-gold churn) and pure `BM25L@16`/`BM25L@64` (`L1/L2`: **`q469` regression** due to short-node displacement + `194` off-gold additions).
   - Stage 13 **explicitly left open** (`IMPLEMENTATION_DECISIONS.md:L34-L38`) *"length-aware lexical admission per node kind"* (paragraph/table channel alongside short-sentence BM25) — the exact structural mechanism needed for `q221` (`BM25L #1 -> RRF #20`) and `q189` (`BM25L #5 -> RRF #20`) while preserving `q469`.
   - Stage 17 Gate 1 **already tested and rejected** multi-rule `Answer Contract V2` (`-0.0064` score, `-17.36 pp` citation recall, `0/6` answer fixes). Stage 18 `S1`/`N1` must not revive heavy prompt contracts.

4. **P0-3 Planner Discrepancy Fully Resolved (`14` Truncations + `7` Sub-256 Fallbacks = `21/60`)**:
   - Stage 8F Kohaku `LLMQueryPlanner` used `reasoning={"enabled": False}, max_output_tokens=512`, whereas Stage 17 `_generate_live_planner_queries` (`submit_pipeline.py:L555-L616`) hardcoded `max_tokens=256` and **omitted `"reasoning"`**, causing OpenRouter to run reasoning ON!
   - Auditing all 60 ledger entries proves **`14/60`** hit `completion_tokens == 256` (token truncation) while **`7/60`** (`q149, q156, q191, q266, q392, q471, q515` — 4 at exact `52` tokens!) fell back to `[question]` **below 256 tokens** via silent `return qs or [question]` without logging `raw_content` or `finish_reason`.

5. **P0-4 ECLL Capabilities Exist in `wattbot/` But Are Disconnected From Stage 17**:
   - Every candidate symbol (`EvidenceChain`, `SourceAnchor`, `EvidenceCoverageDiagnostics`, `verify_operand_bindings`, `ScopeSelector`, `AnswerProof`, `table_geometry`) **is already implemented and unit-tested in `wattbot/`**, but **none** are imported by `repro/stage17/submit_pipeline.py` (`IMPLEMENTED_BUT_NOT_INTEGRATED`). Only `QuestionRequirements` / Layer 2 RAFR (`PARTIALLY_IMPLEMENTED`), `validate_and_ground_citations`, and `parse_native_answer(deterministic_v2=True)` (`IMPLEMENTED_AND_INTEGRATED`) run in the unified Stage 17 entrypoint.

6. **P0-5 Independent Validation Cohort Accounting Corrected (`41` Remaining Under Stage 17 Def; `15` Strictest All-Time Zero-Touch)**:
   - `train_QA.csv` has **`245`** total IDs.
   - Pre-Gate-3 Stage 17 exposure (`prepare_stage17_artifacts.py`) = `144` -> **`101`** pre-Gate-3 unexposed pool -> minus **`60`** Gate 3 IDs = **`41` remaining** (`sha256=f1dc8d26...`).
   - The earlier Gate 3 `REMEDIATION_PLAN.md` figure of `"~96"` was a **confirmed arithmetic error** (`156 - 60` instead of `101 - 60`).
   - Under the **strictest all-time repository-wide audit** (also excluding `26/41` IDs touched by pre-Stage-13 offline/counterfactual audits in `post_submission_0843_audit`, `stage8f_validation_closure`, `stage8d_hybrid_evidence`, and `native_ab_a_vs_d`), **`15`** IDs remain with **zero** historical touch anywhere in `outputs/research/` (`sha256=bbf50ef7...`).

---

## 2. Canonical Baseline & Major Discrepancies Summary

Full cryptographic hashes and fields are frozen in [STAGE18_BASELINE_FREEZE.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_preflight/stage18_0_20261127/STAGE18_BASELINE_FREEZE.json):

| Discrepancy ID | Severity | Finding |
|---|---|---|
| **`DISC-1`** | **HIGH** | `submit_pipeline.py` CLI defaults `--rafr-visual=False`, `--vl-reranker=False`, contradicting Gate 3's executed `--rafr-visual --vl-reranker`. |
| **`DISC-2`** | **HIGH** | Three divergent planner configs exist (`512`/reasoning OFF in Stage 8F vs `2048`/OFF in `semantic_candidate.json` vs `256`/omitted-ON in Stage 17 `_generate_live_planner_queries`). |
| **`DISC-3`** | **MEDIUM** | Canonical `configs/inference/candidate.json` stays at Stage 9 (`reasoning=false`, no Fusion/Packer V2/RAFR); Stage 17 unified config is experimental-only. |
| **`DISC-4`** | **LOW** | `STAGE17_FROZEN_UNIFIED_CONFIG.json` retains stale pre-Gate-2 status strings (`paid_api_calls_dispatched_for_gate2: 0`) even though its top-level `config_sha256_verified` (`060b937a...`) matches Gate 3. |
| **`DISC-5`** | **LOW** | Pre-existing tracked working-tree diffs in `repro/stage8f/native_ab_runner.py` and `tests/test_native20_run.py` (untouched by Stage 18.0). |

---

## 3. Stage 18 Experiment Readiness Assessment (`D1, R1, R2, V1, S1, N1`)

*Note: Per Section 7, no competition-score gains are projected here without new experimental evidence.*

| Workstream | Targets | Verified Root Cause | Existing Code to Reuse | Missing Implementation | Offline Feasibility | Required Regression Controls | Dependencies | Key Risks | Recommended First Experiment | Explicit PASS / FAIL Criteria |
|---|---|---|---|---|---|---|---|---|---|---|
| **`D1`** | `q171, q515` | `OUTPUT_FORMAT`: `deterministic_v2` keeps thousands comma (`100,000`) & unbracketed numeric list (`15,14.6`) | `parse_native_answer` (`stage15_runner.py:L265`), `validate_value` (`submission_csv.py:L42`), `Score.py` | Unit-gated thousands-comma stripper + bare numeric list bracketer | **100% offline (`$0.00`)** on all historical raw M1 responses | All historical raw checkpoints (`24q` Stage 15/G1, `8q` G2, `77q` Stage 16, `60q` exposed G3 diagnostic) | None (**READY NOW**) | Accidental mutation of ambiguous 2-value integer lists (e.g. `15,100`) | Offline replay of D1 unit-tested parser across all historical raw M1 JSONs + edge-case pytest | **PASS**: `q171` & `q515` -> `val_ok=1.0`, **0** regressions across all `169+` historical raw responses & unit tests. **FAIL**: Any regression on any scalar, range, list, boolean, or NA row. |
| **`R2`** | `q451, q057, q138` (+ `q156`) | `14/60` 256-tok reasoning truncations + `7/60` sub-256 silent fallbacks in `_generate_live_planner_queries` | Stage 8F `PLANNER_LIMIT` (`512`, `reasoning: False`), `Stage15BudgetLedger` | Set `reasoning={"enabled": False}`, `max_tokens=512`, JSON/schema check, non-silent fallback telemetry + raw response logging | Parser/schema tests offline; live planner validation requires tiny paid test (`~$0.002`) | `10` representative Stage 13/16 dev questions + exposed `q451, q057, q138, q156` diagnostic check | None (independent of `D1`; prerequisite before testing `R1` on live-planned queries!) | Changing query style could alter lexical ranks on previously solved dev questions | Live planner check on `10` dev questions verifying `0%` truncation, `0%` silent fallback, valid 1–3 queries | **PASS**: `0/10` truncations, `0/10` silent fallbacks, `100%` valid JSON arrays, explicit telemetry logged. **FAIL**: Any truncation, silent fallback, or degraded retrieval recall on dev controls. |
| **`R1`** | `q009, q156, q176, q189, q190, q221` | `FUSION_SELECTION` (`BM25L` #1/#5 tables cut at `RRF #20 > limit=16`) + anaphoric sentence splits (`;`, `U.S.`, `this data`) | `lexical_e2e.py` (`make_fusion_search`), `fusion_packer_v2.py`, `RankTracker`, `stage10a_evidence_recovery.py` | Node-kind-aware `BM25L` top-K paragraph/table floor (`r_bm25l <= 5`) + same-paragraph `[sK-1, sK, sK+1]` sentence stitching + persisted node-ID lineage receipt + `PUE/WUE` in C2 `UNIT_RE` | **Retrieval/packing 100% offline (`$0.00`)** on `77q` Stage 13/16 dev + `60q` exposed G3 diagnostic | **`q469` (mandatory!)**, `q222`, `q516`, `q220`, `77q` Stage 13/16 full gold-span survival & byte-budget audit | **`R2` completed first** (so planner truncation does not confound retrieval metrics) | Off-gold distractor churn (Stage 13 `R2/L1` lesson!) or `q469` short-node displacement | Offline `77q` Stage 13/16 + `60q` diagnostic retrieval/packing ablation measuring exact gold-span survival, `q469` preservation, and off-gold byte churn | **PASS**: Recovers `q189` & `q221` gold spans into packed prompt, preserves `q469` & `77q` gold-span coverage (`0` losses), stays within `20 KB` supplemental budget, low off-gold churn. **FAIL**: Any loss on `q469` or `77q` judged gold spans, or `>25%` off-gold churn without paired gain. |
| **`V1`** | `q410` | `VISUAL_PERCEPTION`: `A1-E0` emitted single-year `2007` bars without multi-year argmax relation or stacked-bar awareness | `live_visual_runtime.py`, `rafr_adapter.py`, `vl_reranker.py` (keep `min_vl_prob=0.0`) | Comparative/extrema relation prompt + stacked-vs-grouped instruction in `A1-E0` + Layer 2 `shows X, not Y` self-absence check (`q515`) | Local GPU `A1-E0` extraction offline (`$0.00` API); downstream M1 check on Gate 2 `8q` (`~$0.005`) | **`q264` (map legend)**, **`q511`**, **`q504`**, **`q576` (FP control)**, `8q` Gate 2 visual cohort | Independent of `R1/R2` | Regressing `q511` or `q504` extraction quality, or increasing false visual admissions on `q576` | Local GPU `A1-E0` replay on `q410`, `q264`, `q511`, `q504`, `q576`, `q515` inspecting JSON receipts & Layer 2 admission | **PASS**: `q410` receipt states `2007` is global maximum across `2005–2024` (and stacked height `~71M`), `q515` revenue chart rejected at Layer 2, `q264/q511/q504` preserved, `q576` rejected at `min_vl_prob=0.0`. **FAIL**: Any regression on `q511/q504/q264/q576`. |
| **`S1`** | `q029, q252, q086, q150` | `SOURCE_BINDING` (`q029`), `FALSE_ABSTENTION` (`q252`), `CITATION_ATTRIBUTION` (`q086, q150`) | `operand_verification.py`, `scope_selection.py`, `validate_and_ground_citations` | Lightweight opt-in scope/variant check or single-sentence primary-source citation cue (NO heavy Contract V2!) | Offline diagnostic replay of `operand_verification` on `q029/q221` (`$0.00`); M1 changes require paired `24q` dev eval | Gate 1 `24q` dev (`q053, q214` citation recall controls) + `is_NA=1` abstention controls | **`D1, R2, R1` settled first** (so prompt distribution is stable) | **HIGH**: Gate 1 proved prompt rules hurt citation recall (`-17.4 pp`); loosening abstention risks `-0.80` NA hallucinations | Offline scope-conflict feasibility probe using existing `operand_verification.py` before any M1 prompt edit | **PASS**: Resolves `>=1` target without losing citation recall on Gate 1 `24q` or causing any false answer on `is_NA=1`. **FAIL**: Any NA hallucination or `>1 pp` citation recall drop on `24q` dev. |
| **`N1`** | `q052` | `PRECISION`: `luccioni2024` prints both Table 2 `2.907` and prose `2.9` (`0.24% > 0.1%` `Score.py` tol) | `luccioni2024:sec6:p7`, `Score.py` | None justified yet (global rounding is harmful; only prose-range-vs-table provenance tagging is safe) | Offline audit (`$0.00`) | `q104` (`1.33`), `q023` (`33.33`), `q482` (`13.02`) | Lowest priority; **defer behind `D1, R2, R1, V1`** | **HIGH**: Any heuristic rounding risks breaking legitimate 3-decimal answers | Hold / document as known intra-paper precision boundary unless provenance-aware phrasing cues pass `77q` dev with `0` regressions | **PASS**: `0` regressions on `77q` dev numeric scalars. **FAIL**: Any regression on exact-decimal questions. |

---

## 4. Recommended Stage 18 Execution Order

1. **Stage 18A — `D1` (Deterministic Typed Serialization) + Baseline CLI/Lineage Hygiene**: Zero-spend offline verification across all historical raw responses (`q171, q515`), plus persisting compact node-ID lineage receipts in `checkpoint_{mode}.jsonl` so future audits have zero `D_P`/`BD_C2` blind spots.
2. **Stage 18B — `R2` (Planner Reliability Repair)**: Fix `_generate_live_planner_queries` (`reasoning={"enabled": False}`, `max_tokens=512`, JSON completeness validation, non-silent fallback telemetry) and verify on 10 dev questions (`~$0.002`).
3. **Stage 18C — `R1` (Node-Kind-Aware `BM25L` Floor + Same-Paragraph Sentence Stitching)**: Build strictly on Stage 13's open hypothesis (`IMPLEMENTATION_DECISIONS.md:L34-L38`), verify offline (`$0.00`) on `77q` Stage 13/16 (with `q469` as mandatory non-regression gate) before any paid M1 check on `24q` dev.
4. **Stage 18D — `V1` (Comparative/Argmax & Stacked-Bar `A1-E0` Prompt + Layer 2 Self-Absence Gate)**: Local GPU verification on `q410, q264, q511, q504, q576, q515` before a tiny Gate 2 check.
5. **Stage 18E (Optional / Strictly Gated) — `S1` & `N1`**: Only attempt minimal, isolated checks after `D1 + R2 + R1 + V1` are verified; **abort immediately** if Gate 1's citation-recall or NA-abstention regressions recur.
6. **Final Holdout Policy**: Because only **`41`** IDs remain under Stage 17's exposure definition (**`15`** under the strictest all-time zero-touch audit), **do NOT spend the remaining unexposed holdout on incremental ablations** — reserve it exclusively for one final pre-submission confirmation after Stage 18 changes are frozen.
