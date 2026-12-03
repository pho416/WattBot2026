# WattBot Stage 16 — Paired Native Evaluation Report (`Arm A` vs `Arm D_v2_dedup`)

**Date**: 2026-11-26  
**Frozen Native Model**: `deepseek/deepseek-v4.1-flash-1017`, `reasoning={"effort": "medium"}`, `max_tokens=8192`, `temperature=0.0`, `deterministic_v2=True`, visual enrichment disabled consistently across arms.  
**Decision**: **PROMOTE `D_v2_dedup` (`Fusion + Packer V2 + Safe Dense Deduplication + C2 + V + M1 + deterministic_v2`)** — improves official weighted score across every split (**+0.0105** on all 77 Qs, **+0.0162** on Stage 13 61 Qs, **+0.0382** on Native20c 20 Qs), achieves **0 answer-value regressions**, and cuts input tokens and API cost by **25.2%**.

---

## 1. Official Evaluation Results (`data/raw/Score.py`, Frozen `deterministic_v2=True`)

| Split | Arm | Official Score | Answer Accuracy | Citation F1 | NA Acc | FA / Inc | Parse Err / Trunc | Mean Prompt Tok | Out (Reas) Tok | Equiv. Full Cost | Mean Lat | Paired W/L/T (`D vs A`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **All 77 Qs** | `A` (`BD_C2_V`) | 0.9174 | 0.9091 (70/77) | 0.9281 | 1.0000 | 2 / 5 | 0 / 0 | 39,910 | 26,943 (17,633) | \$0.1239 | 3.34s | — |
| **All 77 Qs** | **`D_v2_dedup`** | **0.9279 (+0.0105)** | **0.9221 (71/77)** | **0.9316** | **1.0000** | **1 / 5** | **0 / 0** | **29,800 (-25.3%)** | 27,013 (17,718) | **\$0.0927 (-25.2%)** | 3.48s | **3W / 4L / 70T** |
| **Stage 13 (`n=61`)** | `A` (`BD_C2_V`) | 0.8958 | 0.8852 (54/61) | 0.9093 | 1.0000 | 2 / 5 | 0 / 0 | 39,052 | 21,367 (13,919) | \$0.0962 | 3.35s | — |
| **Stage 13 (`n=61`)** | **`D_v2_dedup`** | **0.9120 (+0.0162)** | **0.9016 (55/61)** | **0.9290** | **1.0000** | **1 / 5** | **0 / 0** | **29,291 (-25.0%)** | 19,911 (12,542) | **\$0.0710 (-26.3%)** | **3.33s** | **3W / 2L / 56T** |
| **Native20c (`n=20`)** | `A` (`BD_C2_V`) | 0.8675 | 0.8500 (17/20) | 0.9000 | 1.0000 | 2 / 1 | 0 / 0 | 43,269 | 8,748 (6,364) | \$0.0355 | 3.70s | — |
| **Native20c (`n=20`)** | **`D_v2_dedup`** | **0.9057 (+0.0382)** | **0.9000 (18/20)** | **0.9033** | **1.0000** | **1 / 1** | **0 / 0** | **32,177 (-25.6%)** | 8,900 (6,397) | **\$0.0275 (-22.5%)** | 3.95s | **1W / 2L / 17T** |

---

## 2. Paired Wins and Losses (`D_v2_dedup` vs `A` across All 77 Questions)

### Corrected / Improved Questions (`3W`, total `+1.1033` row-score gain)
1. **`q222` (`+0.9500`)**: `A` = `is_blank` (`is_blank`) → **`D` = `24.7` (`['gao2025']`, 1.0000)** — Fusion + Packer V2 recovered `gao2025` Table 1 verbatim.
2. **`q468` (`+0.1000`)**: `A` = `1` (`['anthony2020', 'mlperfpower2024', 'gao2025']`) → **`D` = `1` (`['patterson2021', 'anthony2020', 'ebert2024']`)** — recovered missing gold citation `patterson2021`.
3. **`q016` (`+0.0533`)**: `A` = `2` (`['guidi2026', 'li2025b']`) → **`D` = `2` (`['guidi2026', 'li2025b', 'talukder2026']`)** — recovered missing gold citation `talukder2026` (`Cit F1 0.400 → 0.667`).

### Regressed Questions (`4L`, total `-0.3000` row-score loss — **ZERO answer-value regressions!**)
All 4 losses had **100% correct `answer_value`** and **100% gold-citation recall**, differing only by additional corroborating citations surfaced by higher document diversity:
1. **`q438` (`-0.1200`)**: `A` = `0` (`['luccioni2025a']`) → `D` = `0` (`['luccioni2025a', 'iea2025', 'jegham2025', 'gao2025']`).
2. **`q212` (`-0.1000`)**: `A` = `0` (`['gao2025']`) → `D` = `0` (`['gao2025', 'iea2025', 'luccioni2025a']`).
3. **`q454` (`-0.0667`)**: `A` = `1` (`['argerich2026']`) → `D` = `1` (`['argerich2026', 'wattgpu2026']`).
4. **`q301` (`-0.0133`)**: `A` = `0` (`4` refs incl. `morrison2025`) → `D` = `0` (`5` refs incl. `morrison2025`).

*(Key controls verified: `q469` = `1.0000` in both `A` and `D`; `q516` = `1.0000` (`64`, `['greenserv2026']`) in both `A` and `D`; `q220` preserved `amazon2023` in `D`.)*

---

## 3. Residual Failure Attribution for `D_v2_dedup` (`6/77` Answer Misses + `8/77` Partial Citations)

| Category | Count | Questions | Mechanism & Next Action |
|---|---:|---|---|
| **Raster Visual Figure** | 1 | `q511` (`is_blank` vs `0` `patterson2021`) | Requires Stage 14 RAFR-v1 + GAVE V6 (disabled in this packing-isolation run). |
| **Vector Figure Scope Tie** | 1 | `q565` (`2.870` vs `[1.85,2.1]` `xia2024`) | Stage 12 `SCOPED_TIE_2` injects both Fig. 4 (`2.870s`) and Fig. 5 (`1.970s`). |
| **Categorical Serialization** | 2 | `q440` (`...required for cooling`), `q506` (`system-level measurement`) | Exact-match string verbosity (`Cit F1 = 1.000` on both). Target for Stage 17 answer-contract conciseness prompt. |
| **Gold Integer Rounding** | 1 | `q482` (`13.02` vs `13` `shen2024`) | Exact `30000/96/24 = 13.0208` vs rounded gold `13` (`Cit F1 = 1.000`). Do not force integer rounding. |
| **Source Disambiguation** | 1 | `q220` (`4.53` `shehabi2024` vs `3.32` `li2025b`) | Both `amazon2023` (`0.18`) and `li2025b` (`3.14`) present alongside `shehabi2024` (`4.35`). |
| **Citation Over-Citation** | 8 | `q016, q162, q212, q301, q438, q454, q468, q576` | Answer value **100% correct**; `M1` cites corroborating secondary papers alongside primary gold source. Highest-ROI prompt refinement! |

---

## 4. Exact Stage 16 Budget Reconciliation

| Item | Amount (USD) |
|---|---:|
| Authorized Stage 16 Cap | **\$0.585000** |
| Confirmed Stage 16 Spend (`STAGE16_BUDGET_LEDGER.json`, 117/117 completed; 37 Arm A reused from Stage 15) | **\$0.155150** |
| Unresolved Stage 16 Reservations (`0` entries) | **\$0.000000** |
| **Remaining Stage 16 Authorized Budget** | **\$0.429850** |
| Live OpenRouter Usage Pre-Stage-16 → Post-Stage-16 (`live delta`) | \$3.109862 → \$3.262083 (**+\$0.152221**) |
| Live OpenRouter Account Remaining Balance (of \$5.00 credits) | **\$1.737917** |
| Projected 317-Question Kaggle Test Answer Cost (`D_v2_dedup + M1` @ \$0.00120/q) | **~\$0.38** (~**\$0.68** total incl. planner + 25% margin) |
