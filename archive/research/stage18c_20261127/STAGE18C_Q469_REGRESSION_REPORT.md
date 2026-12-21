# Stage 18C — `q469` Mandatory Hard Regression Control Report

## 1. Ground Truth & Historical Failure Mechanism
- `q469` requires two independent gold evidence groups from two documents:
  - Group 1 (`argerich2026`): `argerich2026:sec7:p9:s199` (sentence, 143 chars)
  - Group 2 (`wattgpu2026`): `wattgpu2026:sec2:p2:s37` (sentence, 167 chars) OR `wattgpu2026:sec1:p1:s22` (sentence, 209 chars)
- **Control verification:** `L1_pure_bm25l_ctrl` **FAILED** `q469` (`wattgpu2026:sec1:p1:s22 = None`, `s37 = None`, sentence count dropped `34 -> 20`, paragraph count jumped `11 -> 21`), confirming our offline harness faithfully detects the historical Stage 13 short-node displacement failure.

## 2. Per-Treatment `q469` Results

| Treatment | All Gold Groups Present? | `argerich2026:s199` Rank | `wattgpu2026:s22` Rank | `wattgpu2026:s37` Rank | Sentences / Paras / Tables | Off-Gold Cands | Verdict |
|---|---|---:|---:|---:|---|---:|---|
| `B0_baseline_F1` | **PASS** | 5 | **1** | None | 34 / 11 / 2 | 40 | Baseline |
| `L1_pure_bm25l_ctrl` | **FAIL** | 9 | **None** | None | 20 / 21 / 5 | 41 | **Hard Fail (expected)** |
| `T1_depth192` | **PASS** | 5 | **1** | None | 33 / 12 / 2 | 40 | **CLEAN PASS (0 displacement)** |
| `T2_cutoff24` | PASS | 5 | 1 | 53 | 53 / 16 / 2 | 61 (+21) | Pass, high distractor bloat |
| `T2_cutoff32` | PASS | 6 | 1 | 54 | 71 / 20 / 3 | 84 (+44) | Pass, severe distractor bloat |
| `T3_kind_aware_16` | PASS (candidate pool) | 4 | **24** (displaced!) | 36 | 28 / 14 / 6 | 40 | **WARN: rank displacement (`#1 -> #24`)** |
| `T3b_kind_guard_tbl2` | PASS (candidate pool) | 4 | **24** (displaced!) | None | 32 / 10 / 6 | 41 | **WARN: rank displacement (`#1 -> #24`)** |
| `T4_combined_kind24` | PASS (candidate pool) | 6 | **25** (displaced!) | 46 | 42 / 21 / 7 | 60 (+20) | **WARN: rank displacement + bloat** |
| `T4b_depth192_tbl2` | PASS (candidate pool) | 4 | **39** (displaced!) | None | 30 / 12 / 6 | 41 | **WARN: rank displacement (`#1 -> #39`)** |

## 3. Downstream Packing Impact on `q469`
- On `T4b_depth192_tbl2` (where `wattgpu2026:s22` was displaced to rank `#39`):
  - **Canonical Packer V2:** **PASS (`2/2` gold groups packed)** because Packer V2's per-sub-query rank preservation rescued `wattgpu2026:s22`.
  - **Shadow Relational Bundle Selector (`select_relational_bundle_shadow`):** **FAIL (`1/2` gold groups packed)** across all 4 weight ablations because rank `#39` fell below the greedy 16-span cutoff.
- **Root cause of rank displacement under `T3`/`T3b`:** `wattgpu2026:s22` sat at rank 15–16 in a secondary query that previously gave it a 2-query RRF boost (`#1`). Injecting 2 table nodes into slots 15–16 bumped it out of that secondary query's top-16, reducing it to a 1-query hit (`#24`).
- **Gate Decision:** `T1_depth192` passes `q469` with **zero rank displacement**. `T3`/`T3b`/`T4`/`T4b` and the shadow bundle selector are **held in opt-in/shadow status** and NOT promoted.
