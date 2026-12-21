# `B5+RAFR` Runtime Restoration & Preflight Report (WP1)

**Date (UTC):** 2026-11-27  
**Status:** `LIVE_RUNTIME_READY` (verified via idempotent restore + preflight)

## 1. Storage-Quota-Safe Architecture
- **Ephemeral `/tmp` runtime (`/tmp/wattbot-stage14.VJejE4`, 0 bytes on project quota; 107 GB free on `/tmp`):**
  - `venv-vlm`: Python 3.11, `torch==2.7.1+cu118`, `transformers==5.3.0`, `accelerate==1.16.0`, `qwen-vl-utils==0.0.14`, `safetensors==0.8.0`, `sentencepiece==0.2.3`.
  - `models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a`: `Qwen/Qwen3.5-9B` exact frozen revision (`4` safetensor shards, `16/16` files).
  - Temporary `pip-cache` and `hf-cache` directories are cleaned immediately after installation.
- **Persistent project storage (small reusable artifacts only):**
  - `outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache/`: `30` `A1-E0` visual receipts + `21` `Qwen3-VL-Reranker-2B` receipts (including `q219 B5`).
  - `wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/4bd860ac4f15ad1897a214615cccc700f8f71818`: frozen `Qwen3-VL-Reranker-2B` weights.

## 2. Idempotent Restoration & Preflight Scripts
- **Restoration script:** [`repro/stage18f/restore_vlm_runtime.sh`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18f/restore_vlm_runtime.sh)
  - Verifies exact `torch==2.7.1+cu118` and `transformers==5.3.0` before reinstalling; verifies `Qwen/Qwen3.5-9B` revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` shards before downloading; executes `preflight_b5_rafr.py` automatically at exit.
- **Preflight verifier:** [`repro/stage18f/preflight_b5_rafr.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18f/preflight_b5_rafr.py)
  - Exits non-zero (`exit 2`) if any `/tmp` VLM asset, CUDA GPU, model revision, or persistent visual receipt cache is missing — preventing silent visual degradation.

## 3. Verified Behavior Checks
| Check | Result | Evidence |
|---|---|---|
| Idempotent re-run of `restore_vlm_runtime.sh` | **PASS** | Skipped redundant venv/weight downloads, exited `0` |
| Live CUDA & exact package versions | **PASS** | `torch==2.7.1+cu118`, `transformers==5.3.0`, `cuda=true`, `gpu_count=8` |
| Cache-first lookup precedence | **PASS** | `run_live_vl_reranker` & `run_live_a1_e0_for_candidate` check disk cache before live VLM paths (`10/10` `test_stage17_unified.py` pass); 100% compatible with frozen Stage 17 receipts (`STAGE17_FROZEN_A1_E0_IMPL_SHA256`) |
| Cache-miss fail-closed diagnostic | **PASS** | Missing live assets on cache miss return explicit `executed: false` + `reason` (`missing_vlm_assets` / `vl_reranker_assets_missing`) |
| Live GPU VL-reranker execution (`q219 B5`) | **PASS** | `Qwen/Qwen3-VL-Reranker-2B` scored 5 candidates (`51.02s`), confirmed `jegham2025::p8::fig2` (`vl_prob=0.397938`), persisted to cache |
