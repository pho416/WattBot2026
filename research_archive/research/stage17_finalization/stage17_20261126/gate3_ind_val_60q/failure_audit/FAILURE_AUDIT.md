# WattBot 2026 — Stage 17 Gate 3 Forensic Failure Audit

## 1. Executive Summary

Stage 17 Gate 3 evaluated the frozen unified experimental pipeline (`D_v2_dedup + RAFR-v1 + Qwen3-VL-Reranker-2B [min_vl_prob=0.0] + A1-E0 + M1 [deepseek-v4.1-flash-1017, reasoning=medium] + deterministic_v2 + --no-contract-v2`, `config_sha256 = 060b937a4e8a72aa51a5e96fb6ab727ee5622d1f0538ad45b1bbe96ff35b0d2a`) on **60 genuinely unexposed questions** (`STAGE17_GATE3_IND_VAL_MANIFEST_V2.json`, `120` API calls = `60` planner + `60` M1, settled spend `$0.078162 / $0.3939`, `0` unresolved reservations).

The official `Score.py` result was **`0.813556`**:
- **Answer Accuracy (`0.75` weight)**: `48 / 60 = 80.00%` (`12` answer failures).
- **Citation F1 (`0.20` weight)**: `0.817778` (Precision `0.816667`, Recall `0.822222`; `5` partial-citation cases among the 48 correct answers).
- **Abstention / NA Accuracy (`0.05` weight)**: `2 / 2 = 100.00%` on truly unanswerable questions (`0` hallucinated answers on NA gold).

### Core Forensic Conclusions

1. **Upstream Evidence Loss Dominates Naive "Reasoning Failure" Impressions (`6/12` answer failures + `3/5` partial citations = `9/17` total)**:
   - Tracing exact `node_fts` chunks through BM25, BM25L, RRF fusion (`limit=16`), Packer V2, C2, and `visible_ref_ids` proves that **6 of the 12 answer failures** never delivered the required gold evidence span to M1:
     - **4 `RETRIEVAL_RANKING` primary failures (`q009, q156, q176, q451`)**: Required gold documents were completely absent from `visible_ref_ids` on `q009` (`patterson2021`), `q156` (`strubell2019`), and `q451` (`tokenpowerbench2025`), while on `q176` the gold sentence (`ebert2024:sec6:p6:s245`, `"The limited availability of this data..."`) lost its referent (`"disclosure of energy consumption"` in `s244`) during sentence chunking and missed lexical top-96 (`BM25 #164+`).
     - **2 `FUSION_SELECTION` primary failures (`q189, q221`)**: `BM25L` ranked the exact gold table/paragraph **`#1` in the entire corpus** on `q221` (`gao2025:sec21:p44:s275`, `433.2 MWh`) and **`#5` / `#10`** on `q189` (`patterson2021:sec3:p8:s73` / `sec4:p10`, `2020 US PUE = 1.59`), yet unweighted RRF with length-penalized `BM25` placed both at **RRF `#20`** — 4 ranks past the per-query `limit=16` cutoff! On `q189`, semicolon sentence-splitting admitted `s91` (`"2018 was 1.58;"`, `RRF #5`) **without** `s92` (`"In 2020, it was 1.59."`, `BM25 #895`), proving M1's abstention was 100% faithful to its severed prompt.
   - Among the **5 partial-citation cases**, **3 (`q057` `RETRIEVAL_RANKING`; `q138, q190` `FUSION_SELECTION`)** lost required gold citations upstream (`bolaoszuiga2026` and `shehabi2024` absent from `visible_ref_ids` on `q138`; `luccioni2024` absent on `q190`; `tokenpowerbench2025` `prefill/decode` spans ranked `#3661–#6221` after 256-token planner truncation on `q057`).

2. **Only 2 of 12 Answer Failures Were Genuine Text-Reasoning / Scope-Binding Errors When Gold Evidence Reached M1 (`q029, q252`), Plus 1 Visual Perception Error (`q410`)**:
   - **`q029` (`SOURCE_BINDING`)**: Both `li2025b` (`RRF #6, #12`) and `amazon2023` (`RRF #4`) reached `visible_ref_ids`, yet M1 bound `talukder2026`'s conditional `"1.8 L/kWh (excluding hydroelectricity)"` instead of `li2025b`'s total U.S. `"3.1/3.14 L/kWh"` (`1.8 / 0.18 = 10` vs `17.2`).
   - **`q252` (`FALSE_ABSTENTION`)**: M1 explicitly quoted `gao2025`'s `"4-year GPU lifetime according to one industry expert"` and over-strictly abstained because `gao2025` did not literally call it `"estimated average GPU lifetime before retirement in AI data centers in 2024"`.
   - **`q410` (`VISUAL_PERCEPTION`)**: RAFR + `Qwen3-VL-Reranker-2B` ranked `wpf2026` Figure 2 **`#1` (`p=0.7635`)** and admitted it, **but `A1-E0` emitted only the `2007` bars in isolation** without stating that `2007` was the peak across 2005–2024 (and summed stacked segments `70M + 8M = 78M` instead of stacked top `~71.3M`), forcing M1 to abstain.

3. **Zero Arithmetic Errors; Two Trivial Deterministic Serialization Defects (`q171, q515`) and One Intra-Paper Precision Mismatch (`q052`)**:
   - **`q171` & `q515` (`OUTPUT_FORMAT`)**: M1 produced the exact semantic answers and exact gold citations (`"100,000"` [`agl2025`] and `"15,14.6"` [`wpf2026`]), losing `2/60` (`+2.50` weighted points) purely because `deterministic_v2` did not strip scalar thousands-commas or bracket bare comma-separated numeric lists.
   - **`q052` (`PRECISION`)**: `luccioni2024:sec6:p7` prints both prose `"(0.06-2.9 kWh)"` and Table 2 mean `"2.907"` in the same paragraph; M1 reported Table 2's exact `2.907`, missing `Score.py`'s `±0.1%` tolerance (`[2.8971, 2.9029]`) by `0.14%`.

4. **Systemic Planner Discovery (`21/60` Live Planner Calls Hit 256-Token Reasoning Truncation)**:
   - `_generate_live_planner_queries` (`submit_pipeline.py:L555`) dispatched `deepseek-v4.1-flash-1017` with `max_tokens=256` without disabling internal reasoning, causing **21/60 (35.0%)** Gate 3 questions (`completion_tokens == 256`) to return empty `content` and fall back to `[question]` (contributing directly to `q451, q057, q138`).

---

## 2. Gate 3 Failure Overview

### 2.1 Official Metrics & Breakdown (`GATE3_OFFICIAL_SUMMARY.json`)

| Metric | Value | Notes |
|---|---|---|
| Cohort Size | `60` | Blind stratified sample (`STAGE17_GATE3_IND_VAL_MANIFEST_V2.json`) |
| Official Weighted Score | **`0.813556`** | `0.75 * 0.800000 + 0.20 * 0.817778 + 0.05 * 1.000000` |
| Answer Accuracy (`val_ok`) | `48 / 60` (`80.00%`) | `12` incorrect answers |
| Citation Precision / Recall / F1 | `0.816667` / `0.822222` / `0.817778` | `5` partial-citation cases among `val_ok=1` rows |
| NA Accuracy (`is_NA=1` subset) | `2 / 2` (`100.00%`) | Zero false answers on unanswerable questions |
| Total Settled API Cost | `$0.078162` | `60` planner (`$0.002975`) + `60` M1 (`$0.075187`); `0` unresolved |
| RAFR Visual Outcomes (`60q`) | `15` triggered, `5` enriched, `10` fallback | Enriched: `q057, q104, q264, q410, q515` (`3/5` `val_ok=1`, `q515` format-only, `q410` perception) |

### 2.2 Summary Table of All 17 Audited Questions

