# Combined `PRV` Integration & Offline Evaluation Report (Over Frozen `B5+RAFR`)

**Date (UTC):** 2026-11-27  
**Status:** `ALL_OFFLINE_GATES_PASSED_STOPPED_AT_BUDGET_GATE`  
**Paid API calls spent:** `$0.000000` (0 requests)  
**Held components:** `S` (WP4) and `B` (WP5) kept strictly OFF / `HOLD`; `WP7` kept on `HOLD`.  
**Frozen files untouched:** `configs/inference/candidate.json`, `configs/inference/semantic_candidate.json`, `Score.py`, frozen `B5+RAFR` (`A0`), and all `15` strict zero-touch validation IDs.

---

## 1. Unified `PRV` Runtime Integration ([`prv_unified.py`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/post_oracle/prv_unified.py))
- **Stage 1 (`P` — Guarded Planner Repair):** Preserves all valid `P0` plans verbatim (`39/60` in Gate 3). On observable planner failures (`21/60` verbatim fallbacks), uses leakage-guarded eligible `P1` receipts where cached (`6/21`) and falls back safely to deterministic clause decomposition on **planner cache misses** (`15/21`) with zero paid calls.
- **Stage 2 (`V` — Neutralized `V1-Prompt` Comparative Visual Extraction):** Appends verified neutralized `Qwen3.5-9B` visual observations (`q410` all 20/20 bars + controls `q264`, `q219`, `q515`) without evicting any original text or `A1-E0` evidence (`V1-Layer2` kept OFF).
- **Stage 3 (`R` — Selective Evidence Recovery):** Append-only post-Packer-V2 recovery under a separate `4,500 B` cap (`max_recovered_spans=3`) and a hard `256,000 B` total wire-size guard.
- **Tests:** `17/17` tests passing (`tests/test_prv_unified.py`, `tests/test_post_oracle_components.py`, `tests/test_stage17_unified.py`), including planner cache-miss fallback and combined `R + V` non-eviction invariants.

---

## 2. Offline Gate Results

### Gate 1 — 60q Gate 3 Evidence Propagation ([`PRV_60Q_PROPAGATION_AUDIT.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_PROPAGATION_AUDIT.csv))
- **Component interaction breakdown (`60q`):** `unchanged_eq_A0 = 29`, `P = 11`, `R = 8`, `P+R = 8`, `P+V = 2` (`q219`, `q515`), `V = 2` (`q264`, `q410`), `P+R+V = 0`.
- **Gold-document recall (60q, eval only):** `A0 = 0.9306` → **`PRV = 0.9611` (`+0.0306`)**.
- **Required evidence newly recovered:** **`['q156', 'q221', 'q410', 'q451']`** (all 4!) | **Lost:** **`[]` (0)**.
- **Original evidence preservation:** **`60/60`** | **Max wire bytes:** `230,390 B` (`<= 256,000 B`).

### Gate 2 — 77q Offline Regression Gate & `q469` / `q516` Hard Guards ([`PRV_77Q_REGRESSION_GATE.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_77Q_REGRESSION_GATE.json))
- **77q Gold-document recall:** `B5 = 0.9767` → **`PRV = 0.9767`** (zero regression).
- **49q Gold-group recall:** `B5 = 0.7455 (36/49)` → **`PRV = 0.7455 (36/49)`** (zero regression).
- **`q469` hard guard:** **`PASS`** (`true`).
- **`q516` hard guard (`greenserv2026:sec8:p9`, `0.64-0.65`):** **`PASS`** (`true`, valid `P0` untouched, `0.64-0.65` preserved verbatim).

---

## 3. Matched 60q `A0` vs `PRV` Screening Manifest & Budget Authorization Gate (Not Dispatched)
- **Exact-SHA reuse from completed fresh `Wafer` runs (`$0.00`):**
  - `A0`: **`60/60`** exact-SHA reusable from completed 60q `B5+RAFR` evaluation.
  - `PRV`: **`37/60`** exact-SHA reusable (`29` byte-identical to `A0` + `8` already completed in `PRV_SCREENING_RESPONSES.jsonl`).
- **Unique new fresh M1 requests needed:** **`23`** (`31` total `PRV` changed vs `A0`, minus `8` already completed on fresh `Wafer`).
- **Conservative budget (`deepseek/deepseek-v4.1-flash-1017`, `Wafer`, `max_tokens=8192`, `0` retries):**
  - Estimated actual spend (no prefix cache): **`$0.031965`**
  - Estimated actual spend (with Wafer prefix cache): **`$0.023974`**
  - Max single-request reservation: **`$0.006691`**
  - Sequential peak committed estimate (no cache): **`$0.038656`**
  - Sum of simultaneous 8,192-token reservations: **`$0.132260`**
  - **Recommended sequential hard cap:** **`$0.05`**
- **Pre-specified acceptance criteria:** (1) `PRV` official `Score.py` gain `>= +0.0150` over `A0` (`0.8319 → >= 0.8469`), (2) answer accuracy `> 50/60`, (3) false abstentions `<= 4/58`, (4) `100%` NA accuracy (`2/2`), (5) `0` severe regressions (`< -0.50`) and `wins > losses`.
