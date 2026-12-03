# `B5+RAFR` Statistical & Experimental Closeout (WP5)

**Date (UTC):** 2026-11-27  
**Primary Comparison:** Matched 60-question Gate 3 cohort, fresh `Wafer` routing (`A+RAFR` vs `B5+RAFR`).

---

## 1. Paired Bootstrap Confidence Intervals & Sensitivity Analyses (`10,000` Resamples, Seed `42`)

| Slice / Comparison | `n` | Point Delta (`B5 - A`) | 95% Paired Bootstrap CI | `P(boot <= 0)` | Interpretation |
|---|---:|---:|---|---:|---|
| **Full 60q `B5+RAFR` vs `A+RAFR`** | **60** | **`+0.0111`** | **`[-0.0044, +0.0381]`** | `0.2776` | Positive point gain (`2W/1L/57T`, 5/5 criteria passed); CI crosses 0 due to `57/60` ties |
| **Excl. reused Stage 18F.2 (`q176`, `q189`)** | 58 | `+0.0115` | `[-0.0046, +0.0391]` | `0.2759` | Identical direction and magnitude |
| **Excl. shared `A==B5` identical requests** | 58 | `+0.0115` | `[-0.0046, +0.0391]` | `0.2814` | Identical direction and magnitude |
| **Diagnostic excl. `q293` (sensitivity only)** | 59 | `-0.0014` | `[-0.0051, +0.0008]` | `0.7665` | Confirms the `+0.0111` gain is driven by `q293` (`+0.75`) plus `q190` (`+0.0167`) minus `q025` (`-0.10`) |
| **Full 60q `B5_text` vs `A_text`** | 60 | `+0.0111` | `[-0.0044, +0.0381]` | `0.2776` | Exact additivity of `B5` and `RAFR` |

**Honest statistical conclusion:** `B5+RAFR` passes all 5 pre-specified operational acceptance criteria with zero answer regressions and a `+0.0111` point improvement, while the 95% bootstrap CI (`[-0.0044, +0.0381]`) reflects low statistical power from `57/60` ties. Preserving `A+RAFR` as immutable fallback remains good discipline.

---

## 2. Historical Score & D1 Serialization Reconciliation

### A. Historical `H` (`0.8353`) vs Fresh `A+RAFR` (`0.8208`) vs `B5+RAFR` (`0.8319`)
- **`A+RAFR` reproduces `H` request-for-request on 60/60 questions** (`23/23` exact SHA match among RAFR-triggered questions; `37/37` guaranteed byte-identical nonvisual fallback).
- The **`-0.0145` gap** between historical `H` (`0.8353`) and fresh `A+RAFR` (`0.8208`) occurs entirely on the **45 non-enriched questions** (`0.8059` vs `0.7867`, `+0.0193 × 45/60 = +0.0144`) and represents **historical-vs-fresh `Wafer` generation variance** on identical requests.
- On the **15 RAFR-enriched questions**, fresh `A+RAFR` (`0.9233`) and fresh `B5+RAFR` (`0.9233`) match historical `H` (`0.9233`) **identically (`0.0000` gap)**, with RAFR contributing **`+0.0158`** (`q264`: `0.0500 → 1.0000`) to both arms.

### B. D1 / `deterministic_v2=True` Serialization Effect (60q)
| Arm | `deterministic_v2=False` | `deterministic_v2=True` (+ D1) | D1 Lift |
|---|---:|---:|---:|
| `A+RAFR` | `0.7958` | `0.8208` | **`+0.0250`** |
| `B5+RAFR` | `0.8069` | `0.8319` | **`+0.0250`** |
| **`B5+RAFR - A+RAFR`** | **`+0.0111`** | **`+0.0111`** | **`0.0000` (neutral)** |

D1 provides an exact `+0.0250` formatting/normalization lift identically to both arms without biasing the `B5` vs `A` comparison.

---

## 3. Unique Evaluated Development Questions & Fresh vs Reused Request Accounting

- **Unique evaluated development questions across Stage 18 (`18F` ∪ `18F.2` ∪ `60q Gate 3`):** **`84` unique questions**
  - Stage 18F screening: `24` questions (`0` overlap with Gate 3 60q).
  - Stage 18F.2 diagnostic: `12` questions (`10` overlapping 18F; `2` [`q176`, `q189`] overlapping Gate 3 60q).
  - Gate 3 exposed evaluation: `60` questions (`A_text`, `B5_text`, `A+RAFR`, `B5+RAFR`).
- **Strict zero-touch validation cohort (`15` IDs):** **`0` overlap** (`0` inspected, `0` consumed).
- **Fresh inference vs shared/reused request breakdown in `60q A+RAFR vs B5+RAFR` (`120` arm-questions):**
  - **Fresh M1 requests dispatched across 60q text-only + RAFR confirmation:** `114` (text-only) + `28` (RAFR-enriched) = **`142` fresh M1 inferences** (`$0.105858 + $0.027369 = $0.133227`).
  - **Exact-SHA reused responses:** `4` from fresh Stage 18F.2 (`q176 A/B5`, `q189 A/B5`) + `91/120` reused from 60q text-only during the RAFR confirmation (`$0.00`).
  - **Shared cross-arm `A==B5` identical requests:** `2` in text-only + `1` (`q474`) in RAFR confirmation (`0` duplicate paid calls).