| QID | Group | Gold `answer_value` | Pred `answer_value` | Gold `ref_id` | Pred `ref_id` | State A / B / C | Primary Root Cause | Contributing Causes |
|---|---|---|---|---|---|---|---|---|
| `q009` | Ans Fail | `[116.9,121.7]` | `[117,129]` | `['patterson2021','jegham2025']` | `['chen2025grid','wpf2026']` | A:Yes / B:No / C:No | `RETRIEVAL_RANKING` | `FUSION_SELECTION`, `OPERAND_BINDING` |
| `q029` | Ans Fail | `[16.9,17.6]` | `10` | `['li2025b','amazon2023']` | `['talukder2026','amazon2023']` | A:Yes / B:Yes / C:Yes* | `SOURCE_BINDING` | `OPERAND_BINDING` |
| `q052` | Ans Fail | `2.9` | `2.907` | `['luccioni2024']` | `['luccioni2024']` | A:Yes / B:Yes / C:Yes | `PRECISION` | `SOURCE_BINDING` |
| `q156` | Ans Fail | `[1.408,1.465]` | `1.52` | `['strubell2019','patterson2021']` | `['qiu2021','patterson2021']` | A:Yes / B:Part / C:Part | `RETRIEVAL_RANKING` | `FUSION_SELECTION`, `SOURCE_BINDING` |
| `q171` | Ans Fail | `100000` | `100,000` | `['agl2025']` | `['agl2025']` | A:Yes / B:Yes / C:Yes | `OUTPUT_FORMAT` | — |
| `q176` | Ans Fail | `transparency and accountability` | `the ability to estimate AI energy...` | `['ebert2024']` | `['iea2025']` | A:Yes / B:No / C:Likely No* | `RETRIEVAL_RANKING` | `FUSION_SELECTION`, `SOURCE_BINDING` |
| `q189` | Ans Fail | `1.59` | `is_blank` | `['patterson2021']` | `is_blank` | A:Yes / B:Dropped@Fusion / C:No | `FUSION_SELECTION` | `C2_RECOVERY_FAILURE`, `FALSE_ABSTENTION` |
| `q221` | Ans Fail | `86.8` | `468.314` | `['luccioni2025c','gao2025']` | `['luccioni2025c','luccioni2024']` | A:Yes / B:Dropped@Fusion / C:Part | `FUSION_SELECTION` | `C2_RECOVERY_FAILURE`, `SOURCE_BINDING`, `OPERAND_BINDING` |
| `q252` | Ans Fail | `4` | `is_blank` | `['gao2025']` | `is_blank` | A:Yes / B:Yes / C:Yes | `FALSE_ABSTENTION` | `REASONING` |
| `q410` | Ans Fail | `2007` | `is_blank` | `['wpf2026']` | `is_blank` | A:Image / B:Yes / C:Incomplete | `VISUAL_PERCEPTION` | `FALSE_ABSTENTION` |
| `q451` | Ans Fail | `node and system` | `data center level and cumulative server level` | `['tokenpowerbench2025']` | `['ebert2024']` | A:Yes / B:No / C:No | `RETRIEVAL_RANKING` | `FUSION_SELECTION`, `SOURCE_BINDING` |
| `q515` | Ans Fail | `(15,14.6)` | `15,14.6` | `['wpf2026']` | `['wpf2026']` | A:Yes / B:Yes / C:Yes | `OUTPUT_FORMAT` | — |
| `q057` | Part Cit (`0.00`) | `0` | `0` | `['tokenpowerbench2025']` | `['husom2024','caravaca2025']` | A:Yes / B:No(lex) / C:Part* | `RETRIEVAL_RANKING` | `CITATION_ATTRIBUTION` |
| `q086` | Part Cit (`0.00`) | `0` | `0` | `['wpf2026','shehabi2024']` | `['guidiburden2024','gao2025']` | A:Yes / B:Yes / C:Yes | `CITATION_ATTRIBUTION` | `RETRIEVAL_RANKING` |
| `q138` | Part Cit (`0.40`) | `electricity generation` | `electricity generation` | `['li2025b','shehabi2024','bolaoszuiga2026']` | `['guidi2026','li2025b']` | A:Yes / B:1/3 docs / C:1/3 docs | `FUSION_SELECTION` | `CITATION_ATTRIBUTION` |
| `q150` | Part Cit (`0.67`) | `[304,360]` | `[304,360]` | `['jegham2025','patterson2021']` | `['jegham2025','hybridcluster2024','li2025b','patterson2021']` | A:Yes / B:Yes / C:Yes | `CITATION_ATTRIBUTION` | `RETRIEVAL_RANKING` |
| `q190` | Part Cit (`0.50`) | `CodeCarbon` | `CodeCarbon` | `['zschache2025','luccioni2024']` | `['zschache2025','morrison2025']` | A:Yes / B:1/2 docs / C:1/2 docs | `FUSION_SELECTION` | `CITATION_ATTRIBUTION` |

*\*See `AUDIT_GAPS.md` Section 3 for the exact observability boundary on unpersisted `D_P` dense spans.*

---

## 3. Per-Question Forensic Diagnosis

### 3.1 Answer Failures (`12` Cases)

#### `q009` — GPT-3 Training Electricity in U.S. Household-Years
- **Question**: *"Training GPT-3 consumes how many U.S. household-years of electricity?"* (`unit="household-years"`, Gold `[116.9,121.7]`, `['patterson2021', 'jegham2025']`).
- **Execution Path**:
  - **Planner**: 3 queries (`comp_tok=160`): `['GPT-3 training electricity consumption household-years', 'GPT-3 energy use U.S. households', 'training GPT-3 electricity usage']`.
  - **Lexical Retrieval & Fusion**: `patterson2021:sec7:p13` (`"energy consumption is 1287 MWh"`) ranked `BM25=#470` (outside top-96) and `BM25L=#58` -> **RRF `#79`** (cut at `limit=16`). `jegham2025:sec10:p14` (`"35,000 U.S. residential households (377,685 MWh)"`) ranked `BM25=#2492, BM25L=#100` -> missed top-96 completely (`jegham2025` entered `fused_top16` only via abstract/intro nodes `sec1:p1:s15` and `sec2:p2:s44`, which lack `377,685 MWh`). Meanwhile, secondary citer `chen2025grid:sec6:p8:s162` (`"training GPT-3 is estimated to have consumed 1.29 GWh"`) ranked **`BM25=#1, BM25L=#1 -> RRF=#1`**.
  - **Packing / C2 / RAFR**: `visible_ref_ids` (`21` docs) omitted `patterson2021` completely; C2 skipped (`patterson2021` not visible, `unit="household-years"` unmatched); RAFR not triggered (`low_text_already_resolved`).
  - **State A / B / C**: State A = PRESENT; State B = OMITTED (`patterson2021` and `jegham2025:sec10:p14` lost before packing); State C = MISSING.
  - **M1 & Serialization**: M1 combined `chen2025grid` (`1.29 GWh = 1,290,000 kWh`) with `wpf2026:sec2:p8` (`"single-family homes use between 10,000 and 11,000 kWh per year"`), outputting `"[117,129]"` (`['chen2025grid', 'wpf2026']`), which fails `Score.py` `compare_lists` (`129 > 121.7`).
- **Diagnosis**: Primary = **`RETRIEVAL_RANKING`**; Contributing = `FUSION_SELECTION`, `OPERAND_BINDING` (Confidence: **High**).

#### `q029` — Off-Site U.S. Electricity Water vs. On-Site AWS WUE Ratio
- **Question**: *"Using the reported per-kWh water consumed generating U.S. electricity and the water-use effectiveness Amazon reports for AWS data centers, how many times more water does the electricity consume off-site than the data center uses on-site?"* (`unit="multiplier"`, Gold `[16.9,17.6]`, `['li2025b', 'amazon2023']`).
- **Execution Path**:
  - **Planner**: 3 queries (`comp_tok=207`).
  - **Lexical Retrieval & Fusion**: Both gold documents reached `fused_top16`: `li2025b:sec10:p21:s361` (`"electricity water consumption intensity factor 3.14 L/kWh [8]"`, `RRF=#6`), `li2025b:sec10:p21` (`RRF=#12`), and `amazon2023:sec42:p92:s1206` (`"0.18 L/kWh"`, `RRF=#4`). Notably, sentence splitting on `"U.S."` severed `"U.S."` into `s360` (`"...we use the U.S."`) and `s105` (`"For electricity generation, the U.S."`), leaving `s361` and `s106` starting at `"average..."` / `"national average..."`. Competing `talukder2026:sec2:p2` (`"Excluding hydroelectricity... national average water consumption by electricity power plants in the U.S. is as high as 1.8 L/kWh [20]"`) entered via `s45` (`RRF=#11`) + dense `D_P`.
  - **Packing / C2 / RAFR**: Both `amazon2023` and `li2025b` in `visible_ref_ids` (`16` docs); C2 skipped (`multiplier`); RAFR triggered (`True`), `0` compatible figure candidates -> fallback.
  - **State A / B / C**: State A = PRESENT; State B = SELECTED; State C = PRESENT (both gold docs visible; see `AUDIT_GAPS.md` on `s361` vs `p21`).
  - **M1 & Serialization**: M1 bound `talukder2026`'s explicitly hydro-excluded `1.8 L/kWh` instead of `li2025b`'s total U.S. `3.1`/`3.14 L/kWh`, computing `1.8 / 0.18 = 10` (`['talukder2026', 'amazon2023']`, `cit_f1=0.5`).
