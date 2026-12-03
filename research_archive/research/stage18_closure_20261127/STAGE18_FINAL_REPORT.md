# Stage 18 — Consolidated Closure Report

**Closure Status:** **CLOSED** (`2026-11-27`, Stage 19 NOT started, canonical `configs/inference/candidate.json` untouched, `configs/inference/semantic_candidate.json` unpromoted, all 15 strict zero-touch validation IDs uninspected and frozen).

- **Frozen Canonical Baseline & Fallback (`A`):** Native Stage 17 Baseline (`F1` depth=96/cutoff=16 + Packer V2 + Safe Dense Dedup + Vector Ties + A1-E0 + M1) + approved **Stage 18A `D1` deterministic serializer** + read-only **Stage 18A `LineageRecorder`**.
- **Primary Development Challenger (`B5`):** `Native A + T1_depth192 + R1-C C2 PUE/WUE + WP3 Protected Post-Packer-V2 Expansion` (4 KB separate cap) — achieved the highest fresh matched official score (`0.7992` vs `A`'s `0.7839`), higher Citation Precision (`0.635` vs `0.572`), Recall (`0.806` vs `0.681`), and F1 (`0.6722` vs `0.5972`), identical Answer Accuracy (`10/12`), and `2` paired wins with `0` losses (`q516=1.0`, `q469=1.0`). Citation-only gains are valid competition-score improvements; however, `n=12` is too small to establish generalization, so a matched 60q exposed Gate 3 evaluation manifest (`STAGE18_60Q_A_VS_B5_EVAL_MANIFEST.json`) is prepared (NOT dispatched).
- **Deprioritized:** `B4` (`0W/1L/11T` vs `A`). **Permanently Rejected:** Pre-Packer `R1-B` sentence stitching (`B2`, Stage 18F `B`).

---

## 1. Implemented Interventions & Actual Runtime Integration Status

| Intervention | Implementation Location | Actual Runtime Integration Status |
|---|---|---|
| **D1 — Deterministic Numeric Serializer** | `repro/stage15/stage15_runner.py::normalize_numeric_answer_value` | **INTEGRATED** in `parse_native_answer(deterministic_v2=True)` (used by `submit_pipeline.py`). |
| **Stage 18A Evidence Lineage Recorder** | `repro/stage18a/lineage.py::LineageRecorder` | **INTEGRATED** as read-only observer in `repro/stage17/submit_pipeline.py` (persists `lineage` key in checkpoints; zero context mutation). |
| **R2 — Planner Controls (`P0`, `P1`, `P2`)** | `repro/stage18b/planner_controls.py` | **INTEGRATED (Opt-in)** in `submit_pipeline.py` (`--planner-config`, `--planner-reasoning`, `--planner-max-tokens`); default remains `P0`; non-`P0` caches isolated by `planner_config_sha256`. |
| **ECLL M1/M2 (Demand Manifest & Evidence Ledger)** | `repro/stage18b/demand_manifest.py`, `evidence_ledger.py` | **SHADOW / STANDALONE ONLY** (not in production hot path; zero filtering or abstention). |
| **R1 — `T1_depth192`, `R1-B` Stitching, `R1-C` C2 PUE/WUE** | `repro/stage18c/retrieval_controls.py`, `sentence_stitching.py`, `c2_unit_recovery.py` | **OPT-IN HARNESS ONLY** (`repro/stage18f/run_stage18f2_screening.py`); canonical Stage 13/16/17 retrieval and `stage10a_evidence_recovery.py` untouched. |
| **WP3 — Protected Post-Packer-V2 Expansion (`B5`)** | `repro/stage18f/protected_expansion.py` | **OPT-IN RESERVE CHALLENGER** (post-Packer-V2, separate 4 KB cap, canonical Packer V2 untouched). |
| **R1-A (`T3`/`T3b` Kind Floors) & ECLL M3 Bundles** | `repro/stage18c/retrieval_controls.py`, `evidence_bundles.py` | **SHADOW ONLY / NOT INTEGRATED** (Packer V2 remains active). |
| **ECLL M4/M5 (Answer Certificate, Decimal Executor, Claim Citations)** | `repro/stage18d/answer_certificate.py`, `numerical_executor.py`, `citation_mapping.py` | **OBSERVATIONAL / STANDALONE ONLY** (zero abstention gates; Answer Contract V2 disabled). |
| **V1-Layer2 (`shows X, not Y` Self-Absence Gate) & `A1_E0_PROMPT_V1`** | `repro/stage18d/visual_v1.py` | **OPT-IN MODULE ONLY** (canonical `rafr_adapter.py` and `A1_E0_PROMPT.txt` untouched). |

---

## 2. Summary of Offline & Live Experimental Results

| Stage | Experiment | Scope / Cohort | Key Measured Result |
|---|---|---|---|
| **18A** | D1 Serializer + Lineage | 293 historical M1 records + 36 unit tests + dry-run `q171`/`q515` | `q171` (`100000`) & `q515` (`(15,14.6)`) fixed (`val_ok: False->True`); **0 regressions** across 293 records; `input_sha256` unchanged. |
| **18B** | R2 Controls + ECLL M1/M2 Shadow | 60 Gate 3 receipts + 92 focused unit tests + 6 ECLL cases | Audited `39` success / `14` 256-tok / `7` sub-256 unresolved; 92/92 tests pass; `request_sha256` identical to 18A. |
| **18B.1** | **Live Planner Pilot (`P1` vs `P2`)** | 10 exposed Gate 3 Qs × 2 configs (**20 live planner calls**, `$0.000484`) | Both `P1` & `P2`: `10/10` valid JSON/schema, `0` fallbacks, `0` reasoning tokens, max `43` completion tokens. Restored `q451, q149, q156, q515`; exposed direct-answer leakage on `q138` (both) & `q057` (`P1`) and `q009` single-query collapse. |
| **18C** | 77q Offline Retrieval & Bundle Gate | 77q (61 Stage 13 + 16 Native20c; 49q/55 groups) + `q469` guard | `L1` pure BM25L failed `q469`; `T1_depth192` + `R1-B` passed 77q Packer V2 (`docRec 0.9651->0.9884`, `grpRec 34/49->36/49`, `q469=PASS`); `T2_cutoff24/32` bloated distractors (`+14.6/+30.2`); `T3`/`T3b` displaced `q469` (`#1->#24`); shadow bundles failed `q469` (`1/2`). |
| **18D** | ECLL M4/M5 + Visual V1 | 17 Gate 3 audited cases + cached A1-E0 receipts + 79 unit tests | `14/14` non-NA passed deterministic citation integrity; `3/3` NA clean; `V1-Layer2` rejected `q515` revenue chart (`p3.1`) with `0` regressions; `V1-Prompt` GPU re-extraction blocked (`qwen_v6_weights` absent). |
| **18E** | S1 Probe + N1 `q052` Audit | `q029, q252, q086, q150` (S1); `q052` + Gate 3 (N1) | **S1 = HOLD** (`q150` false-rejection risk, bogus `'Using'` on `q029`, `numeric=False` on `q252`); **N1 = HOLD** (1dp rounding causes 4 Gate 3 regressions incl. `q183` gold=`2.907` on same `luccioni2024` figure). |
| **18F** | **Live Matched 24q M1 Screening** | 24 exposed Gate 1 Qs (`A` cached 24/24 vs **24 fresh `B` calls**, `$0.033109`) | `A+D1`: **`0.7565`** (`18/24` Acc, `0.7806` CitF1); `B` (`T1+pre-Packer R1-B+R1-C`): `0.7225` (`-0.0340`, `3W/2L/19T`, `q516` regressed `1.00->0.05` `64->is_blank`); `C` = `0.7225` (observational). |
| **18F.1** | `q516` Isolation + WP3 `B5` | 24q × 7 configs (`A, B1, B2, B3, B4, B, B5`) + 77q `B5` gate | Isolated `q516` eviction 100% to pre-Packer `R1-B` (`B2`: `63` spans evicted, `c2: 4->2`, `q516_64%=False`). `B5` preserved `100%` of `B4` IDs, restored `q516_64%=True`, passed 77q gate (`docRec=0.9767`, `grpRec=36/49`, `q469=PASS`). |
| **18F.2** | **Live Matched 12q M1 Screening** | 12 exposed Qs × `{fresh A, B4, B5}` (**31 fresh calls**, all on `Wafer`, `$0.032775`) | `H`: `0.7881`; Fresh `A`: `0.7839` (`10/12` Acc, `0.5972` CitF1, `2/12` FalseAbs); `B4`: `0.7811` (`0W/1L/11T` vs A); **`B5`: `0.7992`** (`10/12` Acc, **`0.6722` CitF1**, `1/12` FalseAbs, `2W/0L/10T` vs A, `3W/0L/9T` vs B4, `q516=1.0`, `q469=1.0`). |

---

## 3. Verified Failure Mechanisms
- **`q171` & `q515` (Serialization):** `Score.py::both_numeric` rejects commas (`100,000`) and `parse_listish` requires parentheses for lists (`15,14.6` -> `(15,14.6)`). Fixed by D1.
- **`q516` (Stage 18F Regression):** Pre-Packer `R1-B` stitching inflated 3 stubs past Packer V2's `trivial_boilerplate_stub` filter (`11->8`), evicting `greenserv2026:sec7:p8` (slot #14) and breaking C2's visible-page trigger for `greenserv2026:pdf8:box15` (`64%`). Fixed by WP3 post-Packer `B5` (`q516=1.0` live).
- **`q220` (`B4` vs `B5` C2 Span):** `B5` expanded `li2025b:sec3:p3:s77` (`[s76, s77, s78]`), preserving full entity/metric/scope/qualifiers on page 3 so C2 skipped `li2025b:pdf3:box10` as redundant.
- **`q469` (Short-Node Displacement):** `T3b` promoted 2 table nodes into slots 15–16 of Q2, displacing `wattgpu2026:sec1:p1:s22` from rank 16 in Q2 and dropping its cross-query RRF rank `#1 -> #24`.
- **`q451` vs `q138`/`q057` (Planner):** `P1` restored `q451` (`tokenpowerbench2025:s4` `None -> #5`), but question-embedded answer instructions hijacked non-reasoning `P1` into direct-answer leakage (`q138`: `["electricity generation"]`, causing `li2025b` `#1/#5 -> None`).
- **`q052` (Precision):** `luccioni2024:sec6:p7` contains both `2.9` (prose) and `2.907` (Table 2); `q183` requires `2.907`, preventing zero-regression rounding.
- **`D_P` Packed vs Packer V2 Selected Discrepancy:** Extra packed nodes (`q171` 3 vs 1; `q029` 26 vs 16) are Stage 8D authenticated boundary-box/table completion spans appended after Packer V2.

---

## 4. Component Disposition Summary

- **RETAINED (Primary Candidate `KEEP_NATIVE_A`):** Native Stage 17 Baseline (`F1` + Packer V2 + Safe Dense Dedup + Vector Ties + A1-E0 + M1), Stage 18A **D1 Serializer**, read-only **Stage 18A `LineageRecorder`**, switchable **observational ECLL diagnostics (M1/M2/M4/M5)**.
- **RETAINED (Independent Reserve Challenger):** **`B5`** (`T1_depth192 + R1-C + WP3 Protected Post-Packer-V2 Expansion`, 4 KB cap) — promising citation improvements (`+0.0750` CitF1 vs A, `+0.0889` vs B4, `0` losses, `q516=1.0`, `q469=1.0`), inconclusive generalization on `n=12` diagnostic cohort (no answer-accuracy gain; `Fresh A vs Hist H` also varied `2W/2L` on overlapping questions).
- **REJECTED (Permanent):** Pre-Packer `R1-B` sentence stitching (`B2`, Stage 18F `B`); raw RRF cutoff expansion (`T2_cutoff24`, `T2_cutoff32`); combined `T4_combined_kind24`.
- **HOLD:** `B4` standalone (`0W/1L/11T` vs A); `P1` live planner (needs direct-answer prompt guard); `V1-Layer2` (opt-in only until downstream M1 eval); `T3`/`T3b` kind floors & ECLL Module 3 bundles (`q469` displacement/failure); `S1` operand verification (`q150` risk); `N1` rounding (`q183` regression).
- **BLOCKED:** `V1-Prompt` local GPU re-extraction (`qwen_v6_weights` and `vlm_python` absent on host; no paid vision calls authorized).

---

## 5. Remaining Unresolved Answer Failures & D1 Generalization Limitations
- **Unresolved Gate 3 answer failures:** `q009` (deep lexical/dense rank gap, BM25L #58/#100), `q176` (`ebert2024:sec6:p6:s245` not retrieved into candidate pool), `q189` (`patterson2021:sec4:p10:s91` not selected; `is_blank` across all arms), `q221` (`gao2025:sec21:p44:s275` at RRF #20 without kind floor), `q410` (stacked-bar argmax visual perception; `V1-Prompt` blocked), `q451` (planner-dependent; `P1` held pending prompt guard), `q156` (retrieval/planner), `q029` / `q252` (operand/scope binding; S1 held), `q052` (precision convention; N1 held).
- **D1 generalization limitations:** `normalize_numeric_answer_value` uses strict value-shape rules only (no question wording, no gold labels). Thousands-grouped scalars whose post-comma groups all start with `[1-9]` (e.g., `15,100`, `1,234`, `12,345,678`) and 2-token decimal-comma pairs (`14,6`) are genuinely ambiguous without external answer-type metadata and are preserved verbatim.

---

## 6. Cumulative Stage 18 API Expenditure & Reproducibility

| Sub-Stage | Ledger | Authorized Cap | Completed Requests | Confirmed Spend (USD) | Outstanding Reservations |
|---|---|---:|---:|---:|---:|
| **18B.1** (Planner Pilot) | `stage18b1_20261127/STAGE18B1_BUDGET_LEDGER.json` | `$0.011` | `20` | `$0.000483587` | `$0.000000` |
| **18F** (24q Screening) | `stage18f_20261127/STAGE18F_BUDGET_LEDGER.json` | `$0.080` | `24` | `$0.033109120` | `$0.000000` |
| **18F.2** (12q Screening) | `stage18f2_20261127/STAGE18F2_BUDGET_LEDGER.json` | `$0.080` | `31` | `$0.032775360` | `$0.000000` |
| **Cumulative Stage 18** | All 3 ledgers verified | `$0.171` | **`75`** | **`$0.066368067`** | **`$0.000000`** |

- **Source snapshot:** Complete copy of all Stage 18 source and test files saved in `outputs/research/stage18_closure_20261127/source_snapshot/` and hashed in `STAGE18_CLOSURE_MANIFEST.json`.
- **Untouched frozen artifacts:** `configs/inference/candidate.json` (`2b3271a5...1724`), `configs/inference/semantic_candidate.json` (`7b13d2e2...7866`), `Score.py` (`73f3099a...5c4`), pre-existing tracked modifications (`repro/stage8f/native_ab_runner.py`, `tests/test_native20_run.py`), and all **15 strict zero-touch validation IDs** (`STAGE18F_FINAL_VALIDATION_MANIFEST.json`).
