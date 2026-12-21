# Independent `P`, `R`, and `V` Matched Screening Report (`$0.05` Sequential Hard Cap)

**Date (UTC):** 2026-11-27  
**Status:** `ALL_THREE_INDEPENDENT_ARMS_PASSED_ACCEPTANCE_CRITERIA` (No combination or promotion yet; `S` & `B` kept on `HOLD`)  
**Spend:** `$0.027341` vs `$0.05` sequential hard cap (`28/28` completed on `Wafer`, `$0.000000` unresolved reservations, `0` retries)  
**Zero-touch 15 validation IDs:** Untouched (`0` inspected, `0` consumed)

---

## 1. Pre-Dispatch Reconciliation & `V` Audit
- **Reconciled unique cohort counts:** **`14` unique questions** (`5` targets: `q138, q156, q221, q410, q451`; `9` unique controls: `q008, q025, q057, q149, q150, q219, q264, q293, q515`), deduplicated to **`28` unique fresh M1 requests** (`14 A0 + 8 P + 2 R + 4 V`).
- **`V` `q410` minimum-value inconsistency (logged prior to dispatch):** Across all 20 extracted bars (`2005`–`2024`), `observations` recorded `min = (2020, 63.0M)` while the second prose relation stated *"The year 2024 has the lowest total bar height (approx 64.0M)"*. The global maximum `(2007, 71.0M)` is 100% consistent across all 20 observations and the first relation.

---

## 2. Independent Matched Screening Scorecards (`Score.py` + D1, `Wafer` 28/28)

### A. Arm `P` (Guarded Planner Repair) vs Fresh `A0` (`8q`) — **PASS**
- **Official Score:** `0.6333 (5/8)` → **`0.9383 (8/8)`** (**`+0.3050`**) | Control answer regressions: **`0`** | False Abs: `0 → 0`
- `q156` (target): `0.1167 (1.52)` → **`0.8667 (1.45)`** (`+0.7500`)
- `q451` (target): `0.0500` → **`1.0000 (node and system, f1=1.00)`** (`+0.9500`)
- `q138` (target): `0.8500` → `0.8400` (`-0.0100`, citation F1 `0.40 → 0.33`, answer exact)
- `q293` (control): `0.2500 (income effect)` → **`1.0000 (real income effect)`** (`+0.7500`)
- `q057, q149, q219, q515` (controls): `4/4` exact ties (`+0.0000`)

### B. Arm `R` (Selective Evidence Recovery) vs Fresh `A0` (`6q`) — **PASS**
- **Official Score:** `0.6750 (4/6)` → **`0.8361 (5/6)`** (**`+0.1611`**) | Control answer regressions: **`0`** | False Abs: **`1 → 0`**
- `q221` (target): `0.0500 (is_blank)` → **`1.0000 (86.8, f1=1.00)`** (`+0.9500`)
- `q150` (control): `0.8500 (f1=0.40)` → **`0.8667 (f1=0.50)`** (`+0.0167`)
- `q008, q025, q264, q293` (controls): `4/4` exact-SHA identical ties (`+0.0000`)

### C. Arm `V` (Neutralized `V1-Prompt` Comparative Visual Extraction) vs Fresh `A0` (`4q`) — **PASS**
- **Official Score:** `0.7625 (3/4)` → **`1.0000 (4/4)`** (**`+0.2375`**) | Control answer regressions: **`0`** | False Abs: **`1 → 0`**
- `q410` (target): `0.0500 (is_blank)` → **`1.0000 (2007, f1=1.00)`** (`+0.9500`)
- `q264, q219, q515` (controls): **`3/3` perfect `1.0000`** (`+0.0000`)

---

## 3. Budget & Artifacts
- **Spend:** `$0.027341` (`28/28` completed, `$0.022659` remaining under `$0.05` cap, `$0.000000` unresolved).
- **Cumulative spend (Stage 18 + Post-Stage 18):** `$0.263627` (`273` completed requests, `$0.000000` outstanding).
- **Artifacts:**
  - [`PRV_SCREENING_SUMMARY.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_SUMMARY.json)
  - [`PRV_SCREENING_PER_QUESTION.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_PER_QUESTION.csv)
  - [`PRV_SCREENING_BUDGET_LEDGER.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_BUDGET_LEDGER.json)
  - [`PRV_SCREENING_RESPONSES.jsonl`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_dev_20261127/prv_matched_screening_20261127/PRV_SCREENING_RESPONSES.jsonl)