- **Diagnosis**: Primary = **`SOURCE_BINDING`**; Contributing = `OPERAND_BINDING` (Confidence: **Medium-High**).

#### `q052` — Image Generation Energy at Top of Task Range
- **Question**: *"What is the average energy consumption, in kWh per 1,000 inferences, at the very top of the range reported across tasks, which is reached by image generation?"* (`unit="kWh"`, Gold `2.9`, `['luccioni2024']`).
- **Execution Path**:
  - **Planner / Retrieval / Fusion / Packing**: 3 queries (`comp_tok=150`); `luccioni2024:sec6:p7` ranked `RRF=#3` and `s116` ranked `RRF=#2`; `luccioni2024` in `visible_ref_ids`.
  - **State A / B / C**: PRESENT at all stages. Inside the **exact same paragraph `luccioni2024:sec6:p7`**, prose `s116` states `"(0.06-2.9 kWh for 1,000 inferences)"` while Table 2 (`s119`) gives the unrounded task mean `"image generation 2.907"` (std `3.31`).
  - **M1 & Serialization**: M1 extracted Table 2's exact mean `"2.907"` (`cit_f1=1.0`). `Score.py` `math.isclose(2.9, 2.907, rel_tol=1e-3, abs_tol=1e-3)` evaluates `|2.907 - 2.9| = 0.007 > 0.0029` (`0.241%` relative error > `0.1%` tolerance) -> `val_ok=False`.
- **Diagnosis**: Primary = **`PRECISION`**; Contributing = `SOURCE_BINDING` (Confidence: **High**).

#### `q156` — Global-Average Training Emissions PUE vs. Measured GPT-3 Facility PUE
- **Question**: *"One estimate of language model training emissions applies a global-average data center overhead multiplier, while a later measurement reports the actual multiplier for the facility where GPT-3 was trained. How many times larger is the global-average figure than the measured one?"* (`unit="multiplier"`, Gold `[1.408,1.465]`, `['strubell2019', 'patterson2021']`).
- **Execution Path**:
  - **Planner**: Emitted **only 1 literal query** (`comp_tok=52`), failing to decompose Strubell 2019's global-average PUE vs GPT-3's facility PUE.
  - **Retrieval / Fusion / Packing**: `patterson2021:sec18:p39` (`"PUE for the datacenter where GPT-3 ran was 1.10"`) made `RRF=#16` and `visible_ref_ids`, whereas `strubell2019:sec2:p5:s46` (`"PUE coefficient of 1.58, the 2018 global average"`) ranked `BM25=#23, BM25L=#683 -> RRF=#47` (cut at `limit=16`). **`strubell2019` is completely absent from `visible_ref_ids` (`14` docs)**!
  - **State A / B / C**: State A = PRESENT; State B & C = MISSING `strubell2019` (`1.58`), PRESENT `patterson2021` (`1.10`) + distractor `qiu2021:sec13:p14` (`"averaged PUE ratio of 1.67"` for federated learning).
  - **M1 & Serialization**: M1 substituted `qiu2021`'s `1.67`, computing `1.67 / 1.10 = 1.52` (`['qiu2021', 'patterson2021']`, `cit_f1=0.5`).
- **Diagnosis**: Primary = **`RETRIEVAL_RANKING`**; Contributing = `FUSION_SELECTION`, `SOURCE_BINDING` (Confidence: **High**).

#### `q171` — Great Lakes Daily Water Withdrawal Registration Threshold
- **Question**: *"Above what daily withdrawal capacity, in gallons per day, must a water user register with the state in every Great Lakes state?"* (`unit="gallons per day"`, Gold `100000`, `['agl2025']`).
- **Execution Path**:
  - **Planner / Retrieval / Fusion / Packing**: Planner truncated at `256` tokens -> 1 literal query, which still ranked `agl2025:sec12:p24:s224` (`"100,000 gallons per day or more"`) **`RRF=#1`**. State A/B/C = PRESENT.
  - **M1 Raw Output**: `{"answer_value": "100,000", "ref_id": ["agl2025"], ...}` (`cit_f1=1.0`).
  - **Parser & Scorer Defect**: `parse_native_answer(..., deterministic_v2=True)` (`stage15_runner.py:L307-L322`) kept the thousands-separator comma in `"100,000"`. In `Score.py` (`L348-L364`), `float("100,000")` raises `ValueError`, and `strip_unit_echo` calls `canon_text("100,000") -> "100 000"`, which fails both `float("100 000")` and `"100000" == "100 000"`.
- **Diagnosis**: Primary = **`OUTPUT_FORMAT`**; Contributing = None (Confidence: **High**).

#### `q176` — What Limited Energy-Reporting Data Weakens in AI Regulation Analysis
- **Question**: *"What does limited availability of energy-reporting data weaken, in an analysis of AI regulation?"* (`unit="is_blank"`, Gold `transparency and accountability`, `['ebert2024']`).
- **Execution Path**:
  - **Planner**: 3 queries (`comp_tok=168`).
  - **Lexical Retrieval & Fusion**: In `ebert2024:sec6:p6`, sentence splitting separated `s244` (`"Where the Act does mandate the disclosure of energy consumption..."`) from `s245` (`"The limited availability of this data significantly reduces transparency and accountability, theryby weakening the potential for public oversight and market responses."`). Deprived of `"energy"` and `"AI Act"`, `s245` ranked `BM25=#193/#164/#16043` (outside top-96 on all 3 queries), and paragraph `ebert2024:sec6:p6` ranked `BM25L=#33 -> RRF=#82` (cut at `limit=16`), while 17 other `ebert2024` sentences (e.g., `s250` on water reporting at `RRF=#10`) entered `visible_ref_ids`. C2 was disabled (`unit="is_blank"`).
  - **State A / B / C**: State A = PRESENT; State B = OMITTED lexically; State C = LIKELY MISSING `s245` (dense `D_P` unpersisted; `iea2025:sec44:p61:s844` present).
  - **M1 & Serialization**: M1 answered from `iea2025:sec44:p61:s844` (`"the ability to estimate AI energy consumption and make informed energy-efficiency choices"`, `['iea2025']`).
- **Diagnosis**: Primary = **`RETRIEVAL_RANKING`**; Contributing = `FUSION_SELECTION`, `SOURCE_BINDING` (Confidence: **Medium-High**).

#### `q189` — U.S. National Datacenter Average PUE in 2020
- **Question**: *"What was the US national datacenter average Power Usage Effectiveness (PUE) in 2020?"* (`unit="PUE"`, Gold `1.59`, `['patterson2021']`).
- **Execution Path**:
  - **Planner**: 3 queries (`comp_tok=168`).
  - **Lexical Retrieval & Fusion**: `patterson2021` states this fact in `sec4:p10` (`"The US national datacenter average in 2018 was 1.58, which is the value [Str19] used; In 2020, it was 1.59."`) and Table 1 `sec3:p8:s73` (`"Datacenter US Average ... Datacenter PUE (Latest quarter 2020) 1.59"`). Semicolon splitting severed `sec4:p10` into `s91` (`"2018 was 1.58;"` -> **`RRF=#5`, selected!**) and anaphoric `s92` (`"In 2020, it was 1.59 ."` -> `BM25=#895`, missed!). Meanwhile, `sec3:p8:s73` ranked **`BM25L=#5, BM25=#69 -> RRF=#20`**, `sec3:p8` ranked `BM25L=#8 -> RRF=#67`, and `sec4:p10` ranked `BM25L=#10 -> RRF=#72` — **all dropped at `limit=16`**!
  - **C2**: Failed to recover `patterson2021` because `"PUE"` is absent from `UNIT_RE` in `wattbot/stage10a_evidence_recovery.py:L19`.
  - **State A / B / C**: State A = PRESENT; State B = DROPPED AT FUSION (`RRF #20 > 16`); State C = **100% VERIFIED MISSING** (M1 saw `s91`'s `1.58` for 2018 US and `bakhtiarifard2022:sec7:p8:s264`'s `"2020 global average ... 1.59"`, abstaining cleanly as `is_blank`).
- **Diagnosis**: Primary = **`FUSION_SELECTION`**; Contributing = `C2_RECOVERY_FAILURE`, `FALSE_ABSTENTION` (Confidence: **High**).

