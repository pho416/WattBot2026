# Stage 18E — Workstream Go / No-Go Decision Matrix

| Workstream | Decision | Summary Justification |
|---|---|---|
| **S1 — Operand Verification Probe** (`q029, q252, q086, q150`) | **HOLD** | `operand_verification.requirements()` mis-parsed 3/4 targets (`'Using'` on `q029`, `numeric=False` on `q252`, missed `GPT-4o` on `q150`) and risks falsely rejecting `q150`'s correct `[304,360]` answer. |
| **N1 — Numerical Provenance** (`q052`) | **HOLD** | Both `2.9` (prose) and `2.907` (Table 2) exist verbatim in `luccioni2024:sec6:p7`; rounding to 1dp causes 4 Gate 3 regressions including `q183` (gold=`2.907` on the exact same figure). |
| **V1-Prompt** (`A1_E0_PROMPT_V1` local GPU re-extraction) | **HOLD** | GPUs 1 & 2 are healthy (`11,005 MiB` free each), but `qwen_v6_weights` and `vlm_python` are absent on this host (`check_live_visual_assets()['all_live_v6_ready'] == False`). No paid vision calls authorized. |
| **V1-Layer2** (`shows X, not Y` self-absence gate) | **GO (Opt-in)** | Offline-verified on cached Gate 3 A1-E0 receipts: rejects `q515` false-admission revenue chart (`Raster Figure p3.1`), 0 regressions, uncertain OCR never treated as visual absence. |
| **D1 (Stage 18A Serializer)** | **GO** | Fixes `q171` & `q515`, 0 regressions across 293 historical M1 records & 36 unit tests. |
| **R1 (`T1_depth192` + `R1-B` + `R1-C`)** | **GO (Challenger for 18F)** | Passes 77q Packer V2 gate (`docRec 0.9651 -> 0.9884`, `grpRec 0.7091 -> 0.7455`, `34/49 -> 36/49`, `q469=PASS`, `offGold -0.07`). |
| **R1-A (`T3`/`T3b`) & ECLL Module 3 Bundles** | **HOLD (Shadow Only)** | Keep canonical Packer V2 active; both displaced/regressed `q469`. |
| **ECLL Modules 1, 2, 4, 5** | **GO (Observational)** | Zero abstention gates, zero answer mutation, full lineage + deterministic citation integrity. |

## Stage 18F Matched Evaluation Manifest Prepared (NOT Dispatched)
`STAGE18F_MATCHED_EVAL_MANIFEST.json` defines Treatments **A** (Native Stage 17 Baseline), **B** (Baseline + Evidence Contract: `T1_depth192 + R1-B + R1-C` + shadow ECLL), and **C** (B + Observational Answer Certificate + Stage 18A Serializer + V1-Layer2) under strictly matched controls on the exposed development cohort, with the **15 strict zero-touch validation IDs completely uninspected and protected**.
