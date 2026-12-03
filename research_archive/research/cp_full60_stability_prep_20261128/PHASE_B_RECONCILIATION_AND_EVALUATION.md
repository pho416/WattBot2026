# Phase B Reconciliation, Candidate Coverage, Grounding, Ambiguity & Ensemble Sensitivity Evaluation

**Paid calls in this resume/audit step:** `0` (`$0.000000000`)  
**GPU visual execution:** **HOLD** (insufficient free VRAM; unchanged single-device Qwen pipeline not runnable)  
**Frozen CP, q057 unresolved reservation (`$0.008842312`), q004 unwaived regression, protected questions, and Stage 19:** Untouched / Not started.

---

## 1. Process Check & Execution Ledger Reconciliation

- **Process status:** Verified via `ps -ef` that [run_phase_b_candidates.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/m1_scn/run_phase_b_candidates.py) is **not running** (no duplicate launched).
- **Why Phase B stopped before `q149`:** [PHASE_B_EXECUTION_LEDGER.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/PHASE_B_EXECUTION_LEDGER.json) already halted cleanly with `"status": "stopped_cap"` (`"next_qid": "q149"`) at `12:03:13 +0700` (~53s prior to the server restart):
  - Prior `q057` unresolved liability ([CP_60Q_WAFER_EXECUTION_LEDGER.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json)): **`$0.008842312`** (untouched, 1 unresolved entry).
  - Phase B settled actual cost (`5/10`: `q009`, `q029`, `q056`, `q086`, `q134`): **`$0.023736644`** (mean `$0.004747329`/call vs `$0.001767`/call proxy estimate due to `4,591`–`8,192` billed output tokens).
  - Total committed (`liability + settled`): **`$0.032578956`** (`$0.037421044` remaining under the `$0.07` cap).
  - Frozen conservative per-request reservation ([PHASE_B_STRUCTURED_M1_MANIFEST.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/PHASE_B_STRUCTURED_M1_MANIFEST.json)): **`$0.041844736`**.
  - Next call (`q149`) check: `$0.032578956 + $0.041844736 = $0.074423692 > $0.07` → **0 remaining requests authorized** under the `$0.07` cap and frozen reservation policy. (`q149`, `q150`, `q156`, `q221`, `q004` remain unexecuted.)
- **Hash & response verification (`5/5` passed):** Archive SHA-256, manifest SHA-256, historical ledger SHA-256, all [FREEZE_SHA256.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/FREEZE_SHA256.json) entries, and all 5 rows in [PHASE_B_RESPONSES.jsonl](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/PHASE_B_RESPONSES.jsonl) match 1-to-1 on canonical/wire SHA-256, provider (`Wafer`), model (`deepseek/deepseek-v4.1-flash-1017`), `response_id`, and exact `usage.cost`.

| Question | Status / Finish | Prompt / Output (Reasoning) Tokens | Actual Cost USD | Phase B Candidates | Ambiguities |
|---|---|---:|---:|---:|---:|
| `q009` | `completed` (`stop`) | `25,991` / `7,805` (`4,585`) | `$0.004838176` | `18` | `7` |
| `q029` | `completed` (`stop`) | `41,661` / `4,591` (`2,767`) | `$0.003795296` | `8` | `7` |
| `q056` | `completed` (`length`, truncated JSON) | `35,910` / `8,192` (`6,640`) | `$0.005388760` | `10` salvaged | `0` (cut off) |
| `q086` | `completed` (`stop`) | `23,818` / `6,687` (`3,824`) | `$0.004200948` | `14` | `7` |
| `q134` | `completed` (`length`, truncated JSON) | `39,374` / `8,192` (`7,373`) | `$0.005513464` | `5` salvaged | `0` (cut off) |
| `q149, q150, q156, q221, q004` | Not dispatched (`stopped_cap`) | — | `$0.000000000` | — | — |

---

## 2. Candidate Coverage, Source-Grounding, Ambiguity & Literal vs Calculation Distinction

- **Source grounding (`55` Phase B candidates across 5 dispatched cases):**
  - `55/55` (`100%`) cite a `source_id` visible in that question's frozen CP `[ref_id=...]` evidence blocks.
  - `39/55` (`70.9%`) match as verbatim whitespace-normalized substrings inside the cited `[ref_id=<source_id>]` block (`q009`: `15/18`, `q029`: `8/8`, `q056`: `2/10`, `q086`: `11/14`, `q134`: `3/5`).
  - `49/55` (`89.1%`) match after PDF/Unicode/ligature/decimal-space/elision normalization (`q009`: `18/18`, `q029`: `8/8`, `q056`: `5/10`, `q086`: `13/14`, `q134`: `5/5`).
  - Remaining `6/55` (`q056[2,3]` math italics `𝛼≈`/`𝑅2 ≈`; `q056[6,7,8]` stripped `[14]` or comma-to-period; `q086[9]` condensed multi-row `han2026` PUEs `1.08`..`1.46`) are verified present in the cited CP blocks (**0 fabricated sources or invented values**).