#### `q221` — Disagreement on BLOOM Pre-Training Energy Across Two Documents
- **Question**: *"Two documents report the pre-training energy of the BLOOM model and their figures disagree. By how many megawatt-hours do they differ?"* (`unit="MWh"`, Gold `86.8` = `520 - 433.2`, `['luccioni2025c', 'gao2025']`).
- **Execution Path**:
  - **Planner**: 3 queries (`comp_tok=142`).
  - **Lexical Retrieval & Fusion**: `luccioni2025c:sec11:p12:s505` (`BLOOM 520 MWh`) ranked `RRF=#2` and entered. **`gao2025:sec21:p44:s275` (`BigScience BLOOM 176 July 2022 433.2 [MWh]`) ranked `BM25L=#1` in the entire corpus on Query 2 and `BM25L=#5` on Queries 0–1**, but `BM25=#72/#148/#206` pushed its RRF rank to **`#20`** (dropped at `limit=16`!). `gao2025` entered `visible_ref_ids` only via generic prose/TOC sentences (`p13, p16, p40, p99`).
  - **C2 & RAFR**: C2 scanned only `visible_pages` (missing `gao2025` table page `p44`); RAFR ran live `A1-E0` on 3 `fu2024` `Bloom-7b1` carbon charts and properly rejected all 3 at admission (`byte_identical_fallback=True`).
  - **State A / B / C**: State A = PRESENT; State B = DROPPED AT FUSION (`RRF #20`); State C = MISSING `433.2 MWh` (`luccioni2024:sec12:p18` Table 5 `BLOOMz-7B` `51,686 kWh` present).
  - **M1 & Serialization**: M1 bound `luccioni2024`'s 7B variant `BLOOMz-7B` (`51.686 MWh`) against `luccioni2025c`'s 176B `BLOOM` (`520 MWh`), computing `520 - 51.686 = 468.314` (`cit_f1=0.5`).
- **Diagnosis**: Primary = **`FUSION_SELECTION`**; Contributing = `C2_RECOVERY_FAILURE`, `SOURCE_BINDING`, `OPERAND_BINDING` (Confidence: **High**).

#### `q252` — Estimated Average GPU Lifetime in AI Data Centers
- **Question**: *"What was the estimated average GPU lifetime (in years) before retirement in AI data centers in 2024?"* (`unit="years"`, Gold `4`, `['gao2025']`).
- **Execution Path**:
  - **Planner / Retrieval / Fusion / Packing**: 3 queries (`comp_tok=112`); `gao2025:sec24:p52` (`RRF=#2`) and `s318` (`RRF=#4`: `"According to one industry expert, the lifetime of a graphics processing unit (GPU) is 4 years."`) packed into prompt. RAFR tested 3 `iea2025` figures (empty observations -> clean fallback).
  - **State A / B / C**: **100% VERIFIED PRESENT AT ALL STAGES**.
  - **M1 Raw Response**: `"The context mentions a 4-year GPU lifetime according to one industry expert and a theoretical lifespan of about five years, but neither is an estimated average GPU lifetime before retirement in AI data centers in 2024..."` -> `is_blank`. M1 demanded literal attestation of `"average"`, `"before retirement"`, and `"in 2024"` against a 2025 Cohort paraphrase of `gao2025`.
- **Diagnosis**: Primary = **`FALSE_ABSTENTION`**; Contributing = `REASONING` (Confidence: **High**).

#### `q410` — Peak Year of Wisconsin Utility Annual Electricity Sales (`Figure=1`)
- **Question**: *"Across the years for which Wisconsin utilities have reported to the state, which year had the highest total annual electricity sales?"* (`unit="year"`, Gold `2007`, `['wpf2026']`).
- **Execution Path**:
  - **Planner / Retrieval / RAFR / VL-Reranker**: 3 queries (`comp_tok=131`); `wpf2026` prose ranked `#1`. RAFR triggered (`True`), `Qwen3-VL-Reranker-2B` ranked `wpf2026::p2::xref4` (`Raster Figure p2.1`, Figure 2) **`#1` (`p=0.763484`)**.
  - **A1-E0 Visual Perception & Admission**: Live `A1-E0` (`3c42dc297fc910105a4b2b74.json`) inspected `ee10e5e1...png` (stacked bar chart 2005–2024 where 2007 is visually tallest at `~71.3M MWh` total) and passed all 4 admission layers (`status="enriched"`). **However**, `A1-E0` emitted **only `x="2007"` observations** (`Investor Owned Utilities = 70.0M`, `Municipal Utilities = 8.0M`, misreading stacked top `~71M` as `78.0M` sum) with **zero other years and zero comparative relation stating `2007` was the maximum across 2005–2024**!
  - **State A / B / C**: State A = PRESENT IN IMAGE; State B = ADMITTED; State C = INCOMPLETE COMPARATIVE EXTRACTION.
  - **M1 Raw Response**: `"The visual evidence only gives 2007 values, not a maximum across reported years, so no supported year value in the requested unit can be determined"` -> `is_blank`.
- **Diagnosis**: Primary = **`VISUAL_PERCEPTION`**; Contributing = `FALSE_ABSTENTION` (Confidence: **High**).

#### `q451` — Two Additional Power-Measurement Levels Beyond GPU
- **Question**: *"Besides the GPU itself, at which two additional levels does a power-measurement layer capture consumption, so that figures are not accelerator-only?"* (`unit="is_blank"`, Gold `node and system`, `['tokenpowerbench2025']`).
- **Execution Path**:
  - **Planner**: Truncated at `completion_tokens=256` -> 1 literal query (`"...accelerator-only?"`).
  - **Retrieval / Fusion / Packing**: `tokenpowerbench2025:sec1:p1:s4` (`"captures GPU-, node-, and system-level power"`) ranked `BM25=#692, BM25L=#1508` (missed top-96); `sec2:p2` ranked `BM25L=#41 -> RRF=#81` (cut at `limit=16`). **`tokenpowerbench2025` is completely absent from `visible_ref_ids` (`15` docs)**! Meanwhile, `ebert2024:sec7:p7` (`"(1) the data center level, (2) the cumulative server level, (3) the GPU-Level"`) ranked `BM25L=#6 -> RRF=#12` and entered the prompt.
  - **State A / B / C**: State A = PRESENT; State B & C = MISSING `tokenpowerbench2025`.
  - **M1 & Serialization**: M1 extracted `"data center level and cumulative server level"` (`['ebert2024']`).
- **Diagnosis**: Primary = **`RETRIEVAL_RANKING`**; Contributing = `FUSION_SELECTION`, `SOURCE_BINDING` (Confidence: **High**).

#### `q515` — Wisconsin Peak Electricity Demand in 2006 and 2024
- **Question**: *"Wisconsin utilities' peak electricity demand fell from its 2006 high to 2024, yet utilities project a rise to 17.1 GW within five years. What are the 2006 and 2024 values, in GW?"* (`unit="GW"`, Gold `(15,14.6)`, `['wpf2026']`).
- **Execution Path**:
  - **Planner / Retrieval / Fusion / Packing**: 1 literal query (`comp_tok=52`); `wpf2026:sec3:p12:s55` (`"high of 15 gigawatts in 2006 to 14.6 gigawatts in 2024"`) ranked **`RRF=#1`**. State A/B/C = PRESENT. (RAFR also admitted `Raster Figure p3.1` revenue chart, whose `A1-E0` relation explicitly stated `"not electricity demand in GW"`; M1 ignored it cleanly.)
  - **M1 Raw Output**: `{"answer_value": "15,14.6", "ref_id": ["wpf2026"], ...}` (`cit_f1=1.0`).
  - **Parser & Scorer Defect**: Bare `"15,14.6"` lacks brackets/parentheses; `Score.py` `parse_listish("15,14.6")` returns `None` -> `val_ok=False` against `sol_kind == "list"` (`"(15,14.6)"`).
- **Diagnosis**: Primary = **`OUTPUT_FORMAT`**; Contributing = None (Confidence: **High**).

---

### 3.2 Partial-Citation Cases (`5` Cases, All `val_ok = 1.0`)

