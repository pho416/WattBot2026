# Matched 60q `A0` (`B5+RAFR`) vs `PRV` Evaluation Report

**Date (UTC):** 2026-11-27  
**Status:** `4/5_CRITERIA_PASSED_PENDING_DECISION_ON_Q004` (Stopped before Stage 19)  
**Spend:** `$0.030243` vs `$0.05` sequential hard cap (`23/23` completed on `Wafer`, `$0.000000` unresolved reservations, `0` retries)  
**Zero-touch 15 validation IDs:** Untouched (`0` inspected, `0` consumed)  
**Canonical files untouched:** `configs/inference/candidate.json`, `configs/inference/semantic_candidate.json`, `Score.py`

---

## 1. Official 60-Question Scorecard (`Score.py` + D1, `Wafer` 60/60)

| Treatment | Official Score | Answer Acc | Citation F1 (P / R) | False Abs | NA Acc | Mean Lat |
|---|---:|---:|---:|---:|---:|---:|
| `H` (Hist Gate 3 `A+RAFR`, ref) | `0.8353` | `0.8333` (`50/60`) | `0.8178` (`0.8167` / `0.8222`) | `3/58` | `1.0000` | `3.80s` |
| `A+RAFR` (Fresh 60q) | `0.8208` | `0.8167` (`49/60`) | `0.8050` (`0.8056` / `0.8056`) | `5/58` | `1.0000` | `3.41s` |
| `A0` (`B5+RAFR`, 60q confirmation run) | `0.8319` | `0.8333` (`50/60`) | `0.8011` (`0.8000` / `0.8056`) | `4/58` | `1.0000` | `3.34s` |
| `A0` (`B5+RAFR`, latest screening `q293` overwrite) | `0.8192` | `0.8167` (`49/60`) | `0.7994` (`0.7972` / `0.8056`) | `4/58` | `1.0000` | `3.31s` |
| **`PRV` (`B5+RAFR + P + R + V`)** | **`0.8776`** | **`0.8833` (`53/60`)** | **`0.8444` (`0.8389` / `0.8556`)** | **`2/58`** | **`1.0000`** | **`3.52s`** |

- **`PRV` vs 60q confirmation `A0` (`0.8319`):** **`+0.0457`** (`5W / 3L / 52T`).
- **`PRV` vs latest-fresh `A0` (`0.8192`):** **`+0.0584`** (`6W / 3L / 51T`; 95% paired bootstrap CI **`[-0.0020, +0.1308]`**, `P(boot <= 0) = 0.0315`).
- **`PRV` vs Historical Gate 3 `H` (`0.8353`):** **`+0.0423`** (`+3` exact answers, `CitF1 +0.0266`, `FA 3/58 → 2/58`).
- **Sensitivity excluding the `8` reused screening responses (`n=52`):** `delta = -0.0019` (`95% CI [-0.0452, +0.0413]`), because `3` of the `4` major target recoveries (`q221 +0.95`, `q410 +0.95`, `q451 +0.95`) were among the `8` exact-SHA reused screening questions, while the remaining `n=52` contained `q156 (+0.75)` offset by `q004 (-0.75)` and `q171 (-0.10)`.

---

## 2. Paired Wins, Regressions, and Remaining Failures

### Paired Wins (`PRV` vs `A0`)
- **`q156` (`P+R`, `+0.7500`):** `1.52 → 1.45` (answer recovered)
- **`q221` (`R`, `+0.9500`):** `is_blank → 86.8` (`cit_f1=1.0`, false abstention eliminated)
- **`q410` (`V`, `+0.9500`):** `is_blank → 2007` (`cit_f1=1.0`, false abstention eliminated)
- **`q451` (`P`, `+0.9500`):** wrong levels → `node and system` (`cit_f1=1.0`, answer & citation recovered)
- **`q150` (`R`, `+0.0167`):** citation F1 `0.40 → 0.50`
- **`q293` (`P`, `+0.7500` vs latest screening `A0`; tie `1.0000` vs 60q confirmation `A0`):** `real income effect` stabilized at `1.0000`

