# `B5+RAFR` Current Failure Causal Report (WP2, 60q Gate 3)

**Date (UTC):** 2026-11-27  
**Cohort Audited:** All 60 completed `B5+RAFR` production responses (`50/60` exact answers, `44/60` perfect `1.0000` scores, `10` answer failures including `4` false abstentions, `6` correct-answer partial/wrong-citation cases).

---

## 1. Taxonomy of the 10 Unresolved Answer Failures (Earliest Verified Causal Mechanism)

| Mechanism Bucket | Count | Questions | Potential Score Headroom (60q) |
|---|---:|---|---:|
| **Retrieval / Packing missing required span** | **4** | `q009`, `q176`, `q189`, `q221` | `+0.0567` (+3.40 pts / 60) |
| **Planner failure (no decomposition → retrieval miss)** | **2** | `q156`, `q451` | `+0.0306` (+1.83 pts / 60) |
| **Operand / Scope binding failure (both spans visible)** | **1** | `q029` | `+0.0147` (+0.88 pts / 60) |
| **Over-strict temporal-qualifier abstention (span visible)** | **1** | `q252` | `+0.0158` (+0.95 pts / 60) |
| **Visual comparative extraction failure (`A1-E0` single-bar)** | **1** | `q410` | `+0.0158` (+0.95 pts / 60) |
| **Precision / rounding ambiguity (exact Table 2 value rejected)** | **1** | `q052` | `+0.0125` (+0.75 pts / 60, non-bug) |

### Per-Question Verified Traces (10 Answer Failures)

1. **`q009` (`0.0500`, pred `123` vs gold `[116.9,121.7]`, refs `patterson2021, jegham2025`):**
   - *Earliest mechanism:* **Retrieval/Packing failure** (`patterson2021:sec7:p13` `1,287 MWh` missing from visible context) + **Operand/Scope binding failure** (`jegham2025:sec10:p14` `377,685 MWh / 35,000 = 10,791 kWh/hh-yr` WAS visible, but M1 bound to `chen2025grid` `1.29 GWh` and `shehabi2024` `10,448 kWh/hh-yr`, producing `123`).
2. **`q029` (`0.1167`, pred `10` vs gold `[16.9,17.6]`, refs `li2025b, amazon2023`):**
   - *Earliest mechanism:* **Operand/Scope binding failure.** Both `li2025b:sec10:p21` (`3.14 L/kWh` U.S. electricity water consumption intensity) and `amazon2023` (`0.18 L/kWh` AWS WUE) were visible (`3.14 / 0.18 = 17.44`). M1 instead selected `talukder2026`'s `"as high as 1.8 L/kWh"` (`1.8 / 0.18 = 10`).
3. **`q052` (`0.2500`, `cit_f1=1.0`, pred `2.907` vs gold `2.9`, ref `luccioni2024`):**
   - *Earliest mechanism:* **Precision / rounding ambiguity.** `luccioni2024:sec6:p7` Table 2 explicitly gives `2.907 kWh` per 1,000 image generations, while prose rounds to `"approximately 2.9 kWh"`. `Score.py`'s `0.1%` tolerance rejects the more precise Table 2 figure (`0.24%` delta). **Do not hack.**
4. **`q156` (`0.1167`, pred `1.52` vs gold `[1.408,1.465]`, refs `strubell2019, patterson2021`):**
   - *Earliest mechanism:* **Planner failure (fallback single verbatim question query, no decomposition)** → **Retrieval failure.** Neither `strubell2019:sec2:p5` (`1.58` global-average PUE) nor `patterson2021:sec22:p46` (`1.58`) was retrieved, so M1 substituted `qiu2021`'s `1.67` (`1.67 / 1.10 = 1.52` vs `1.58 / 1.10 = 1.436`).
5. **`q176` (`0.0500`, pred `estimation of AI energy consumption...` vs gold `transparency and accountability`, ref `ebert2024`):**
   - *Earliest mechanism:* **Retrieval/Packing failure (wrong section of `ebert2024`).** `ebert2024:sec10:p10` was retrieved, missing `ebert2024:sec6:p6:s245` (*"The limited availability of this data significantly reduces transparency and accountability..."*). M1 fell back to an IEA snippet.