- **`q057` (`cit_f1=0.0`, Gold `['tokenpowerbench2025']`, Pred `['husom2024', 'caravaca2025']`)**: 256-token planner truncation left 1 literal query without `"prefill"`/`"decode"`; `tokenpowerbench2025`'s `prefill/decode` nodes (`sec1:p1:s4` `BM25=#6221`, `sec2:p2` `BM25=#3661`) missed lexical top-96 (`tokenpowerbench2025` entered lexically only via `LongBench` `s188` at `RRF=#14`). M1 derived `False` from `husom2024` and `caravaca2025`, which genuinely contrast prompt vs output token energy. Primary: **`RETRIEVAL_RANKING`**; Contributing: `CITATION_ATTRIBUTION`.
- **`q086` (`cit_f1=0.0`, Gold `['wpf2026', 'shehabi2024']`, Pred `['guidiburden2024', 'gao2025']`)**: All 4 docs in `visible_ref_ids` (though `wpf2026:sec3:p12` `"1,000 GWh"` ranked `BM25L=#59`, outside `limit=16`). M1 cited `guidiburden2024:sec6:p7` (`"0.04 to 325 MW"`) and `gao2025:sec12:p25:s148` (`"100 to 1000 MW"`), which directly prove wide power variance in single sentences; gold citation list omitted these valid corpus proofs. Primary: **`CITATION_ATTRIBUTION`**; Contributing: `RETRIEVAL_RANKING`.
- **`q138` (`cit_f1=0.40`, Gold `['li2025b', 'shehabi2024', 'bolaoszuiga2026']`, Pred `['guidi2026', 'li2025b']`)**: 256-token planner truncation -> 1 query; `bolaoszuiga2026:sec10:p10` (`RRF=#27`) and `shehabi2024:sec41:p167` (`RRF=#99`) were cut at `limit=16` and **absent from `visible_ref_ids`**, while `guidi2026` (`Scope 1 cooling vs Scope 2 electricity water`) entered at top RRF and was co-cited alongside `li2025b`. Primary: **`FUSION_SELECTION`**; Contributing: `CITATION_ATTRIBUTION`.
- **`q150` (`cit_f1=0.6667`, Gold `['jegham2025', 'patterson2021']`, Pred `['jegham2025', 'hybridcluster2024', 'li2025b', 'patterson2021']`)**: Both gold docs recalled (`R=1.00`), but `hybridcluster2024:sec2:p2:s50` (`RRF=#9`) and `li2025b:sec5:p16:s142` (`in fused_top16`) both explicitly repeat `"training GPT-3 required 1,287 MWh"`, and M1 cited all 3 papers mentioning `1,287 MWh` (`P=0.50`). Primary: **`CITATION_ATTRIBUTION`**; Contributing: `RETRIEVAL_RANKING`.
- **`q190` (`cit_f1=0.50`, Gold `['zschache2025', 'luccioni2024']`, Pred `['zschache2025', 'morrison2025']`)**: `luccioni2024:sec5:p6` (`"Code Carbon"` two words, `BM25L=#71 -> RRF=#97`) missed `limit=16` and was **absent from `visible_ref_ids`**, while `morrison2025:sec5:p5:s118` (`RRF=#4`, `"measure cumulative energy consumption using CodeCarbon"`) genuinely states the exact same inference-measurement fact and was co-cited alongside `zschache2025` (`RRF=#1`). Primary: **`FUSION_SELECTION`**; Contributing: `CITATION_ATTRIBUTION`.

---

## 4. Evidence Propagation Analysis

Tracing all 17 cases across the pipeline reveals **three concrete structural propagation bottlenecks** upstream of M1:

1. **Sentence-vs-Paragraph/Table Asymmetry in Unweighted RRF (`limit=16`)**:
   - `node_fts` indexes every document simultaneously as multi-sentence `paragraph` nodes (`pK`) and single-sentence `sentence` nodes (`sM`). Standard `FTS5_bm25_reimpl` (`b=0.75`) penalizes long paragraphs and tables, pushing them to ranks `#69–#1200+`, whereas `BM25L_default` ranks those exact tables/paragraphs `#1–#10` (`gao2025:sec21:p44:s275` at `BM25L #1` on `q221`; `patterson2021:sec3:p8:s73` at `BM25L #5` and `sec4:p10` at `BM25L #10` on `q189`).
   - When `make_fusion_search` (`repro/stage13/lexical_e2e.py`) sums `1/(60 + r_bm25) + 1/(60 + r_bm25l)` and truncates per query at `limit=16`, any short 1-sentence fragment ranking `#15` in both scorers (`2 / 75 = 0.0267`) **outvotes** `#1` in `BM25L` + `#72` in `BM25` (`1/61 + 1/132 = 0.0240 -> RRF #20`)! Thus `BM25L`'s top table/paragraph rescues are discarded **before Packer V2 (`supplemental_byte_budget=20,000`) ever sees them**.

2. **Anaphoric & Abbreviation Sentence-Splitting Cleavage**:
   - Sentence segmentation split critical evidence across adjacent `:sM` / `:sM+1` nodes at semicolons (`patterson2021:sec4:p10:s91/s92` `"2018 was 1.58; | In 2020, it was 1.59."` on `q189`), abbreviations (`li2025b:sec10:p21:s360/s361` and `sec4:p15:s105/s106` `"the U.S. | average..."` on `q029`), and demonstrative pronouns (`ebert2024:sec6:p6:s244/s245` `"disclosure of energy consumption... | The limited availability of this data..."` on `q176`).

3. **Planner `max_tokens=256` Reasoning Truncation + Narrow Stage 10A C2 Scope**:
   - `21/60` live planner calls hit `completion_tokens=256` and collapsed to `[question]` (`q451, q057, q138, q171`), eliminating semantic query expansion (`"prefill decode"`, `"node system level"`).
   - Stage 10A C2 (`wattbot/stage10a_evidence_recovery.py`) intentionally restricts recovery to already-visible documents, already-visible `D_P` physical pages (except GPU-count queries), and explicit `UNIT_RE` tokens (excluding `PUE`, `multiplier`, `household-years`, and `is_blank`), so C2 could not recover `q009, q156, q176, q189, q221, q451`.
   - **Safe Dense Deduplication (`safe_dedupe_serialized_body`) caused ZERO evidence loss** across all 60 questions (strictly removing exact normalized same-`ref_id` duplicates, saving `0–73.6 KB` per prompt).

---

## 5. Retrieval Versus Reasoning Attribution

| Evidence State at Final M1 Prompt (State C) | Answer Failures (`n=12`) | Partial Citations (`n=5`) | Interpretation |
|---|---|---|---|
| **Required gold doc(s) or span missing / incomplete in prompt** | **`7`** (`q009, q156, q176*, q189, q221, q410, q451`) | **`3`** (`q057*, q138, q190`) | **Upstream pipeline failures** (`4` `RETRIEVAL_RANKING`, `2` `FUSION_SELECTION`, `1` `VISUAL_PERCEPTION` on answers; `1` `RETRIEVAL_RANKING`, `2` `FUSION_SELECTION` on citations). M1 either abstained faithfully (`q189, q410`) or bound the closest available distractor in context (`q009, q156, q176, q221, q451`). |
| **Required gold evidence present in prompt, M1 erred in binding/abstention/citation** | **`2`** (`q029, q252`) | **`2`** (`q086, q150`) | **Genuine model-level decisions**: `q029` (`SOURCE_BINDING` hydro-excluded WUE), `q252` (`FALSE_ABSTENTION` over expert-estimate phrasing), `q086` & `q150` (`CITATION_ATTRIBUTION`). |
| **Required gold evidence present & M1 semantically exact (post-M1 / precision)** | **`3`** (`q052, q171, q515`) | **`0`** | **`2` `OUTPUT_FORMAT`** (`q171, q515` parser gaps) + **`1` `PRECISION`** (`q052` Table 2 `2.907` vs prose `2.9`). |

---

## 6. Numerical Reasoning Analysis (`q009, q029, q156, q221, q052`)

Across all 60 Gate 3 questions — including all 5 audited numerical failures below — **M1 committed zero arithmetic calculation errors (`0` `ARITHMETIC`)**. Every numerical discrepancy arose from upstream missing operands (`q009, q156, q221`), conditional source binding (`q029`), or source-table vs prose rounding (`q052`).

### `q009` — Gold vs. Executed Calculation
```text
Source:                 Gold: patterson2021 + jegham2025 | Executed: chen2025grid + wpf2026
Entity:                 GPT-3 (training) vs. U.S. residential household
Metric:                 Total training electricity / annual household electricity consumption
Experimental condition: Gold: measured GPT-3 run & 35,000-home U.S. equivalence | Executed: secondary rounded GPT-3 citation & WI/U.S. single-family home range
Time period:            GPT-3 (2020) / annual household electricity use
Unit:                   household-years (derived from MWh / (MWh/household-year) or kWh / (kWh/household-year))
Operand 1:              Gold: 1,287 MWh (patterson2021) | Executed: 1.29 GWh = 1,290,000 kWh (chen2025grid)
Operand 2:              Gold: 377,685 MWh / 35,000 = 10.791 MWh/hh-yr (jegham2025) | Executed: [10,000, 11,000] kWh/hh-yr (wpf2026)
Mathematical operation: Division: Operand 1 / Operand 2
Intermediate result:    Gold: 1287 / 10.791 = 119.2661 | Executed: 1,290,000 / 11,000 = 117.273; 1,290,000 / 10,000 = 129.0
Final result:           Gold: [116.9, 121.7] (±2% around 119.27) | Executed: [117, 129] (FAIL: range wider than gold bracket; both gold spans absent from prompt)
```