- **Phase A (`10/10` offline shadow):** `979` total literal numeric candidates (`0` offset mismatches), all roles `unknown`, covering `11/15` annotated diagnostic occurrences (`q009`: `3/3`, `q029`: `3/3`, `q149`: `2/2`, `q150`: `3/3`, `q156`: `0/2`, `q221`: `0/2`).
- **Literal Operand Extraction vs Complete Candidate Calculations:**
  - Neither Phase A nor Phase B performs **complete candidate calculations** (Phase B's prompt forbids computing final answers; Phase A is regex/unit-grouped literal extraction only).
  - **`q009` & `q029` (Phase B complete):** Achieve **complete literal operand coverage** (`q009`: `1.29 GWh`, `1287 MWh` across 4 secondary sources, plus `377,685 MWh` / `35,000` households and competing `wpf2026`/`shehabi2024` denominators, noting `patterson2021` is absent from CP; `q029`: `3.14` & `3.1 L/kWh`, `1.8 L/kWh`, `0.18 L/kWh`, `4.35`/`4.52 L/kWh`, `43.8 L/kWh` withdrawal) with `7` explicit methodological ambiguities each — proving failure is **operand/scope binding & selection**, not missing literal operands, while keeping calculation (`1287/(377685/35000)=119.27`, `3.14/0.18=17.44`) uncomputed.
  - **`q056` & `q134` (Phase B truncated at `8,192` tokens):** Truncated before finishing — `q056` omitted `non_numeric_observations` (`tokenpowerbench2025` missed completely), while `q134` extracted `vanderbauwhede2024` multipliers (`60-70x`, `50-90x`, `60x`, `75x`, `>100x`) but truncated before `luccioni2025c`'s `10x` denominator, leaving **both** literal operand extraction (`1/2` operands) and candidate ratio calculation (`[6,7]`) incomplete.
  - **`q086` (Phase B complete):** Qualitative/heterogeneity evidence & `7` ambiguities extracted cleanly across `guidiburden2024`, `gao2025`, `wpf2026`, etc., though CP's `wpf2026` excerpts omit `1.0 million MWh / 1,000 GWh` while retaining `≥1 GW`.

---

## 3. 59-Question Ensemble & Response-ID Sensitivity

From [STABILITY_59_F1_RESULTS.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json) and [ENSEMBLE_RESPONSE_ID_SENSITIVITY.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/ENSEMBLE_RESPONSE_ID_SENSITIVITY.json) (`59q × 5 = 295` samples: `215` fresh + `80` reused [`38` missing provider `response_id`]; `q057` excluded/unretried):
- **Single-sample equal-question mean:** Accuracy `0.9254`, CitF1 `0.9009`, Official Score `0.9243` (excluding 38 unidentified reused across `257` samples: Accuracy `0.9297`, CitF1 `0.9012`, Official Score `0.9275`).
- **Post-hoc strict-majority ensemble (all `295` vs `257` response-ID-verified):**
  - Accuracy: **`0.9492`** vs **`0.9492`** (`56/59`)
  - Official weighted score: **`0.9429`** vs **`0.9429`** (`0` wins, `0` losses, `59` ties)
  - Citation F1: **`0.9052`** vs **`0.9052`**
  - Changed answer strings: `1` (`q137`: `14.1` → `14`, both valid within `[13.85, 14.41]`, delta `0.0`)
  - No-majority fallback cases: `2` (`q009`, `q137`) → `4` (`q009`, `q137`, `q052`, `q156`; `q052` lost `2.907` 3/5 majority to `2/4` tie; `q156` lost `1.45` 3/5 majority to `2/4` tie — all score deltas `0.0`).
- Machine-readable summary: [PHASE_B_RECONCILIATION_AND_EVALUATION.json](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/cp_full60_stability_prep_20261128/PHASE_B_RECONCILIATION_AND_EVALUATION.json) via [evaluate_phase_b_candidates.py](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/repro/m1_scn/evaluate_phase_b_candidates.py).
