# Stage 17 Gate 3 — Prioritized Remediation Plan

> [!IMPORTANT]
> **Audit-Only Status & Validation Hygiene**: No production, canonical, or experimental code has been modified during this forensic audit. Because all 60 questions in `STAGE17_GATE3_IND_VAL_MANIFEST_V2.json` have now been exposed to gold labels for retrospective root-cause analysis, **the Gate 3 cohort is permanently retired as an independent validation split** and may only be used for diagnostic regression checks alongside previously exposed development cohorts (`77q` Stage 13/16 dev, `24q` Stage 15/Gate 1 dev, `8q` Gate 2 visual dev). Any future claim of fresh out-of-sample generalization must draw a new, strictly unexposed holdout from the remaining unexposed `train_QA.csv` pool (`~96` remaining unexposed questions after removing the `60q` Gate 3 cohort from the `156q` pool).

---

## 1. Master Priority Ranking Across All Candidate Interventions

Interventions are ranked jointly by: (1) observed failures potentially addressed, (2) root-cause confidence, (3) expected WattBot competition-score impact (`0.75 * Val + 0.20 * CitF1 + 0.05 * NA`), (4) implementation complexity, (5) regression risk, and (6) validation cost.

| Rank | Intervention ID & Title | Category | Observed Gate 3 Cases Addressed | Diagnosis Confidence | Max Theoretical Gate 3 Delta (Retrospective Upper Bound) | Realistic Expected Score Impact | Complexity | Regression Risk | Validation Cost |
|---|---|---|---|---|---|---|---|---|---|
| **1** | **D1: Scalar Thousands-Comma & Bare Multi-Value List Normalization** | Deterministic | `q171`, `q515` (`2` answer failures) | **High** (100% verified) | `+0.0250` (`+2/60 * 0.75`) | **`+0.015` to `+0.025`** | Trivial (~15 LOC in `deterministic_v2`) | Very Low (unit-gated & format-gated) | **$0.00** (offline replay on all historical raw responses) |
| **2** | **R1: Paragraph/Table-Preserving Fusion Quota + Sentence Neighbor Window (`±1` Anaphora Stitch)** | Retrieval / Propagation | `q189`, `q221` (primary fusion), `q009`, `q156`, `q176`, `q138`, `q190`, `q029` (`5` answer + `2` cit) | **High** (verified in FTS5/RRF) | `+0.068` (if all 5 ans + 2 cit recover) | **`+0.025` to `+0.045`** | Low–Moderate (~45 LOC in fusion/packer) | Low–Moderate (must respect 20 KB supp budget) | **~$0.03–$0.05** (targeted dev M1 eval; $0.00 retrieval check) |
| **3** | **R2: Disable Reasoning (`reasoning.enabled=false`) or Raise `max_tokens` on Live Planner** | Retrieval / Propagation | `q451`, `q057`, `q138` (256-tok truncated) + `q156` (`2` answer + `2` cit) | **High** (verified `21/60` hit 256-tok cap) | `+0.032` | **`+0.010` to `+0.022`** | Trivial (1-line payload fix in `_generate_live_planner_queries`) | Very Low (restores intended 3-query design; **cuts planner cost by ~70%**) | **~$0.005–$0.02** |
| **4** | **V1: Comparative/Argmax & Stacked-Bar Prompting in `A1-E0` Visual Extraction** | Visual Pipeline | `q410` (`1` visual answer failure) | **High** (100% verified in `3c42dc29...json`) | `+0.0158` (`0.75 + 0.20` on `1/60`) | **`+0.008` to `+0.015`** | Low (prompt/schema update in `A1-E0` + Layer 2 self-absence check on `q515`) | Low (isolated to RAFR-triggered chart questions) | **~$0.005** (local GPU + 8q Gate 2 M1 check) |
| **5** | **C1: Primary-Source Preference Over Secondary Citers in Citation Selection** | Citation | `q150` (`+0.067` CitF1 on 1q), minor precision on multi-doc | **High** (verified on `q150`) | `+0.0011` on Gate 3 | **`+0.001` to `+0.004`** | Low (1-sentence contract clarification; avoid heavy Contract V2!) | Moderate if over-done (Gate 1 showed aggressive Contract V2 hurt Cit Recall `-17.4 pp`!) | **~$0.02–$0.03** (paired check against Gate 1 `24q` dev) |
| **6** | **M1-Scope: Expert-Estimate & Scope-Condition Disambiguation (Hydro-Inclusive vs Excluded; Model Family vs Variant)** | Reasoning | `q252` (false abstention), `q029` (hydro-excluded WUE), `q221` (`BLOOM` vs `BLOOMz-7B`) | **High** (`q252`, `q221`), **Med-High** (`q029`) | `+0.0308` | **`+0.005` to `+0.015`** | Moderate | **High** (Gate 1 proved prompt-heavy reasoning rules risk control regressions and false answers on true NAs) | **~$0.03–$0.04** |
| **—** | **DO NOT IMPLEMENT: Global Decimal Rounding or `Score.py` Tolerance Workarounds** | Precision (Rejected) | `q052` (`2.907` vs `2.9`) | **High** (verified unfixable without harming exact 3-decimal answers) | N/A | **Negative expected net impact** | N/A | **High** (would break `q104` `1.33`, `0.063`, etc.) | $0.00 |

