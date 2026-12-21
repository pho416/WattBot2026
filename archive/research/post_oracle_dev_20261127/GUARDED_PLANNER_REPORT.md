# WP2 — Guarded Planner Repair Report (Full `Builder` Replay Verified)

**Date (UTC):** 2026-11-27  
**Implementation:** [`repro/post_oracle/guarded_planner.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/guarded_planner.py)  
**Status:** **`JUSTIFIED_FOR_INDEPENDENT_SCREENING`** (full `Builder` replay passed with **0 losses** and **2 target answer-evidence recoveries + 1 citation doc recovery**).

## Full `Builder` Replay Results (`21/60` Repaired; `39/60` Valid `P0` Byte-Identical to `A0`)
Executed through the actual `B5+RAFR` runtime (`Jina-v3 + F1_depth192 + Packer V2 + WP3 expansion + R1-C + figure_ties + RAFR-v1+VL+A1-E0`; [`targeted_P_full_builder_replay.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/targeted_P_full_builder_replay.json)):
- **`q156` (`eligible_p1_receipt_guarded`):** `a0_req=False → p_req=True`, `docRec 0.50 → 1.00` (`['patterson2021'] → ['strubell2019', 'patterson2021']`, exact `1.58` recovered).
- **`q451` (`eligible_p1_receipt_guarded`):** `a0_req=False → p_req=True`, `docRec 0.00 → 1.00` (`[] → ['tokenpowerbench2025']`, exact `node-, and system-level` recovered).
- **`q138` (`p1_rejected_deterministic_fallback`):** Blocked `P1`'s `"electricity generation"` leakage AND lifted `docRec 0.33 → 0.67` (`['li2025b'] → ['li2025b', 'shehabi2024']`).
- **Losses across all 21 repaired questions:** **`lost_req = []` (0)**, **`doc_rec_losses = []` (0)**; controls (`q057`, `q149`, `q219`, `q293`, `q515`) 100% preserved.
