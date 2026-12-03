# Stage 18F — Matched 24-Question Experiment Report

## 1. Experimental Controls (Strictly Matched)
- **Cohort:** 24 exposed Stage 15/17 Gate 1 development questions (`zero_touch_overlap = 0`; the 15 strict zero-touch validation IDs were never inspected or touched).
- **Held identical across Treatments A, B, and C:**
  - M1 model: `deepseek/deepseek-v4.1-flash-1017`, `reasoning={"effort":"medium"}`, `max_tokens=8192`, `temperature=0.0`.
  - Planner queries: frozen Stage 13 / Native20c queries (zero live planner calls; `P1` NOT silently promoted due to `q138` regression).
  - Packer V2 (`20,000 B`, `16 spans`), Safe Dense Dedup, Vector Ties, Answer Contract V2 disabled, official `data/raw/Score.py`.
  - **D1 (Stage 18A serializer)** applied consistently across A, B, and C.
  - **Held out of all treatments:** `S1` (HOLD), `N1` (HOLD), `V1-Prompt` (HOLD), and ECLL Module 3 bundle replacement of Packer V2 (HOLD).
- **Cache reuse policy:** Cached Stage 16 `arm_D` M1 responses were reused **only** when rebuilt `final_request_sha256` was byte-identical (`24/24` exact matches for Treatment A = `$0.000`; `0/24` for Treatment B = 24 fresh M1 calls).

## 2. Matched 24-Question Official Scorecard (`STAGE18F_SCORECARD.csv`)

| Treatment | Official Score | Answer Acc | Citation F1 | Cit Prec / Rec | False Abstention | Serialization Pass | Claim Cit Integrity | ECLL Lineage Comp | Incremental Spend | Mean Latency |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| **A — Native Baseline (+ D1)** | **`0.7565`** | **`0.7500` (18/24)** | **`0.7806`** | `0.818 / 0.771` | **`0.0435` (1/23)** | `1.0000` | `1.0000` | `1.0000` | `$0.000000` | **`3.62s`** |
| **B — Baseline + `T1_depth192 + R1-B + R1-C` (+ Shadow ECLL M1/M2 + D1)** | `0.7225` (`-0.0340`) | `0.7083` (17/24) | `0.7597` (`-0.0209`) | `0.806 / 0.750` | `0.0870` (2/23) | `1.0000` | `1.0000` | `1.0000` | `$0.033109` | `4.05s` |
| **C — B + Observational ECLL M4/M5 Certificate (+ D1)** | `0.7225` (`-0.0340`) | `0.7083` (17/24) | `0.7597` (`-0.0209`) | `0.806 / 0.750` | `0.0870` (2/23) | `1.0000` | `1.0000` | `1.0000` | `$0.000000` over B | `4.05s` |

*(Note: Treatment C's official score equals Treatment B's by construction because ECLL M4/M5 are strictly observational and non-blocking; zero answer-quality gains are claimed from observational logging.)*

## 3. Paired Win/Loss Analysis (`STAGE18F_PAIRED_REGRESSION_MATRIX.csv`)
- **B vs A:** **3 WINS, 2 LOSSES, 19 TIES** (`q469` stayed `1.0` TIE — PASS).
  - **WINS (citation-only, 0 answer wins):** `q301` (`0.84 -> 0.85`), `q438` (`0.85 -> 0.90`), `q454` (`0.90 -> 1.00`).
  - **LOSSES:** `q468` (`0.8667 -> 0.84`, minor citation loss) and **`q516` (`1.00 -> 0.05`, severe answer regression: `64 -> is_blank` false abstention!)**.
- **Root cause of `q516` regression:** End-to-end `R1-B` sentence stitching (`689/1,472` candidates stitched across the 24q cohort) expanded earlier sentence spans inside Packer V2's fixed 20KB budget, shifting supplemental span packing on `q516` (`137,821 B -> 132,987 B`) and causing M1 to miss GreenServ's `64%` reduction and falsely abstain.

## 4. Separate V1-Layer2 Visual Ablation (Not Mixed Into A/B/C)
- Evaluated offline on cached Gate 3 A1-E0 receipts (`outputs/research/stage18d_20261127/STAGE18D_VISUAL_ABLATION.csv`): rejected `q515`'s false-admission revenue chart (`Raster Figure p3.1`), `0` regressions on all other cached figures; `V1-Prompt` remains on HOLD (`qwen_v6_weights` absent on host).