---

## 2. Detailed Specification by Category

### 2.1 Deterministic Fixes (`D1`)

#### D1 — Scalar Thousands-Separator Stripping & Bare Numeric List Bracketing (`parse_native_answer`)
- **Observed failures addressed**:
  - `q171`: M1 returned `"answer_value": "100,000"` (`answer_unit="gallons per day"`), failing `Score.py` because `float("100,000")` raises `ValueError` and `canon_text("100,000")` produces `"100 000" != "100000"`.
  - `q515`: M1 returned `"answer_value": "15,14.6"` (`answer_unit="GW"`, question asking `"What are the 2006 and 2024 values, in GW?"`), failing `Score.py` because `parse_listish` requires enclosing `[...]` or `(...)`.
- **Generalizable rule (zero question-specific logic)**:
  1. **Thousands-comma normalization**: When `answer_unit != "is_blank"` and `val` matches `^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$` (strict 3-digit comma grouping, e.g., `100,000` or `1,290,000`), strip `,` -> `100000`. Note: `"15,14.6"` does **not** match `, \d{3}` because `14.6` has 2 integer digits and a decimal, so the two rules are strictly orthogonal! (For ambiguous `15,100` where a 2-value list happens to have a 3-digit second integer, only strip thousands commas when the question does not request multiple values/list, or check `answer` prose for `"15,100"` as a single token.)
  2. **Bare numeric multi-value list bracketing**: When `answer_unit != "is_blank"`, `val` is not already bracketed (`[...]`, `(...)`, `{...}`), and `val` matches `^[+-]?\d+(?:\.\d+)?(?:\s*,\s*[+-]?\d+(?:\.\d+)?)+$` where the individual comma-separated tokens do **not** appear as a single comma-grouped number in `parsed["answer"]` (e.g., `answer` contains `"15 GW"` and `"14.6 GW"`, not `"15,14.6"`), wrap as `[15, 14.6]` (which `Score.py` `parse_listish` + `compare_lists` accepts identically to `(15, 14.6)`!).
- **Validation protocol (without Gate 3 leakage)**:
  - Replay offline at **$0.00** across all historical raw responses (`24q` Stage 15/Gate 1, `24` logical Gate 2, `15q` Stage 15 ind-val, `77q` Stage 13/16) to verify **zero regressions** on every scalar, range `[lo, hi]`, boolean, categorical, and `is_blank` case, plus unit-test edge cases (`"1,000"`, `"1,000,000"`, `"[100,200]"`, `"15,14.6"`, `"15, 200"`).

---

### 2.2 Retrieval & Evidence Propagation Fixes (`R1`, `R2`, `R3`)

