# Pre-Stage 19 Offline RAFR Configuration Reconciliation (`A+RAFR` vs `B5+RAFR`, 60q Gate 3)

**Date (UTC):** 2026-11-27  
**Status:** `PREPARED_OFFLINE_NOT_DISPATCHED`  
**Paid API calls spent:** `$0.000000` (0 requests)  
**Zero-touch 15 validation IDs:** Untouched (`0` inspected, `0` consumed)  
**Canonical configs modified:** None (`candidate.json`, `semantic_candidate.json`, `Score.py` unchanged)

---

## 1. Executive Summary

We reconciled the RAFR configuration mismatch between the completed 60-question text-only `A` vs `B5` evaluation (`enable_rafr_visual=False`) and historical Gate 3 (`RAFR-v1 + Qwen3-VL-Reranker-2B [vl_min_prob=0.0] + A1-E0` enabled).

1. **Exact Production Fidelity (`A+RAFR`):** Across all 60 exposed Gate 3 questions, production `A+RAFR` reproduces historical Gate 3's exact `final_request_sha256` on **60/60** questions (**23/23** triggered questions verified via exact disk-cache replay; **37/60** guaranteed byte-identical nonvisual fallback).
2. **Exact Changed Requests (`A+RAFR` & `B5+RAFR` vs Completed 60q Text-Only Run):**
   - **91 / 120** `(question_id, arm)` evaluations are **exact `final_request_sha256` byte-identical** to the completed 60q text-only run and are **reusable at `$0.00`** (`45/60` of `A+RAFR`, `46/60` of `B5+RAFR`).
   - **29 / 120** `(question_id, arm)` evaluations change due to RAFR visual enrichment: **15** for `A+RAFR` and **14** for `B5+RAFR`.
   - Because **`q474`** produces an identical `final_request_sha256` in both `A+RAFR` and `B5+RAFR`, only **28 unique fresh M1 requests** are required for a matched production `A+RAFR` vs `B5+RAFR` validation on the 60q cohort.
