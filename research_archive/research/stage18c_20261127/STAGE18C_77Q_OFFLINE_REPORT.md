# Stage 18C — 77-Question Offline Non-Regression Gate Report

Evaluated offline (`$0.00` API spend, read-only FTS5 index) over the frozen **77-question Stage 13/16 cohort** (`61` Stage 13 + `16` Native20c; `49` with manual `answer_node_groups`; `q469` mandatory hard control). Full table in `STAGE18C_RETRIEVAL_ABLATION.csv`.

## 1. Independent & Combined Ablation Results (77q)

| Treatment | Depth / Cutoff / Kind-Aware | 77q Gold Doc Recall | 49q Gold Group Recall (`full/49`) | Mean Cands | Off-Gold Cands (`Δ vs B0`) | Mean Churn vs B0 | Mean Sentences / Tables | `q469` Gate | Gate Verdict |
|---|---|---:|---|---:|---|---:|---|---|---|
| `B0_baseline_F1` | 96 / 16 / No | `0.9884` | `0.8364` (`40/49`) | `38.43` | `25.04` (`0.00`) | `0.0000` | `30.95 / 2.08` | **PASS** (`#1/#5`) | Baseline |
| `L1_pure_bm25l_ctrl` | 96 / 16 / No (BM25L) | `0.9884` | `0.8727` (`42/49`) | `36.66` | `24.18` (`-0.86`) | `0.73` | `18.06 / 4.88` | **FAIL** | Control verifies guard |
| **`T1_depth192`** | **192 / 16 / No** | **`1.0000`** | `0.8364` (`40/49`) | **`38.22`** | **`24.78` (`-0.26`)** | low | `31.40 / 2.03` | **PASS** (`#1/#5`) | **PASS (cleanest)** |
| `T2_cutoff24` | 96 / 24 / No | `1.0000` | `0.8364` (`40/49`) | `57.21` | `39.61` (`+14.57`) | med | `45.16 / 3.27` | PASS (`#1/#5`) | REJECT (distractor bloat) |
| `T2_cutoff32` | 96 / 32 / No | `1.0000` | `0.8364` (`40/49`) | `76.45` | `55.26` (`+30.22`) | high | `59.47 / 4.60` | PASS (`#1/#6`) | REJECT (severe bloat) |
| `T3_kind_aware_16` | 96 / 16 / Wide floors | `0.9651` | `0.8545` (`41/49`) | `37.31` | `24.66` (`-0.38`) | med | `23.03 / 4.91` | WARN (`#24`) | HOLD (docRec -0.023, q469 disp) |
| `T3b_kind_guard_tbl2` | 96 / 16 / 2-slot table | `0.9767` | `0.8545` (`41/49`) | `38.34` | `25.22` (`+0.18`) | low | `28.32 / 5.05` | WARN (`#24`) | HOLD (q221 #4, but q469 disp) |
| `T4_combined_kind24` | 96 / 24 / Wide floors | `0.9884` | `0.8545` (`41/49`) | `55.19` | `38.55` (`+13.51`) | high | `34.21 / 7.08` | WARN (`#25`) | REJECT (bloat + q469 disp) |
| `T4b_depth192_tbl2` | 192 / 16 / 2-slot table | `0.9767` | `0.8364` (`40/49`) | `38.13` | `25.12` (`+0.08`) | low | `28.70 / 5.05` | WARN (`#39`) | HOLD (q469 disp) |

## 2. Focused Unit Tests
- `tests/test_stage18c_retrieval_bundles.py` + `tests/test_stage18b_planner_ecll.py` + `tests/test_stage18a_serializer_lineage.py`: **74 passed, 0 failed** (`0.98s`).

## 3. Native Screening Recommendation
- **Passing offline-verified interventions:** `T1_depth192` (`docRec=1.0000`, `-0.26` off-gold, `0` `q469` rank displacement), `R1-B` same-paragraph stitching (`q176`/`q189` verified, `+261 B` mean), and `R1-C` C2 PUE/WUE unit recovery (3/3 negative controls clean).
- **Held in shadow/opt-in:** `T3`/`T3b` node-kind-aware admission (recovers `q221` to `#2/#4` but displaces `q469` `#1 -> #24`), and ECLL Module 3 shadow bundle selector (beats Packer V2 on 49q recall/bytes/off-gold but fails `q469` without per-sub-query rank protection).
- A bounded 24-question native screening manifest (`STAGE18C_NATIVE_SCREENING_MANIFEST.json`, **NOT dispatched**) is prepared for the offline-passing package (`T1_depth192` + `R1-B` + `R1-C`) with estimated cost `~$0.025` (or `$0.00` against cached M1 for `B0` baseline), with a **recommendation to HOLD paid screening until Stage 18D/18F** so retrieval, Answer Certificate, and visual workstreams can be screened in one matched experiment.