#### R1 — `BM25L` Top-K Floor / Paragraph-Table Quota at Fusion + Anaphoric Sentence Stitching (`±1` Sentence Window)
- **Observed failures addressed**:
  - `q221` (`gao2025:sec21:p44:s275` ranked **`BM25L #1`**, dropped at `RRF #20` > `limit=16`).
  - `q189` (`patterson2021:sec3:p8:s73` ranked **`BM25L #5`**, dropped at `RRF #20`; `patterson2021:sec4:p10:s91` entered at `RRF #5` without semicolon-severed `s92` `"In 2020, it was 1.59."`).
  - `q176` (`ebert2024:sec6:p6:s245` `"The limited availability of this data..."` severed from `"disclosure of energy consumption"` in `s244`; paragraph `sec6:p6` ranked `BM25L #33 -> RRF #82`).
  - `q029` (`li2025b:sec10:p21:s361` and `sec4:p15:s106` had `"U.S."` severed into `s360` / `s105` by period splitting on `"U.S."`).
  - `q009` (`patterson2021:sec7:p13` ranked `BM25L #58 -> RRF #79`), `q156` (`strubell2019:sec2:p5:s46` ranked `BM25 #23 -> RRF #47`), `q138` (`bolaoszuiga2026:sec10:p10` `RRF #27`), `q190` (`luccioni2024:sec5:p6` `BM25L #71 -> RRF #97`).
- **Root systemic mechanism**:
  1. `make_fusion_search` truncates fused lexical candidates per query at `limit=16` (`fused_top16`), where short single-sentence nodes ranking `#10–#20` in **both** `BM25` and `BM25L` (`RRF ~ 0.025–0.028`) systematically outscore multi-row tables and multi-sentence paragraphs that rank **`#1–#10` in `BM25L`** (`1/61 = 0.0164`) but `#70–#250` in length-penalized `BM25`!
  2. When a short `sentence` node (`:sK`) wins `fused_top16`, anaphoric continuations (`sK+1`: `"In 2020, it was 1.59."`, `"The limited availability of this data..."`) or abbreviation-split prefixes (`sK-1`: `"...we use the U.S."`) are left behind!
