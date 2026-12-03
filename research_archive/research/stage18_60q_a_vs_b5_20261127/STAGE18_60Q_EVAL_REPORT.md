# Stage 18 — Matched 60-Question `A` vs `B5` Evaluation Report & Final Architecture Decision

## Final Architecture Decision: **SELECT `B5` AS PROMOTED STAGE 18 CHALLENGER (`ALL 5/5 ACCEPTANCE CRITERIA PASSED`)**

*(Canonical `configs/inference/candidate.json` remains untouched pending explicit promotion authorization; Native `A` remains frozen as the fallback baseline. All 15 strict zero-touch validation IDs remain uninspected and untouched. Stage 19 not started.)*

---

## 1. Matched 60-Question Official Scorecard (`Score.py`, D1 Applied Consistently)

All 60 fresh `A` and 60 fresh `B5` calls ran on identical upstream provider **`Wafer`** (`4` exact-SHA reused from Stage 18F.2 `Wafer`, `2` shared `A == B5` pairs, `114` new sequential requests).

| Treatment | Official Score | Answer Acc | Cit Prec / Rec / F1 | NA Acc | False Abs | False Ans on NA | Mean Latency | Provider |
|---|---:|---:|---|---:|---:|---:|---:|---|
| **`A`** (Fresh Matched Baseline, no RAFR) | `0.8050` | `0.8000` (48/60) | `0.789 / 0.789 / 0.7883` | `1.00` | `6/58` | `0/2` | `3.47s` | `Wafer` (60/60) |
| **`B5`** (`A+T1_depth192+R1-C+WP3 4KB Exp`, no RAFR) | **`0.8161`** (`+0.0111`) | **`0.8167`** (49/60) | `0.783 / 0.789 / 0.7844` | **`1.00`** | **`5/58`** | **`0/2`** | **`3.35s`** | `Wafer` (60/60) |
| **`H`** *(Historical Gate 3 Ref. — had RAFR/A1-E0 visual ON)* | `0.8353` | `0.8333` (50/60) | `0.817 / 0.822 / 0.8178` | `1.00` | `3/58` | `0/2` | `3.80s` | Historical |

*(Note: Historical `H` is reported separately because Gate 3 had RAFR/A1-E0 visual enrichment enabled on visual questions; matched `A` vs `B5` held RAFR disabled identically to isolate text-retrieval `B5` cleanly.)*

---

## 2. Paired Regressions & Failure Mechanisms (`B5` vs Fresh `A`: `2 WINS, 1 LOSS, 57 TIES`)

| QID | Gold (`ref_id`) | Fresh `A` | Fresh `B5` | Delta | Mechanism |
|---|---|---|---|---:|---|
| **`q293`** | `real income effect` (`['luccioni2025a']`) | `income effect` (`0.25`, `val=False`) | **`real income effect`** (`1.00`, `val=True`) | **`+0.7500`** | **Answer win:** WP3 protected post-Packer expansion preserved the full qualifying phrase `"real income effect"`. |
| **`q190`** | `CodeCarbon` (`['zschache2025', 'luccioni2024']`) | `CodeCarbon` (`0.85`, `f1=0.40`) | **`CodeCarbon`** (`0.8667`, `f1=0.50`) | **`+0.0167`** | **Citation win:** Improved citation F1 (`+0.10`). |
| **`q025`** | `30` (`['luccioni2025a']`) | `30` (`1.00`, `f1=1.00`) | `30` (`0.90`, `f1=0.6667`) | **`-0.1000`** | **Minor citation-only loss:** Answer `30` remained exact; 1 extra supporting doc cited. |
| *`q176`* | *`transparency and accountability`* | *`is_blank` (`0.05`)* | *answered (`0.05`)* | *`0.0000`* | Reduced false abstention (`6/58 -> 5/58`), still `val=False` (gold sentence not in candidate pool). |

**Zero answer regressions across all 60 questions.**

---

## 3. Pre-Specified Acceptance Criteria Verification (`5/5 PASSED`)

| Criterion | Threshold | Measured (`B5` vs Fresh `A`) | Status |
|---|---|---|---|
| Official weighted score gain | `>= +0.0050` | **`+0.0111`** (`0.8161` vs `0.8050`) | **PASS** |
| Answer Accuracy guard | `B5 >= A` | **`0.8167 >= 0.8000`** (`49/60` vs `48/60`, `0` answer losses) | **PASS** |
| False Abstention guard | `B5 <= A` | **`5/58 <= 6/58`** (`0.0862` vs `0.1034`) | **PASS** |
| NA Accuracy guard | `100%` (`0` false answers on NA) | **`1.00` (`0/2`)** | **PASS** |
| Paired wins/losses & severe guard | `wins > losses` & `0` severe (`<-0.50`) | **`2W > 1L`, `0` severe losses** | **PASS** |

Combined across BOTH matched fresh `Wafer` experiments (`12q` Stage 18F.2 + `60q` Gate 3), **`B5` beat fresh `A` on both cohorts (`+0.0153` on 12q, `+0.0111` on 60q)** with **zero answer regressions** across all 70 unique evaluated questions!

---

## 4. Budget Accounting
- **Authorized sequential hard cap:** `$0.210000`
- **Confirmed spend (114 new requests):** **`$0.105858`** (50.4% of cap; **`$0.104142` unused**)
- **Outstanding reservations / retries / planner / vision calls:** `$0.000000` / `0` / `0` / `0`
- **Cumulative Stage 18 total spend (all 4 live sub-stages: `18B.1` + `18F` + `18F.2` + `18-60q`, 189 completed requests):** **`$0.172226`** (`$0.000000` outstanding).