### `q029` — Gold vs. Executed Calculation
```text
Source:                 Gold: li2025b + amazon2023 | Executed: talukder2026 + amazon2023
Entity:                 U.S. electric power grid (off-site Scope 2) vs. AWS data centers (on-site Scope 1)
Metric:                 Water consumption intensity per kWh (L/kWh)
Experimental condition: Gold: U.S. national average INCLUDING hydropower (li2025b) | Executed: U.S. power plants EXCLUDING hydroelectricity (talukder2026)
Time period:            U.S. grid average / AWS 2023 global WUE
Unit:                   multiplier (dimensionless ratio of L/kWh to L/kWh)
Operand 1:              Gold: 3.1 L/kWh (sec4:p15) or 3.14 L/kWh (sec10:p21, li2025b) | Executed: 1.8 L/kWh (talukder2026)
Operand 2:              Gold: 0.18 L/kWh (amazon2023) | Executed: 0.18 L/kWh (amazon2023)
Mathematical operation: Division: Operand 1 / Operand 2
Intermediate result:    Gold: 3.1 / 0.18 = 17.222 (or 3.14 / 0.18 = 17.444) | Executed: 1.8 / 0.18 = 10.0
Final result:           Gold: [16.9, 17.6] | Executed: 10 (FAIL: conditional hydro-excluded Scope-2 factor bound instead of total U.S. factor)
```

### `q156` — Gold vs. Executed Calculation
```text
Source:                 Gold: strubell2019 + patterson2021 | Executed: qiu2021 + patterson2021
Entity:                 Global-average datacenter baseline vs. Microsoft facility where GPT-3 was trained
Metric:                 Power Usage Effectiveness (PUE) overhead multiplier
Experimental condition: Gold: NLP LM training estimate (2018 Uptime global avg) vs. GPT-3 facility | Executed: Federated learning study avg PUE vs. GPT-3 facility
Time period:            2018 global average vs. 2020 GPT-3 run (qiu2021 uses 2019 global avg 1.67)
Unit:                   multiplier (dimensionless ratio of PUE / PUE)
Operand 1:              Gold: 1.58 (strubell2019, MISSING from prompt) | Executed: 1.67 (qiu2021)
Operand 2:              Gold: 1.10 (patterson2021) | Executed: 1.10 (patterson2021)
Mathematical operation: Division: Operand 1 / Operand 2
Intermediate result:    Gold: 1.58 / 1.10 = 1.43636... | Executed: 1.67 / 1.10 = 1.51818...
Final result:           Gold: [1.408, 1.465] | Executed: 1.52 (FAIL: strubell2019 absent from prompt; M1 substituted qiu2021 federated-learning PUE)
```

### `q221` — Gold vs. Executed Calculation
```text
Source:                 Gold: luccioni2025c + gao2025 | Executed: luccioni2025c + luccioni2024
Entity:                 Gold: BigScience BLOOM (176B) in both sources | Executed: BLOOM (176B) vs. BLOOMz-7B (7B instruction-tuned variant!)
Metric:                 Model pre-training electricity consumption
Experimental condition: Pre-training run reported in summary tables
Time period:            July 2022 BLOOM release (reported in 2024/2025 tables)
Unit:                   MWh (luccioni2024 reported in kWh, converted /1000 -> MWh)
Operand 1:              Gold: 520 MWh (luccioni2025c Appendix Table 1) | Executed: 520 MWh (luccioni2025c)
Operand 2:              Gold: 433.2 MWh (gao2025 p.21 table, DROPPED at RRF #20) | Executed: 51,686 kWh = 51.686 MWh (luccioni2024 Table 5, BLOOMz-7B)
Mathematical operation: Absolute difference: |Operand 1 - Operand 2|
Intermediate result:    Gold: 520 - 433.2 = 86.8 | Executed: 51,686 / 1000 = 51.686; 520 - 51.686 = 468.314
Final result:           Gold: 86.8 | Executed: 468.314 (FAIL: gao2025 table dropped at fusion limit=16; M1 conflated BLOOMz-7B with BLOOM-176B)
```

### `q052` — Gold vs. Executed Value Selection
```text
Source:                 Gold: luccioni2024 (sec6:p7:s116 prose) | Executed: luccioni2024 (sec6:p7:s119 Table 2)
Entity:                 Image generation task (highest-energy task across evaluated ML tasks)
Metric:                 Mean inference energy consumption per 1,000 inferences
Experimental condition: 8x NVIDIA A100-SXM4-80GB AWS us-west-2 benchmark across 10 tasks
Time period:            2024 benchmark evaluation
Unit:                   kWh (per 1,000 inferences)
Operand 1:              Gold: 2.9 kWh (prose 2-sig-fig range upper bound '0.06-2.9 kWh') | Executed: 2.907 kWh (Table 2 exact task mean)
Operand 2:              None (direct single-value lookup)
Mathematical operation: Identity (no arithmetic required)
Intermediate result:    Gold: 2.9 | Executed: 2.907
Final result:           Gold: 2.9 | Executed: 2.907 (FAIL: |2.907 - 2.9|/2.9 = 0.241% exceeds Score.py ±0.1% scalar tolerance [2.8971, 2.9029])
```

---

## 7. False Abstention Analysis (`q189, q252, q410`)

Gate 3 recorded exactly **3 false abstentions** (`is_blank` on answerable questions), alongside `2/2` correct abstentions on true NA questions. Answering the 7 mandatory Phase 4 diagnostic questions proves these **3 surface abstentions come from 3 completely distinct mechanisms**:

| Diagnostic Question | `q189` (2020 US Avg PUE = `1.59`) | `q252` (GPU Lifetime = `4` yrs) | `q410` (WI Peak Sales Year = `2007`) |
|---|---|---|---|
| **1. Genuinely answerable?** | Yes (`patterson2021` prose & Table 1) | Yes (`gao2025` p. 52 quote) | Yes (`wpf2026` p. 2 Figure 2 stacked bar chart) |
| **2. Available in source (State A)?** | Yes (`sec4:p10:s92` & `sec3:p8:s73`) | Yes (`sec24:p52:s318`) | Yes, **in raster image only** (`ee10e5e1...png`) |
| **3. Complete evidence in final prompt (State C)?** | **NO** — `s91` (`2018=1.58;`) entered without `s92` (`In 2020, it was 1.59.`); `s73` dropped at `RRF #20`; `1.59` appeared only in `bakhtiarifard2022` as *global* 2020 PUE | **YES** — M1 explicitly paraphrased `"4-year GPU lifetime according to one industry expert"` | **PARTIAL / INSUFFICIENT** — `A1-E0` emitted only `2007` bars without multi-year comparison or argmax relation |
| **4. Did M1 explain uncertainty or return empty?** | Explicitly justified uncertainty in `explanation`, returned `"is_blank"` | Explicitly justified qualifier rejection in `explanation`, returned `"is_blank"` | Explicitly noted `"visual evidence only gives 2007 values, not a maximum"`, returned `"is_blank"` |
| **5. Did an answer-contract / parser rule blank a valid answer?** | **No** (`--no-contract-v2`; M1 itself emitted `"is_blank"`) | **No** (M1 itself emitted `"is_blank"`) | **No** (M1 itself emitted `"is_blank"`) |
| **6. Relevant evidence misclassified at admission?** | N/A (text-only; C2 skipped `unit="PUE"`) | No (`gao2025` prose admitted) | Layer 4 admitted `Raster Figure p2.1` as `sufficient_for_requirement`, masking missing argmax relation |
| **7. Visual context lost during extraction?** | N/A (text question) | N/A (text question) | **YES** — `A1-E0` lost the 20-year comparative argmax structure of Figure 2 |
| **Forensic Subtype** | **Fusion/chunking-induced abstention (`FUSION_SELECTION`)** | **Model epistemic over-strictness (`FALSE_ABSTENTION`)** | **Visual perception failure (`VISUAL_PERCEPTION`)** |

---

## 8. Citation Failure Analysis (`q057, q086, q138, q150, q190`)

Across all 60 questions, `validate_and_ground_citations` (`submit_pipeline.py:L238-L295`) dropped **zero** valid `metadata.csv` citations and introduced **zero** `CITATION_NORMALIZATION` defects (`raw_model_citations == normalized_citations == final_submitted_citations` on every audited question).

