# Offline Gates Report — `R v2` (Table-Header + Native Child Descent) and `S` vs Frozen `PRV`

**Date (UTC):** 2026-11-27  
**Status:** `PREPARED_OFFLINE_STOPPED_AT_BUDGET_GATE` (`$0.00` paid API calls, zero zero-touch exposure, no Stage 19)  
**Comparator Backbone:** Frozen provisional `PRV` (`0.8776` on 60q Gate 3; primary comparator `B5+RAFR = 0.8319`; immutable fallback `A+RAFR = 0.8208`; `q004` `-0.75` official regression unwaived)

---

## 1. Implementation Summary (Zero Duplication, Opt-In Flags Only)

Frozen `PRV` defaults remain **strictly unchanged** (`enable_table_header_v2=False`, `enable_child_descent_v2=False`).

1. **`R_v2_tbl` (`enable_table_header_v2=True`)** in [selective_recovery.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/selective_recovery.py):
   - Expands bounded `T_table_header` visible-document scan from `vis_docs[:10]` to `vis_docs[:25]` (retaining bounded search).
   - Adds a `+4.5` table-header bonus strictly to node-initial `Table N` caption/header blocks (`^\s*table\s+\d+\b`) containing a decimal value (`\d+\.\d+`) and the question's unit or `"average"`, preventing long prose paragraphs (e.g., `iea2025:sec240:p357`) from crowding out actual tables (`patterson2021:sec3:p8`) within the `4,500`-byte recovery budget.
2. **`R_v2_chd` (`enable_child_descent_v2=True`)** in [selective_recovery.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/selective_recovery.py):
   - When `T_off_passage_section` encounters an oversized parent paragraph (`> 2,600` chars) that passes the same 60% salience gate (`>= max(4, int(len(split_terms) * 0.60))`), it descends into its native KohakuRAG child sentence nodes (`{para_id}:s%` in `authenticated_kohaku_nodes_fts5.sqlite`) and expands the winning sentence (`>= max(3, int(len(split_terms) * 0.45))`) via the existing [stitch_same_paragraph_neighbors](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18c/sentence_stitching.py) helper (zero duplicate hierarchy or sentence-recovery code).
   - Enforces trigger priority (`T_table_header` / `T_second_doc` before `T_off_passage_section` / `T_off_passage_child_descent`) so child descent never crowds out cross-document or table-header recoveries (verified on `q221`).
3. **`S` (`reorder_no_duplication`)** in [evidence_prioritization.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/evidence_prioritization.py):
   - Fixed `_BLOCK_RE` from `(?=\n\n\[ref_id=|\Z)` to `(?=\n+\[ref_id=|\Z)` so native single-newline `[ref_id=...]` blocks parse cleanly with 100% block preservation and zero duplication.

**Unit Tests:** `19 passed` across [test_prv_unified.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/tests/test_prv_unified.py), [test_post_oracle_components.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/tests/test_post_oracle_components.py), and [test_stage17_unified.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/tests/test_stage17_unified.py).

---

## 2. Independent Offline Gate Results

### Gate 1 — 60q Gate 3 Evidence Propagation vs Frozen `PRV`

| Arm | Changed vs `PRV` | Orig. Preserved | 60q Gold Doc Recall | Newly Recovered | Lost Req. | Max Wire Bytes | Gate Verdict |
|---|---:|---:|---:|---|---|---:|---|
| `PRV` (frozen) | 0/60 | 60/60 | `0.9611` | `[]` | `[]` | `230,390` | Baseline |
| `R_v2_tbl` | 3/60 | 60/60 | `0.9611` | **`["q189"]`** | `[]` | `230,390` | **PASS (Eligible)** |
| `R_v2_chd` | 22/60 | 60/60 | `0.9611` | **`["q176"]`** | `[]` | `230,888` | **PASS (Eligible)** |
| `R_v2` (both) | 22/60 | 60/60 | `0.9611` | **`["q176", "q189"]`** | `[]` | `230,888` | **PASS (Eligible)** |
| `S` (`reorder_no_duplication`) | 60/60 | 60/60 | `0.9611` | `[]` | `[]` | `230,596` | **FAIL -> HOLD** |

### `S` Offline Position Audit on `q029` (Why `S` Stays on `HOLD`)

