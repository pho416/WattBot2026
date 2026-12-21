# Stage 18F — Architecture Decision & ECLL Verdict

## Executive Decision: **PRESERVE NATIVE BASELINE (`Arm A`) — DO NOT PROMOTE TREATMENT B OR FULL ECLL**

Stage 18 tested whether Evidence-Grounded Reasoning (ECLL) and targeted retrieval/planner/visual interventions actually improve WattBot under matched controls rather than merely adding complexity. The empirical answer is clear and selective:

## 1. Component-by-Component Verdict

| Component | Measured Result | Verdict |
|---|---|---|
| **D1 — Stage 18A Deterministic Serializer** (`q171`, `q515`) | Fixes `q171` (`100000`) & `q515` (`(15,14.6)`), **0 regressions** across 293 historical M1 records & 36 unit tests | **KEEP (Zero-Regression Win)** |
| **Stage 18A Read-Only `LineageRecorder`** | Compact ~14KB/Q node-ID lineage, zero context/request mutation | **KEEP (Observability Hygiene)** |
| **V1-Layer2 (`shows X, not Y` self-absence gate)** | Rejects `q515` false-admission revenue chart offline, 0 regressions on cached figures | **KEEP (Opt-In Visual Guard)** |
| **R2 — Planner `P1` (`reasoning=off, 256`)** | Eliminates `6/10 -> 0/10` pilot fallbacks (`$0.000249`), **but** leaks direct answers on `q138`/`q057` (causing `q138` retrieval regression) and collapses `q009` | **HOLD until prompt guard added** |
| **Treatment B (`T1_depth192 + R1-B + R1-C`)** | Passed 77q offline recall gate, **but REGRESSED `-0.0340` on matched 24q live M1** (`0.7225` vs `0.7565`, `q516` false abstention `64 -> is_blank`, `0` answer wins) | **REJECT / DO NOT EXPAND TO 60Q** |
| **R1-A (`T3`/`T3b`) & ECLL Module 3 Shadow Bundles** | Displaced/regressed `q469` (`#1 -> #24`, bundle `1/2` vs Packer V2 `2/2`) | **REJECT / KEEP PACKER V2** |
| **ECLL Modules 1, 2, 4, 5 (Observational Shadow)** | Auditable lineage, demand manifest, and deterministic claim citation integrity (`100%`), **zero direct answer-quality gain** without model-visible/blocking integration | **KEEP AS DIAGNOSTIC TOOLING ONLY (Remove from production hot path)** |
| **S1 (`operand_verification`), N1 (`q052`), V1-Prompt** | S1 risks `q150` false rejection; N1 causes 4 Gate 3 regressions (`q183`); V1-Prompt weights absent | **HOLD** |

## 2. Does Full ECLL Integration Justify Its Complexity?
**No.** Full ECLL integration into the production answer path is **not justified** by current evidence:
- Offline proxy gains (`T1_depth192 + R1-B` `+2` judged groups on 77q) **did not translate into live M1 gains** (`-0.0340` on 24q due to `q516` context displacement under Packer V2's 20KB budget).
- Observational ECLL modules (M1/M2/M4/M5) provide strong debugging and auditability at near-zero CPU cost, but do not improve scores on their own.
- **Recommended lean baseline to keep frozen:** Canonical Stage 17 Native Baseline (`Arm A`: `F1` + `Packer V2` + `Safe Dense Dedup` + `Vector Ties` + `A1-E0` + `M1`) + **Stage 18A D1 serializer** + **read-only LineageRecorder** + **opt-in V1-Layer2 absence gate**.

## 3. Stopping Conditions Verified
- Canonical `configs/inference/candidate.json` untouched.
- `configs/inference/semantic_candidate.json` unpromoted.
- Historical Stage 13–17 artifacts untouched.
- Strict 15 zero-touch validation IDs uninspected and frozen in `STAGE18F_FINAL_VALIDATION_MANIFEST.json`.
- Waiting for explicit user authorization before any independent validation or submission-baseline promotion.
