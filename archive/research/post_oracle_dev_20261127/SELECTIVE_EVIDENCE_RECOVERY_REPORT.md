# WP3 — Selective Evidence Recovery Report (Final M1 Context Verified)

**Date (UTC):** 2026-11-27  
**Implementation:** [`repro/post_oracle/selective_recovery.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/selective_recovery.py)  
**Status:** **`JUSTIFIED_FOR_INDEPENDENT_SCREENING`** (`q221` recovery verified through final M1 context with `60/60` original evidence preserved).

## Final M1 Context Verification (`60q` Gate 3; [`targeted_R_final_context_check.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/targeted_R_final_context_check.json))
- **`q221`:** `a0_has_req=False → r_has_req=True` — `gao2025:sec21:p44` (`BigScience BLOOM 176 July 2022 433.2 MWh`) propagated cleanly into the final M1 context under the separate `4,500 B` recovery cap.
- **Preservation:** `60/60` original Packer V2 evidence preserved verbatim (`0` evictions, `0` visual/C2 disruptions); `17/60` requests received non-evicting supplemental spans (churn alone not treated as regression; control safety will be verified directly in matched fresh screening).