| Arm | Block Count | Preserved | `3.14` (`li2025b`) Position | `1.8` Position | `0.18` (`amazon2023`) Position |
|---|---:|---|---:|---:|---:|
| `PRV` | `102` | `True` | `70.4%` | `10.6%` | `3.0%` |
| `S` (`top_k_reorder=4`) | `102` | `True` | **`74.4%` (worse)** | `18.5%` | `4.4%` |

Single-score lexical salience (`_salience_score`) ranks `amazon2023` blocks highest (`14.9`, `13.5`, `12.3`, `10.1`) because they match `"AWS"` and `"WUE"`, while `li2025b`'s `3.14 L/kWh` block ranks `18/102` (`7.5`) because it covers the U.S. electricity operand without mentioning `"AWS"`/`"WUE"`. Reordering moves `3.14` **further down** (`70.4% -> 74.4%`) while churning `60/60` requests. `S` therefore fails its offline gate and remains on **`HOLD`** (excluded from paid screening).

### Gate 2 — 77q Offline Regression Gate + Hard Guards

| Arm | 77q Gold Doc Recall | 49q Gold Group Recall | Full Groups | `q469` Guard | `q516` Hard Guard | `R` Applied |
|---|---:|---:|---:|---|---|---:|
| `PRV_baseline` | `0.9767` | `0.7455` | `36/49` | `PASS` | `PASS` | `18/77` |
| `PRV_R_v2_tbl` | `0.9767` | `0.7455` | `36/49` | `PASS` | `PASS` | `18/77` |
| `PRV_R_v2_chd` | `0.9767` | `0.7455` | `36/49` | `PASS` | `PASS` | `37/77` |
| `PRV_R_v2` | `0.9767` | `0.7455` | `36/49` | `PASS` | `PASS` | `37/77` |

---

## 3. Eligible Matched Paid Screening Manifests & Conservative Budgets

All screening manifests use fresh matched `PRV` controls alongside each treatment arm, with exact request deduplication in [MATCHED_SCREENING_MANIFEST_RV2_S.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_rv2_s_20261127/MATCHED_SCREENING_MANIFEST_RV2_S.json) and prebuilt requests in [built_rv2_s_screening_requests.jsonl.gz](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_rv2_s_20261127/built_rv2_s_screening_requests.jsonl.gz).

| Eligible Arm | Cohort (`targets` + `controls`) | Changed vs `PRV` in Cohort | Unique Fresh M1 Reqs | Est. Actual (No-Cache) | Est. Actual (Wafer Cache) | Sequential Peak (No-Cache) | Recommended Hard Cap |
|---|---|---:|---:|---:|---:|---:|---:|
| `R_v2_tbl` | `6q` (`q189` + `q008, q150, q221, q264, q410`) | 1/6 | `7` | `$0.009246` | `$0.006934` | `$0.015240` | **`$0.02`** |
| `R_v2_chd` | `6q` (`q176` + `q057, q138, q221, q293, q451`) | 2/6 | `8` | `$0.011159` | `$0.008369` | `$0.017913` | **`$0.02`** |
| `R_v2` (both) | `8q` (`q176, q189` + `q008, q150, q221, q264, q293, q410`) | 4/8 | `12` | `$0.015667` | `$0.011750` | `$0.021661` | **`$0.03`** |
| **Combined Deduplicated (All 3)** | **All 3 arms deduplicated** | — | **`15`** | **`$0.020679`** | **`$0.015509`** | **`$0.027433`** | **`$0.04`** |

---

## 4. Frozen Integrity & Artifacts

- `configs/inference/candidate.json`: `2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724` (untouched)
- `configs/inference/semantic_candidate.json`: `7b13d2e2efe46ee5705a6530a9cb908eb993f13f27c313a75113561e63a17866` (untouched)
- `Score.py`: `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4` (untouched)
- Machine-readable gate summary: [RV2_S_OFFLINE_GATES_AND_BUDGET.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_rv2_s_20261127/RV2_S_OFFLINE_GATES_AND_BUDGET.json)
- Screening manifest: [MATCHED_SCREENING_MANIFEST_RV2_S.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_rv2_s_20261127/MATCHED_SCREENING_MANIFEST_RV2_S.json)
- Gate script: [run_rv2_s_offline_gates.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/run_rv2_s_offline_gates.py)
