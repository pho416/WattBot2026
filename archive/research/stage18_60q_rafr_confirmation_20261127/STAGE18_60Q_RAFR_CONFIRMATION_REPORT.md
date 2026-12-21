# Pre-Stage 19 Matched Production Confirmation Report (`A+RAFR` vs `B5+RAFR`, 60q Gate 3)

**Date (UTC):** 2026-11-27  
**Status:** `CONFIRMED_PASSED_ALL_5_CRITERIA` (Stopped before Stage 19)  
**Spend:** `$0.027369` vs `$0.06` sequential hard cap (`28/28` completed on `Wafer`, `$0.000000` unresolved reservations)  
**Zero-touch 15 validation IDs:** Untouched (`0` inspected, `0` consumed)  
**Canonical configs modified:** None (`candidate.json`, `semantic_candidate.json`, `Score.py` unchanged)

---

## 1. VLM Environment Restoration & Cache-First Fix

- **Restored under `/tmp/wattbot-stage14.VJejE4`** (zero project-quota usage):
  - `venv-vlm`: Python 3.11, `torch==2.7.1+cu118`, `transformers==5.3.0`, `accelerate`, `qwen-vl-utils`, `safetensors`, `sentencepiece`.
  - `Qwen/Qwen3.5-9B`: exact revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` (`16/16` files) at `/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a`.
  - `Qwen/Qwen3-VL-Reranker-2B`: exact revision `4bd860ac4f15ad1897a214615cccc700f8f71818` verified on persistent storage (`wattbot_external/stage14_rafr/hf_cache/`).
- **Cache-first lookup fix (`repro/stage17/live_visual_runtime.py`):**
  - Moved `VLM_PYTHON` / `QWEN_V6_MODEL_DIR` / `VL_RERANKER_CACHE` checks **after** disk-cache lookup in both `run_live_vl_reranker` and `run_live_a1_e0_for_candidate`, while preserving 100% compatibility with frozen Stage 17 `A1-E0` receipts (`STAGE17_FROZEN_A1_E0_IMPL_SHA256 = 37e209da8677cc0249895c60123e223d0966c5990abb2322cfd99f96079cdc52`).
  - Verified `10/10` Stage 17 unit tests pass (`tests/test_stage17_unified.py`).
- **Persistent visual receipt cache & `q219` resolution:**
  - Reusable visual receipts stored on persistent storage at `outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache/` (historical Gate 3 cache untouched).
  - Resolved `q219 B5` VL-reranker cache miss live on GPU (`Qwen/Qwen3-VL-Reranker-2B`, `51.02s`, `top_before = top_after = jegham2025::p8::fig2` [`Figure 2`], `top_vl_prob = 0.397938`).
  - Post-resolution visual receipt audit: **0 `A1-E0` misses** and **0 `VL-Reranker` misses** across both `A+RAFR` and `B5+RAFR`.

---

## 2. Official 60-Question Scorecard (`Score.py` + D1)

| Treatment | Official Score | Answer Acc | Citation F1 (P / R) | False Abs | NA Acc | Mean Lat | Provider Routing |
|---|---:|---:|---:|---:|---:|---:|---|
| `H` (Hist Gate 3 `A+RAFR`, ref) | `0.8353` | `0.8333` (50/60) | `0.8178` (`0.8167` / `0.8222`) | `3/58` | `1.0000` | `3.80s` | `historical_gate3: 60` |
| `A_text` (Fresh 60q, RAFR off) | `0.8050` | `0.8000` (48/60) | `0.7883` (`0.7889` / `0.7889`) | `6/58` | `1.0000` | `3.47s` | `Wafer: 60` |
| `B5_text` (Fresh 60q, RAFR off) | `0.8161` | `0.8167` (49/60) | `0.7844` (`0.7833` / `0.7889`) | `5/58` | `1.0000` | `3.35s` | `Wafer: 60` |
| **`A+RAFR` (Fresh Production)** | **`0.8208`** | **`0.8167` (49/60)** | **`0.8050` (`0.8056` / `0.8056`)** | **`5/58`** | **`1.0000`** | **`3.41s`** | **`Wafer: 60`** |
| **`B5+RAFR` (Fresh Production)** | **`0.8319`** | **`0.8333` (50/60)** | **`0.8011` (`0.8000` / `0.8056`)** | **`4/58`** | **`1.0000`** | **`3.34s`** | **`Wafer: 60`** |

### Key Findings
- **Additive, orthogonal gains:**
  - RAFR visual enrichment contributes **`+0.0158`** identically to both `A` (`0.8050 -> 0.8208`) and `B5` (`0.8161 -> 0.8319`), driven cleanly by `q264` (`0.0500 -> 1.0000`, `Raster Figure p1.1`), with **0 RAFR regressions** on all other enriched questions.
  - `B5` retrieval contributes **`+0.0111`** identically with or without RAFR (`0.8208 -> 0.8319` with RAFR; `0.8050 -> 0.8161` text-only).
- **Paired `B5+RAFR` vs `A+RAFR`:** **2W / 1L / 57T** (`q293 +0.75` answer win; `q190 +0.0167` citation win; `q025 -0.10` citation-only loss; **0 answer regressions**, **0 severe losses**).
- **Acceptance criteria:** **5/5 PASSED** (`delta = +0.0111 >= 0.0050`, `Acc 0.8333 >= 0.8167`, `FalseAbs 4/58 <= 5/58`, `NA 1.0000` with `0/2` false answers, `2W > 1L` with `0` severe losses).

---

## 3. Budget & Reproducibility Accounting

- **This confirmation run:** `28/28` unique fresh `Wafer` M1 requests (`91/120` exact-SHA reused from completed 60q text-only run), **`$0.027369`** actual spend vs `$0.06` hard cap (`$0.000000` unresolved reservations, `$0.032631` remaining cap).
- **Cumulative Stage 18 + Pre-Stage 19 spend:** **`$0.199595`** (`217` completed requests, `$0.000000` outstanding reservations).
- **Artifacts:**
  - [`STAGE18_60Q_RAFR_OFFICIAL_SCORECARD.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_OFFICIAL_SCORECARD.csv)
  - [`STAGE18_60Q_RAFR_PAIRED_MATRIX.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_PAIRED_MATRIX.csv)
  - [`STAGE18_60Q_RAFR_BUDGET_AND_GATE.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_BUDGET_AND_GATE.json)
  - [`STAGE18_60Q_RAFR_BUDGET_LEDGER.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_BUDGET_LEDGER.json)
  - [`STAGE18_60Q_RAFR_RESPONSES.jsonl`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_60q_rafr_confirmation_20261127/STAGE18_60Q_RAFR_RESPONSES.jsonl)
  - [`STAGE18_RAFR_RECONCILIATION_MANIFEST.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_RAFR_RECONCILIATION_MANIFEST.json)