### `q057` (`val_ok=1.0`, `P=0.00, R=0.00, F1=0.00`)
```text
Gold source IDs:                        ['tokenpowerbench2025']
Retrieved source IDs (lex top-96):      ['tokenpowerbench2025' (LongBench s188 only; prefill/decode at #3661+), 'husom2024', 'caravaca2025', ...]
Packed source IDs (visible_ref_ids):    ['caravaca2025', 'chung2025', 'fernandez2025', 'husom2024', 'jiang2019', 'lei2026', 'mehlin2023', 'pronk2025', 'rubei2025', 'tokenpowerbench2025']
Sources actually supporting answer:     ['tokenpowerbench2025' (in corpus), 'husom2024' (in prompt), 'caravaca2025' (in prompt)]
Raw model citation IDs:                 ['husom2024', 'caravaca2025']
Normalized citation IDs:                ['husom2024', 'caravaca2025']
Final submitted citation IDs:           ['husom2024', 'caravaca2025']
Missing gold: {'tokenpowerbench2025'} | Redundant/Extra: {'husom2024', 'caravaca2025'}
Mechanism: 256-token planner truncation missed tokenpowerbench2025 prefill/decode spans (RETRIEVAL_RANKING) + M1 cited valid empirical alternatives (CITATION_ATTRIBUTION).
```

### `q086` (`val_ok=1.0`, `P=0.00, R=0.00, F1=0.00`)
```text
Gold source IDs:                        ['wpf2026', 'shehabi2024']
Retrieved source IDs (lex top-96):      ['shehabi2024', 'wpf2026', 'guidiburden2024', 'gao2025', ...]
Packed source IDs (visible_ref_ids):    19 docs including ['gao2025', 'guidiburden2024', 'shehabi2024', 'wpf2026']
Sources actually supporting answer:     ['guidiburden2024' (0.04-325 MW), 'gao2025' (100-1000 MW), 'wpf2026' + 'shehabi2024']
Raw model citation IDs:                 ['guidiburden2024', 'gao2025']
Normalized citation IDs:                ['guidiburden2024', 'gao2025']
Final submitted citation IDs:           ['guidiburden2024', 'gao2025']
Missing gold: {'shehabi2024', 'wpf2026'} | Redundant/Extra: {'gao2025', 'guidiburden2024'}
Mechanism: Multi-source corpus equivalence on generic True/False claim — M1 cited direct single-sentence range proofs in guidiburden2024 & gao2025 (CITATION_ATTRIBUTION) while wpf2026's 1,000 GWh paragraph missed limit=16 (RETRIEVAL_RANKING).
```

### `q138` (`val_ok=1.0`, `P=0.50, R=0.333, F1=0.40`)
```text
Gold source IDs:                        ['li2025b', 'shehabi2024', 'bolaoszuiga2026']
Retrieved source IDs (lex top-96):      ['bolaoszuiga2026' (RRF #27), 'li2025b' (RRF #1), 'shehabi2024' (RRF #99), 'guidi2026']
Packed source IDs (visible_ref_ids):    ['agl2025', 'amazon2023', 'guidi2026', 'han2026', 'khalatbarisoltani2026', 'li2025b', 'syed2026', 'talukder2026']
Sources actually supporting answer:     ['li2025b', 'guidi2026'] (in prompt); ['bolaoszuiga2026', 'shehabi2024'] (in corpus, absent from prompt)
Raw model citation IDs:                 ['guidi2026', 'li2025b']
Normalized citation IDs:                ['guidi2026', 'li2025b']
Final submitted citation IDs:           ['guidi2026', 'li2025b']
Missing gold: {'bolaoszuiga2026', 'shehabi2024'} | Redundant/Extra: {'guidi2026'}
Mechanism: bolaoszuiga2026 (RRF #27) and shehabi2024 (RRF #99) dropped at limit=16 after 1-query planner truncation (FUSION_SELECTION); co-cited genuinely supporting 2026 paper guidi2026 (CITATION_ATTRIBUTION).
```

### `q150` (`val_ok=1.0`, `P=0.50, R=1.00, F1=0.6667`)
```text
Gold source IDs:                        ['jegham2025', 'patterson2021']
Retrieved source IDs (lex top-96):      ['jegham2025', 'patterson2021', 'hybridcluster2024' (RRF #9), 'li2025b']
Packed source IDs (visible_ref_ids):    22 docs including ['hybridcluster2024', 'jegham2025', 'li2025b', 'patterson2021']
Sources actually supporting answer:     Primary: ['jegham2025', 'patterson2021']; Secondary repeaters of 1,287 MWh: ['hybridcluster2024', 'li2025b']
Raw model citation IDs:                 ['jegham2025', 'hybridcluster2024', 'li2025b', 'patterson2021']
Normalized citation IDs:                ['jegham2025', 'hybridcluster2024', 'li2025b', 'patterson2021']
Final submitted citation IDs:           ['jegham2025', 'hybridcluster2024', 'li2025b', 'patterson2021']
Missing gold: set() | Redundant/Extra: {'hybridcluster2024', 'li2025b'}
Mechanism: Over-citation of secondary papers repeating patterson2021's 1,287 MWh alongside primary sources (CITATION_ATTRIBUTION), encouraged by secondary citers outranking patterson2021:sec7:p13 in lexical fusion (RETRIEVAL_RANKING).
```

### `q190` (`val_ok=1.0`, `P=0.50, R=0.50, F1=0.50`)
```text
Gold source IDs:                        ['zschache2025', 'luccioni2024']
Retrieved source IDs (lex top-96):      ['zschache2025' (RRF #1), 'morrison2025' (RRF #4), 'luccioni2024' (BM25L #71 -> RRF #97)]
Packed source IDs (visible_ref_ids):    31 docs including ['morrison2025', 'zschache2025']; MISSING 'luccioni2024'
Sources actually supporting answer:     ['zschache2025', 'morrison2025'] (in prompt); ['luccioni2024'] (in corpus, 'Code Carbon' two words)
Raw model citation IDs:                 ['zschache2025', 'morrison2025']
Normalized citation IDs:                ['zschache2025', 'morrison2025']
Final submitted citation IDs:           ['zschache2025', 'morrison2025']
Missing gold: {'luccioni2024'} | Redundant/Extra: {'morrison2025'}
Mechanism: luccioni2024 ('Code Carbon' spaced) dropped at RRF #97 (FUSION_SELECTION); M1 co-cited morrison2025 (RRF #4), which genuinely states inference energy was measured with CodeCarbon (CITATION_ATTRIBUTION).
```

---

## 9. Control Comparisons (`7` Matched Perfect-Score Controls: `val_ok=1.0, cit_f1=1.0`)

Comparing failed cases against matched successful Gate 3 controls isolates the exact causal difference:

1. **Visual Figure Control — `q264` (`wpf2026` Figure 1 map legend = `4`, `1.0/1.0`) vs. `q410` (`wpf2026` Figure 2 peak year = `2007`, `is_blank`)**:
   - Both belong to `wpf2026`, both triggered RAFR, both were ranked `#1` by `Qwen3-VL-Reranker-2B` (`p=0.8199` on `q264`, `p=0.7635` on `q410`), and both executed live `A1-E0` and passed admission.
   - **Why `q264` succeeded where `q410` failed**: On `q264` (`4aead910bfdfbea27b01464f.json`), `A1-E0` explicitly wrote `"value": "4"` **and** `"relations": ["The legend contains four distinct colored squares... Cancelled, Paused, Planned, and Running."]`, directly answering the counting question. On `q410` (`3c42dc297fc910105a4b2b74.json`), `A1-E0` listed only `2007` bar values without stating in `relations` that `2007` was the tallest bar across 2005–2024. This proves the RAFR/reranker/admission architecture works end-to-end when `A1-E0` verbalizes the comparative relation.

2. **`luccioni2024` Numeric & Table Controls — `q023` (`[32.7,34]` -> `33.33`, `1.0/1.0`) & `q027` (`Table 3` boolean -> `0`, `1.0/1.0`) vs. `q052` (`2.9` -> `2.907`, `0.0/1.0`)**:
   - On `q023` (`10 / 0.3 = 33.33`), the benchmark authors scored the ratio as a `±2%` range `[32.7, 34]` because inputs were rounded in prose. On `q052`, `luccioni2024` printed both rounded `2.9` (prose) and unrounded `2.907` (Table 2), but gold was encoded as a point scalar `2.9` (`±0.1%` tolerance) rather than `[2.9, 2.907]`.

