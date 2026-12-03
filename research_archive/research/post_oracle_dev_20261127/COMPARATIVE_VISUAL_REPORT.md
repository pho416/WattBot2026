# WP6 — Comparative Visual Extraction Report (Neutralized `V1-Prompt`, Local `/tmp` `Qwen3.5-9B`)

**Date (UTC):** 2026-11-27  
**Status:** **`JUSTIFIED_FOR_INDEPENDENT_SCREENING`** (example leakage eliminated; all 20/20 bars verified on `q410`; V1-Layer2 kept OFF; `\$0.00` paid API calls).

## 1. Prompt Neutralization & Full-Bar Verification
- Removed the contaminated `2005-2024 / 2007` example from [`repro/stage18d/visual_v1.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/stage18d/visual_v1.py#L23-L26), replacing it with a domain-neutral synthetic example (`categories A-F`) and a concise one-`Total`-per-bar rule so all visible bars fit cleanly within `max_new_tokens=1800`.
- **Local GPU rerun (`/tmp/wattbot-stage14.VJejE4`, `Qwen/Qwen3.5-9B @ c202236235762e1c871ad0ccb60c8ee5ba337b9a`, 3 idle RTX 2080 Ti GPUs):**
  - **`q410` (`wpf2026::p2::xref4`, `93.97s`, `parsed=True`):** Identified `"stacked bar chart"` and extracted **all `20/20` visible years (`2005`–`2024`)**: `2005: 70.0M`, `2006: 70.0M`, **`2007: 71.0M` (verified global peak across all 20 bars)**, `2008: 70.0M`, `2009: 66.0M`, `2010–2012: 68.0M`, `2013–2015: 67.0M`, `2016: 69.0M`, `2017: 68.0M`, `2018: 66.0M`, `2019: 65.0M`, `2020: 63.0M`, `2021: 65.0M`, `2022: 66.0M`, `2023: 65.0M`, `2024: 64.0M`. Relation states: *"Across all visible years (2005-2024), the year 2007 has the highest total bar height (approx 71.0M), followed by 2005 and 2006 (approx 70.0M), and 2008 (approx 70.0M)."* (Minor note: prose relation called `2024` lowest despite `2020 [63.0M]` in observations; global maximum `2007` is verified across all 20 bars.)
  - **`q264` (`22.18s`, `parsed=True`, `obs=4`):** Preserved exact 4 categories (`Cancelled, Paused, Planned, Running`).
  - **`q219` (`14.39s`, `parsed=True`, `obs=1`):** Preserved box-plot structure with 0 false absence.
  - **`q515` (`57.17s`, `parsed=True`, `obs=9`):** Preserved inflation-adjusted revenue vs GW demand contrast with 0 false absence.