6. **`q189` (`0.0500`, False Abstention #1, pred `is_blank` vs gold `1.59`, ref `patterson2021`):**
   - *Earliest mechanism:* **Retrieval/Packing failure (missing Table 1 header).** `patterson2021:sec4:p10:s92` (`1.59`) was visible without `patterson2021:sec3:p8` Table 1's `"Datacenter: US Average"` column header, so M1 saw only a global-average framing and abstained on `"US national"`.
7. **`q221` (`0.0500`, False Abstention #2, pred `is_blank` vs gold `86.8`, refs `luccioni2025c, gao2025`):**
   - *Earliest mechanism:* **Retrieval/Packing failure (missing second-doc table).** `luccioni2025c:sec11:p12` (`BLOOM 520 MWh`) was visible, but `gao2025:sec21:p44` (`BigScience BLOOM 176 July 2022 433.2 MWh`) was absent despite `gao2025` appearing in context via other chunks. M1 abstained rather than subtracting incomparable BLOOMz-7B numbers (`520 - 433.2 = 86.8`).
8. **`q252` (`0.0500`, False Abstention #3, pred `is_blank` vs gold `4`, ref `gao2025`):**
   - *Earliest mechanism:* **Over-strict temporal-qualifier abstention.** `gao2025:sec24:p52` (*"According to one industry expert, the lifetime of a graphics processing unit (GPU) is 4 years."*) was visible and explicitly quoted by M1, which then abstained because the sentence did not repeat `"2024"`.
9. **`q410` (`0.0500`, False Abstention #4, RAFR-enriched, pred `is_blank` vs gold `2007`, ref `wpf2026`):**
   - *Earliest mechanism:* **Visual comparative extraction failure.** RAFR retrieved the exact target chart (`wpf2026` `Raster Figure p2.1`), and `A1-E0` extracted `2007` (`70.0M + 8.0M = 78.0M MWh`), but reported **only 2007** with no cross-year comparison or peak assertion. No text span in `wpf2026` names `2007`, so M1 abstained.
10. **`q451` (`0.0500`, pred `cumulative server level and data center level` vs gold `node and system`, ref `tokenpowerbench2025`):**
    - *Earliest mechanism:* **Planner failure (fallback single verbatim question query, no decomposition)** → **Retrieval failure.** `tokenpowerbench2025:sec1:p1` (*"(ii) a measurement layer that captures GPU-, node-, and system-level power without specialized power meters"*) was completely absent from visible docs.

---

## 2. Audit of the 6 Correct-Answer Partial/Wrong-Citation Cases (`0.75 <= score < 1.0`)

- **`q025` (`0.9000`, `f1=0.6667`, gold `['luccioni2025a']`, pred `['luccioni2025a', 'wu2021b']`):** Over-citation (`B5`'s extra expanded context introduced a secondary PPA mention from `wu2021b`; sole `B5` regression vs `A+RAFR`).
- **`q057` (`0.8000`, `f1=0.0`, gold `['tokenpowerbench2025']`, pred `['husom2024', 'caravaca2025']`):** Retrieval miss on `tokenpowerbench2025`; M1 answered `0` correctly using alternative prompt-vs-output papers.
- **`q086` (`0.8000`, `f1=0.0`, gold `['wpf2026', 'shehabi2024']`, pred `['guidiburden2024', 'gao2025']`):** Both gold refs were visible, but M1 cited equally valid alternative sources (`guidiburden2024`, `gao2025`) supporting the same `0` (`False`) answer.
- **`q138` (`0.8500`, `f1=0.4`, gold `['li2025b', 'shehabi2024', 'bolaoszuiga2026']`, pred `['guidi2026', 'li2025b']`):** Multi-document citation completeness gap (`shehabi2024` and `bolaoszuiga2026` not visible).
- **`q150` (`0.8667`, `f1=0.5`, gold `['jegham2025', 'patterson2021']`, pred `['jegham2025', 'hybridcluster2024']`):** Both gold refs were visible, but M1 cited `hybridcluster2024` (which quotes Patterson's `1,287 MWh` second-hand) instead of primary source `patterson2021`.
- **`q190` (`0.8667`, `f1=0.5`, gold `['zschache2025', 'luccioni2024']`, pred `['zschache2025', 'morrison2025']`):** `luccioni2024` not visible; M1 cited `zschache2025` + `morrison2025`.

---

## 3. Verified Successful Controls
- **`q264` (`1.0000`):** RAFR `Raster Figure p1.1` lifted `0.0500 → 1.0000` identically in `A+RAFR` and `B5+RAFR`.
- **`q293` (`1.0000`):** `B5` protected post-Packer expansion lifted `0.2500 → 1.0000` (`income effect → real income effect`).
- **`q219` (`1.0000`):** Live `Qwen3-VL-Reranker-2B` confirmed `jegham2025::p8::fig2` (`vl_prob=0.397938`).
- **Unknown causes:** `0` (all 10 answer failures and 6 partial citations have verified earliest mechanisms).
