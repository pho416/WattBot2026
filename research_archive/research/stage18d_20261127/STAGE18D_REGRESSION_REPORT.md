# Stage 18D — Regression & Independently Gated Workstream Report

## Workstream A — Answer Certificate, Numerical Execution & Claim-Level Citations
- **Result:** **PASS** (100% offline, `$0.00` API spend).
- **Tests:** **79 passed, 0 failed** across `test_stage18d_certificate_visual.py`, `test_stage18c_retrieval_bundles.py`, `test_stage18b_planner_ecll.py`, and `test_stage18a_serializer_lineage.py`.
- **Non-regression:** Zero native answers mutated, zero new abstention gates introduced, Answer Contract V2 remains disabled, `q171`/`q515` serialization controls pass, `q052` precision preserved without arithmetic hacking.

## Workstream B — V1 Visual Evidence Improvements (Independently Gated)
- **Architecture preserved:** RAFR-v1 + Qwen3-VL-Reranker-2B + A1-E0 + `vl_min_prob=0.0` (no GAVE V6 replacement).
- **V1-Layer2 (`shows X, not Y` self-absence check — OFFLINE VERIFIED):**
  - Replayed against all cached Gate 3 A1-E0 receipts (`STAGE18D_VISUAL_ABLATION.csv`).
  - **`q515` (`wpf2026`, `Raster Figure p3.1`):** flipped `baseline_layer2_admitted=True -> v1_layer2_admitted=False` (`demonstrably_absent`: matched `"shows inflation-adjusted utility revenue from electricity sales, not electricity demand in GW"`).
  - **Missing/uncertain OCR guard:** verified via unit test that empty/blurry OCR is classified `uncertain_or_missed_extraction` and NEVER treated as proof of visual absence.
  - **Zero regressions** on all other cached Gate 3 figures (`q410` preserved).
- **V1-Prompt (`A1_E0_PROMPT_V1`: comparative/argmax + stacked-bar — IMPLEMENTATION READY, LOCAL GPU BLOCKED):**
  - `A1_E0_PROMPT_V1` is implemented and independently switchable in `repro/stage18d/visual_v1.py`.
  - **Honest environment block:** `nvidia-smi` returned `Unable to determine the device handle for GPU0000:1D:00.0: Unknown Error`, so fresh local GPU re-extraction on the 6-question diagnostic cohort (`q410, q264, q511, q504, q576, q515`) and Gate 2 8-question guard (`q511, q504, q576, q001, q003, q007, q014, q021`) could **not** be executed in this session. Recorded transparently as `BLOCKED_GPU_DRIVER_UNAVAILABLE` in `STAGE18D_VISUAL_ABLATION.csv` (zero fabricated GPU results, zero paid vision calls).