3. **Table Multiplier Control — `q104` (`khan2025` Table III `0.020 / 0.015 = 1.33`, `1.0/1.0`) vs. `q221` (`BLOOM` `86.8`, `0.0/0.5`)**:
   - On `q104`, `khan2025` Table III entered `fused_top16` (and note RAFR even admitted an unrelated `caravaca2025` Mistral Small scatter plot, which M1 cleanly ignored because the exact `khan2025` table row was present!). On `q221`, `gao2025`'s BLOOM table row missed `limit=16` (`RRF #20`), leaving M1 without the true table row and causing it to fall back to `luccioni2024`'s `BLOOMz-7B` table.

4. **Cross-Paper Reconcile Control — `q134` (`luccioni2025c` + `vanderbauwhede2024` `[6,7]`, `1.0/1.0`) vs. `q156` (`strubell2019` + `patterson2021`, `0.0/0.5`) & `q009` (`0.0/0.0`)**:
   - Even though `q134`'s planner ALSO hit the 256-token truncation (`1` literal query!), **both** `luccioni2025c` and `vanderbauwhede2024` contained distinctive lexical phrases matching the literal question (`"ten times"`, `"60-70x"`, `"conventional search"`) and both entered `fused_top16` and `visible_ref_ids`, whereupon M1 computed `60..70 / 10 = [6,7]` and cited exact gold refs. When both gold operands reach State C unambiguously, M1 succeeds reliably.

5. **`tokenpowerbench2025` Control — `q056` (`['mlperfpower2024', 'tokenpowerbench2025']`, `1.0/1.0`) vs. `q451` (`0.0/0.0`) & `q057` (`1.0/0.0`)**:
   - On `q056`, the planner completed within budget (`246 < 256` tokens!) and generated **3 decomposed queries** (`'whole-system power measurement...'`, `'system-level power captures additional components'`), placing **both** `mlperfpower2024` and `tokenpowerbench2025` into `fused_top16` -> `1.0/1.0`! On `q451` and `q057`, the planner hit `256` tokens (`246` vs `256` — a 10-token margin!), collapsed to 1 literal query, and missed `tokenpowerbench2025:sec1:p1:s4`!

6. **Single-Quote Numeric Control — `q004` (`luccioni2025c` `"over 40x"` -> `40`, `1.0/1.0`) vs. `q252` (`gao2025` `"4 years"` -> `is_blank`, `0.0/0.0`)**:
   - On `q004` (2026 Cohort), the question wording closely tracked `luccioni2025c`'s attribution (`"Meta's reported emissions... basis of that estimate"`), so M1 answered `40` confidently. On `q252` (2025 Cohort), the question generalized `"one industry expert"` into `"estimated average GPU lifetime... before retirement in AI data centers in 2024"`, triggering M1's strict scope-abstention guard.

---

## 10. Overall Root-Cause Distribution (Zero Double-Counting)

Each audited question has **exactly one primary root cause** (the earliest verified failure mechanism) and zero or more contributing downstream mechanisms:

| Taxonomy Label | Primary: Answer Failures (`n=12`) | Primary: Partial Citations (`n=5`) | Primary: All Audited (`n=17`) | Contributing Occurrences Across All `17` |
|---|---|---|---|---|
| `RETRIEVAL_MISSING` | `0` | `0` | **`0`** | `0` |
| `RETRIEVAL_RANKING` | **`4`** (`q009, q156, q176, q451`) | **`1`** (`q057`) | **`5`** | `2` (`q086, q150`) |
| `FUSION_SELECTION` | **`2`** (`q189, q221`) | **`2`** (`q138, q190`) | **`4`** | `4` (`q009, q156, q176, q451`) |
| `PACKING_OMISSION` | `0` | `0` | **`0`** | `0` |
| `C2_RECOVERY_FAILURE` | `0` | `0` | **`0`** | `2` (`q189, q221`) |
| `VISUAL_PERCEPTION` | **`1`** (`q410`) | `0` | **`1`** | `0` |
| `VISUAL_ADMISSION` | `0` | `0` | **`0`** | `0` |
| `EVIDENCE_PROPAGATION` | `0` | `0` | **`0`** | `0` |
| `SOURCE_BINDING` | **`1`** (`q029`) | `0` | **`1`** | `5` (`q052, q156, q176, q221, q451`) |
| `OPERAND_BINDING` | `0` | `0` | **`0`** | `3` (`q009, q029, q221`) |
| `REASONING` | `0` | `0` | **`0`** | `1` (`q252`) |
| `ARITHMETIC` | `0` | `0` | **`0`** | `0` |
| `PRECISION` | **`1`** (`q052`) | `0` | **`1`** | `0` |
| `FALSE_ABSTENTION` | **`1`** (`q252`) | `0` | **`1`** | `2` (`q189, q410`) |
| `OUTPUT_FORMAT` | **`2`** (`q171, q515`) | `0` | **`2`** | `0` |
| `CITATION_ATTRIBUTION` | `0` | **`2`** (`q086, q150`) | **`2`** | `3` (`q057, q138, q190`) |
| `CITATION_NORMALIZATION` | `0` | `0` | **`0`** | `0` |
| `UNKNOWN` | `0` | `0` | **`0`** | `0` |
| **Total** | **`12`** | **`5`** | **`17`** | — |

---

## 11. Remaining Unknowns and Missing Artifacts

Full details are documented in [AUDIT_GAPS.md](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/failure_audit/AUDIT_GAPS.md):
1. **Unpersisted `D_P` / `BD_C2` / `final_req` prompt strings**: Built inside `tempfile.TemporaryDirectory` (`submit_pipeline.py:L715`) and not re-embedded here due to the Section 8 prohibition on new `jina-embeddings-v3` inference. Document-level presence/absence is 100% verified via `receipt.visible_ref_ids`; span-level presence is 100% verified on 14/17 cases and bounded to **Medium-High** confidence on `q029`, `q176`, and `q057`.
2. **Unpersisted Packer V2 `union_audit` & C2 `c2_receipt`**: Reconstructed deterministically from `fusion_packer_v2.py` and `stage10a_evidence_recovery.py` rules.
3. **Unpersisted planner reasoning trace**: `completion_tokens == 256` + 1-query fallback in `ledger_validate.json` and `planner_cache_validate.jsonl` deterministically confirms `max_tokens=256` truncation on 21/60 questions.

---

## 12. Prioritized Recommendations

Full implementation and validation specifications (strictly excluding exposed Gate 3 from future independent validation claims) are provided in [REMEDIATION_PLAN.md](file:///mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/research/stage17_finalization/stage17_20261126/gate3_ind_val_60q/failure_audit/REMEDIATION_PLAN.md):

1. **Priority 1 — Deterministic Serialization Repair (`D1`, `$0.00` validation cost, addresses `q171, q515`, expected `+0.015` to `+0.025`)**: Strip strict thousands-separator commas (`^\d{1,3}(?:,\d{3})+(?:\.\d+)?$`) on non-blank scalar units and wrap bare comma-separated multi-number lists (`15,14.6` -> `[15,14.6]`) in `deterministic_v2`.
2. **Priority 2 — Paragraph/Table-Preserving Fusion Quota + `±1` Sentence Anaphora Stitching (`R1`, addresses `q189, q221` directly + `q009, q156, q176, q029, q138, q190`, expected `+0.025` to `+0.045`)**: Raise `make_fusion_search` candidate handoff from `limit=16` to `limit=32` with a `BM25L` top-5 table/paragraph floor, and stitch `[sK-1, sK, sK+1]` within the same paragraph when packing sentence nodes to heal semicolon (`q189`), `"U.S."` (`q029`), and `"this data"` (`q176`) splits.
3. **Priority 3 — Disable Reasoning on Live Planner Calls (`R2`, addresses `q451, q057, q138` and `21/60` truncated plans, expected `+0.010` to `+0.022`, cuts planner cost ~70%)**: Set `"reasoning": {"enabled": False}` in `_generate_live_planner_queries`.
4. **Priority 4 — Comparative/Argmax & Stacked-Bar Readout in `A1-E0` (`V1`, addresses `q410`, expected `+0.008` to `+0.015`)**: Require `A1-E0` to extract top-2/runner-up bars and an explicit global-extrema `relations` statement on argmax/argmin questions, and check stacked vs grouped bar totals.
5. **Explicitly Do NOT Change**: Do **not** re-enable Answer Contract V2 (rejected in Gate 1), do **not** introduce global decimal rounding for `q052`, do **not** switch away from M1 (`deepseek-v4.1-flash-1017` medium reasoning achieved `100%` NA accuracy and `0` arithmetic errors), do **not** add nonzero `vl_min_prob`, and **never** report post-fix scores on these exposed 60 Gate 3 questions as independent validation.