3. **Visual Receipt Compatibility (`v6_live_cache`):**
   - **`A1-E0` perception receipts:** **0 cache misses** for `A+RAFR` (`0/23`), **0 cache misses** for `B5+RAFR` (`0/22`). Every figure evaluated by `B5+RAFR` matches an existing Gate 3 `A1-E0` receipt cleanly.
   - **`Qwen3-VL-Reranker-2B` cache:** **0 cache misses** for `A+RAFR`; **1 cache miss** for `B5+RAFR` on **`q219`** (because `B5`'s improved retrieval replaced `caravaca2025::p12::fig14` and already ranked `jegham2025::p8::fig2` [`Figure 2`] at #1 pre-rerank, changing the candidate tuple). Even on offline cache-miss fallback, `q219 B5` selected the same `Figure 2` and hit the `A1-E0` cache.
4. **Critical Host Environment Finding (Operational Blocker for Stage 19):**
   - `repro/stage17/live_visual_runtime.py` checks `VLM_PYTHON` (`/tmp/wattbot-stage14.VJejE4/venv-vlm/bin/python`) and `QWEN_V6_MODEL_DIR` (`/tmp/wattbot-stage14.VJejE4/models/R1/c202236235762e1c871ad0ccb60c8ee5ba337b9a`) **before** checking the disk cache (`v6_live_cache/vl_reranker/` and `v6_live_cache/a1_e0_receipts/`).
   - Because `/tmp/wattbot-stage14.VJejE4` is currently absent on this host (`VL_RERANKER_CACHE` under `wattbot_external` IS present), running `submit_pipeline.py --rafr-visual --vl-reranker` unmodified on this host would silently fall back to `status=fallback` on all 23/23 triggered questions — even when cached receipts exist.
   - **Required before Stage 19 (unseen zero-touch / test figures):** Restore `/tmp/wattbot-stage14.VJejE4` (`venv-vlm` + `Qwen3.5-9B` weights) on persistent storage and update `live_visual_runtime.py` so disk-cache hits are checked before requiring live VLM binaries.
5. **Minimal Additional M1 Validation Budget (28 unique requests, sequential dispatch):**
   - **Estimated actual spend (no prefix cache):** **`$0.038341`**
   - **Estimated actual spend (with Wafer prefix cache):** **`$0.028756`**
   - **Sequential peak committed estimate:** **`$0.045473`**
   - **Sum of simultaneous 8,192-token worst-case reservations:** **`$0.160237`**
   - **Recommended sequential hard cap:** **`$0.06`**

---

## 2. Production Configurations Prepared (Frozen, Non-Canonical)

Both production configurations are frozen in this directory without modifying `configs/inference/candidate.json` or `configs/inference/semantic_candidate.json`:

- **Production Baseline (`A+RAFR`):** [`STAGE18_PROD_A_CONFIG.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_PROD_A_CONFIG.json)
  - `fusion_list_depth=96`, canonical Packer V2 (`20 KB / 16 spans`), baseline `UNIT_RE`, `use_dense_dedup=True`, `use_vector_ties=True`, `deterministic_v2=True` (+ Stage 18A D1), `enable_rafr_visual=True`, `enable_live_v6=True`, `visual_perception="a1_e0"`, `enable_vl_reranker=True`, `vl_min_prob=0.0`, `enable_contract_v2=False`.
- **Production Development Winner (`B5+RAFR`):** [`STAGE18_PROD_B5_CONFIG.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_PROD_B5_CONFIG.json)
  - Identical production visual stack (`RAFR-v1 + Qwen3-VL-Reranker-2B [vl_min_prob=0.0] + A1-E0`), plus the accepted Stage 18 `B5` retrieval stack: `T1_depth192` + `R1-C` (`PUE_WUE_UNIT_RE`) + WP3 Protected Post-Packer-V2 Expansion (`4 KB` separate cap, `max_stitched_chars=2400`).

---

## 3. Exact Request Delta & Reusable Request Breakdown (60q × 2 Arms = 120 Evaluations)

| Category | `A+RAFR` | `B5+RAFR` | Combined | Unique Fresh M1 Calls Needed |
|---|---:|---:|---:|---:|
| Non-triggered (guaranteed byte-identical fallback) | 37 | 38 (`+q057`) | 75 | 0 (reuse 60q text-only) |
| Triggered, no figure admitted (byte-identical fallback) | 8 | 8 | 16 | 0 (reuse 60q text-only) |
| **Total exact-SHA reusable from 60q text-only run** | **45** | **46** | **91** | **0 (`$0.00`)** |
| **RAFR-enriched (request SHA changed)** | **15** | **14** | **29** | **28** (`q474` shared across `A` & `B5`) |

### Detailed Audit of the 15 Changed Questions

| QID | Selected Figure (`A+RAFR` / `B5+RAFR`) | `A+RAFR` == Hist G3 | `B5+RAFR` Changed? | `A1-E0` Cache Miss | `VL-Reranker` Cache Miss | Hist G3 (`A+RAFR`) Score | Text60 `A` Score | Text60 `B5` Score |
|---|---|---|---|---:|---:|---:|---:|---:|
| `q008` | `Figure 1` / `Figure 1` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q057` | `Fig. 1` / *not triggered* | Yes | **No** (`low_text_already_resolved`) | 0 / 0 | No / No | 0.8000 | 0.8000 | 0.8000 |
| `q097` | `Figure 9` / `Figure 9` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q104` | `Fig. 4` / `Fig. 4` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q219` | `Figure 2` / `Figure 2` | Yes | Yes | 0 / 0 | **No / Yes (B5)** | 1.0000 | 1.0000 | 1.0000 |
| `q264` | `Raster Figure p1.1` / `Raster Figure p1.1` | Yes | Yes | 0 / 0 | No / No | **1.0000** (`4`) | **0.0500** (`is_blank`) | **0.0500** (`is_blank`) |
| `q326` | `Figure 3` / `Figure 3` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q334` | `Figure 9` / `Figure 9` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q390` | `Fig. 7` / `Fig. 7` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q410` | `Raster Figure p2.1` / `Raster Figure p2.1` | Yes | Yes | 0 / 0 | No / No | 0.0500 | 0.0500 | 0.0500 |
| `q415` | `Fig. 5` / `Fig. 5` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q416` | `Figure 1` / `Figure 1` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q474` | `Figure 6` / `Figure 6` (*shared SHA*) | Yes | Yes (shared w/ `A`) | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q515` | `Raster Figure p3.1` / `Raster Figure p3.1` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |
| `q555` | `Fig. 2` / `Fig. 2` | Yes | Yes | 0 / 0 | No / No | 1.0000 | 1.0000 | 1.0000 |

### Reconciliation of the Historical Gate 3 (`0.8353`) vs Fresh Text-Only `A` (`0.8050`) Gap

| Cohort Slice | Historical `H` (`A+RAFR`) | Fresh Text-Only `A` | Fresh Text-Only `B5` | `H - A` | `B5 - A` |
|---|---:|---:|---:|---:|---:|
| **15 RAFR-enriched questions** | `0.9233` | `0.8600` | `0.8600` | `+0.0633` (`+0.0158` on 60q, entirely `q264`) | `+0.0000` |
| **45 Non-enriched questions** | `0.8059` | `0.7867` | `0.8015` | `+0.0193` (`+0.0144` on 60q, generation variance) | `+0.0148` |
| **All 60 Gate 3 questions** | **`0.8353`** | **`0.8050`** | **`0.8161`** | **`+0.0303`** | **`+0.0111`** |

- **`q057`:** `B5`'s expanded text context caused `assess_visual_need` to return `low_text_already_resolved` (`triggered=False`), avoiding an unnecessary visual call while keeping the identical `0.8000` score (`0` correct, citation penalty unchanged).
- **`q219`:** The sole `B5` VL-reranker cache miss occurred because `B5` already promoted `jegham2025::p8::fig2` (`Figure 2`) to rank #1 pre-rerank (`['jegham2025::p8::fig2', 'zschache2025::p8::fig1', 'jegham2025::p9::fig3', 'greenserv2026::p9::fig4', 'zschache2025::p9::fig3']`), replacing `caravaca2025::p12::fig14`. Offline fallback kept `Figure 2` and hit the `A1-E0` cache; once `venv-vlm` is restored, live VL reranking on `q219 B5` will be a `$0.00` local GPU verification.

---

## 4. Minimal Additional Validation Plan & Budget (Not Yet Authorized)

To validate full production `A+RAFR` vs `B5+RAFR` under matched fresh `Wafer` routing before Stage 19:
- **Requests to dispatch:** **28 unique fresh M1 requests** (`15` for `A+RAFR`, `14` for `B5+RAFR`, `1` shared on `q474`), reusing **91/120** exact-SHA responses from the completed 60q evaluation at `$0.00`.
- **Dispatch policy:** Sequential settlement, zero automatic retries, zero new planner calls, zero paid vision calls.
- **Budget:**
  - Estimated actual spend (no cache): **`$0.038341`**
  - Estimated actual spend (with Wafer prefix cache): **`$0.028756`**
  - Sequential peak committed estimate: **`$0.045473`**
  - Recommended sequential hard cap: **`$0.06`**
- **Prerequisites before Stage 19 (Zero-Touch 15q / Final Test):**
  1. Authorize and run the **28-request (`$0.06` cap)** matched `A+RAFR` vs `B5+RAFR` confirmation on the 15 RAFR-enriched questions (confirming `B5+RAFR` recovers `q264` with zero RAFR regressions).
  2. Restore persistent `venv-vlm` + `Qwen3.5-9B` weights (previously in `/tmp/wattbot-stage14.VJejE4`) and verify cache-first lookup in `live_visual_runtime.py` so unseen Stage 19 figures execute live `Qwen3-VL-Reranker-2B` + `A1-E0` without falling back.

---

## 5. Artifacts Produced

- [`STAGE18_RAFR_RECONCILIATION_MANIFEST.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_RAFR_RECONCILIATION_MANIFEST.json)
- [`RAFR_RECONCILIATION_TRIGGERED.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/RAFR_RECONCILIATION_TRIGGERED.csv)
- [`built_prod_rafr_triggered.jsonl.gz`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz)
- [`STAGE18_PROD_A_CONFIG.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_PROD_A_CONFIG.json)
- [`STAGE18_PROD_B5_CONFIG.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage18_rafr_reconciliation_20261127/STAGE18_PROD_B5_CONFIG.json)
- [`reconcile_rafr_60q.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18f/reconcile_rafr_60q.py)