- **Generalizable intervention**:
  1. Raise per-query `make_fusion_search` candidate handoff from `limit=16` to `limit=32` (feeding Packer V2's existing 20 KB byte-bounded selector, which already caps `max_supplemental_spans=16`) **and** guarantee that any `paragraph`/table node in `BM25L` top-5 (`r_bm25l <= 5`) enters the per-query candidate pool.
  2. In Packer V2, whenever a `sentence` node `doc:secX:pY:sK` is selected as a supplemental span, expand it to `[sK-1, sK, sK+1]` within the same paragraph `doc:secX:pY` (typically adding only ~150–300 bytes while healing `"U.S."`, semicolon `;`, and `"this data"` / `"it"` splits!).
- **Validation protocol (without Gate 3 leakage)**:
  - Offline retrieval/packing audit (`$0.00`) on the `77q` Stage 13/16 dev cohort to verify gold-span recall delta and prompt byte growth, followed by a bounded paired M1 evaluation (`~$0.035`) on the `24q` Stage 16/Gate 1 dev cohort.

#### R2 — Fix Live Planner 256-Token Reasoning Truncation (`_generate_live_planner_queries`)
- **Observed failures addressed**: `q451`, `q057`, `q138` (3 audited questions where `completion_tokens == 256` caused empty `content` and 1-query literal fallback; across all 60 Gate 3 questions, **21/60 = 35.0%** suffered this exact truncation!), plus `q156` (1-query output).
- **Generalizable intervention**: Pass `"reasoning": {"enabled": False}` (or `"reasoning": {"effort": "low"}, "max_tokens": 512`) in `_generate_live_planner_queries` (`repro/stage17/submit_pipeline.py` line 555). Query decomposition into 3 short search strings does not require 256+ tokens of hidden chain-of-thought and reduces planner token spend by ~60–75%.
- **Validation protocol**: Test live planner output validity (`3` non-empty JSON queries, `0%` truncation rate) on 10 representative dev questions (`~$0.002`).

#### R3 — Extend Stage 10A C2 `UNIT_RE` for Dimensionless Domain Metrics (`PUE`, `WUE`)
- **Observed failures addressed**: `q189` (`answer_unit="PUE"` blocked C2 in `wattbot/stage10a_evidence_recovery.py` line 19).
- **Generalizable intervention**: Add `pue|wue|l/kwh` to `UNIT_RE` in an experimental Stage 18 C2 wrapper (without touching frozen `wattbot/stage10a_evidence_recovery.py`).
- **Validation protocol**: Offline unit + replay test on `native20c` and `a_vs_bd_c2` frozen bodies (`$0.00`).

---

### 2.3 Visual Pipeline Improvements (`V1`)

#### V1 — Comparative/Extrema Relation Extraction & Stacked-Bar Readout in `A1-E0` + Layer 2 Self-Absence Gate
- **Observed failures addressed**:
  - `q410`: `A1-E0` (`Qwen3.5-9B`) identified `2007` on `wpf2026` Figure 2 (`3c42dc297fc910105a4b2b74.json`) but emitted **only** `2007` bars without recording that `2007` is the global maximum across the 2005–2024 x-axis (and summed `70.0M + 8.0M = 78.0M` instead of reading stacked bar top `~71.3M`).
  - `q515` (benign false admission): `Raster Figure p3.1` was admitted even though `A1-E0`'s `relations` explicitly stated `"shows inflation-adjusted utility revenue... not electricity demand in GW"`.
- **Generalizable intervention**:
  1. Update the `A1-E0` extraction prompt so that for `argmax`/`argmin`/trend/comparison questions (`highest`, `lowest`, `peak`, `which year/model`), `observations` must include at least the top-2/runner-up points (e.g., `2007` vs `2005` and `2008`) and `relations` must explicitly state whether the extracted point is the global maximum/minimum across the full plotted range; also instruct `A1-E0` to check whether multi-series bars are **stacked** (top of bar = total) vs **grouped** before summing.
  2. Extend `rafr_adapter.py` line 328 (`evidence_self_reports_absence`) to match `"not <metric> in <unit>"` / `"shows <X>, not <Y>"` in `relations` and `conflicts`.
- **Validation protocol**: Re-verify on the `8q` Gate 2 visual cohort + Stage 14 official visual pair (`q511, q504, q576, q565`) before any new holdout run (`~$0.007`).

---

### 2.4 Citation & Reasoning Improvements (`C1`, `M1-Scope`) — High Caution

- **Why High Caution**: Stage 17 Gate 1 already proved empirically on `24` paired dev questions that adding multi-rule prompt instructions (`Answer Contract V2`) **reduced** official score (`-0.0064`) by depressing citation recall (`-17.4 pp`) and causing `0/6` answer recoveries!
- **C1 (Minimal Primary-Source Tie-Break)**: Only test a single concise clause in the existing citation field description (`"When both a primary study reporting an original measurement and a later paper merely citing that study's number appear in context, cite the primary study"` — addressing `q150` without suppressing co-primary citations on `CrossPaper` / `Reconcile` questions). Must pass Gate 1's `24q` paired dev set with **zero** citation-recall drop before adoption!
- **Unfixable Without Corpus-Exhaustive Gold Alignment or Model Change (`q052`, `q086`)**:
  - `q052` (`2.907` Table 2 mean vs `2.9` prose range in `luccioni2024`) reflects an intra-paper precision choice tighter than `Score.py`'s `±0.1%` tolerance; any heuristic rounding rule risks corrupting true 3-significant-figure answers (`q104` `1.33`, etc.).
  - `q086` (`guidiburden2024` + `gao2025` vs `wpf2026` + `shehabi2024`) and the extra-citation half of `q138` (`guidi2026`) / `q190` (`morrison2025`) arise when 200+ corpus papers contain multiple genuinely valid proofs of a broad domain fact (`"most data centers use comparable power -> False"`, `"CodeCarbon"`). Blindly suppressing valid citations or stuffing all retrieved IDs would degrade `Score.py` Citation F1 (`0.8178`).