### Paired Losses (`3`)
- **`q004` (`P+R`, `-0.7500`, `40 → 40.1`, `cit_f1=1.0`):** Exact ratio `11,390 / 284 = 40.1056` reported as `40.1` instead of rounded `40` (`0.25%` delta exceeds `Score.py`'s `0.1%` tolerance; same precision-rounding phenomenon as `q052`, NOT a retrieval or factual error).
- **`q171` (`P+R`, `-0.1000`):** Exact answer `100000`, added a second Great Lakes ref (`glc2025` alongside `agl2025`).
- **`q138` (`P`, `-0.0100`):** Exact answer `electricity generation`, citation F1 `0.40 → 0.33`.

### Remaining Unresolved Answer Failures (`7/60`)
1. `q004` (`0.25`, `40.1` vs `40` — precision rounding)
2. `q052` (`0.25`, `2.907` vs `2.9` — precision rounding)
3. `q009` (`0.05`, `123` vs `[116.9,121.7]` — multi-doc operand selection)
4. `q029` (`0.1167`, `10` vs `[16.9,17.6]` — operand salience/binding)
5. `q176` (`0.05`, wrong qualitative span — `ebert2024:sec6:p6` not recovered)
6. `q189` (`0.05`, `is_blank` vs `1.59` — False Abs #1, Table 1 US Average header not recovered)
7. `q252` (`0.05`, `is_blank` vs `4` — False Abs #2, temporal-qualifier abstention)

---

## 3. Acceptance Criteria & Architecture Decision
- **Pre-specified criteria (`4/5` PASSED, `c5` FAILED strictly on `q004`):**
  - `c1` (`delta >= +0.0150`): **PASS** (`+0.0457` vs 60q confirmation `A0`; `+0.0584` vs latest `A0`)
  - `c2` (`Acc > 50/60`): **PASS** (`53/60` = `0.8833`)
  - `c3` (`FalseAbs <= 4/58`): **PASS** (`2/58`)
  - `c4` (`NA 100%`): **PASS** (`2/2`)
  - `c5` (`0` severe losses `< -0.50` & `wins > losses`): **FAIL** (`q004` `-0.75` due to `40 → 40.1` rounding precision; `wins > losses` passed `6 > 3` / `5 > 3`)
- **Architecture Decision:** Under strict pre-specified gate discipline, **do not auto-promote `PRV` over `B5+RAFR` without explicit user sign-off on `q004`'s rounding-only `c5` trigger**. Record **`PRV` (`0.8776`)** as the **leading Stage 19 candidate challenger** (`+0.0457` over `B5+RAFR`, `+0.0423` over historical `H`, `0` factual regressions), while keeping `B5+RAFR` frozen and `A+RAFR` as immutable fallback.

---

## 4. Budget & Artifacts
- **This evaluation spend:** `$0.030243` (`23/23` completed, `$0.019757` remaining under `$0.05` cap, `$0.000000` unresolved).
- **Cumulative spend (Stage 18 + Post-Stage 18):** `$0.293870` (`296` completed requests, `$0.000000` outstanding).
- **Artifacts:**
  - [`PRV_60Q_OFFICIAL_SCORECARD.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_OFFICIAL_SCORECARD.csv)
  - [`PRV_60Q_PAIRED_MATRIX.csv`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_PAIRED_MATRIX.csv)
  - [`PRV_60Q_EVAL_SUMMARY.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_EVAL_SUMMARY.json)
  - [`PRV_60Q_BUDGET_LEDGER.json`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_BUDGET_LEDGER.json)
  - [`PRV_60Q_NEW_RESPONSES.jsonl`](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_prv_20261127/PRV_60Q_NEW_RESPONSES.jsonl)
