# Adapted SuRe selector (2026-12-04)

Code: `adapted.py`. Evaluation: `adapted_eval.py`, which writes `RESULTS.json`. Pool = historical final answer + native SuRe candidates, deduplicated.

## Design cohort (20 questions; also used to design the adaptation)
| Arm | Value | Official | Citation F1 | Exactly one correct | Wins / regressions vs S0 |
|---|---|---|---|---|---|
| S0 historical E5 | 13/20 | 0.7175 | 0.900 | 8/13 | — |
| S1 native SuRe over pool | 11/20 | 0.6492 | 0.933 | 6/13 | 1 / 3 (q052, q151, q191) |
| S2 question-conditioned validity + ranking | 13/20 | 0.7242 | 0.933 | 8/13 | 2 / 2 |
| S3 S2 + provenance-preserving summaries | **14/20** | **0.7617** | 0.933 | 9/13 | 3 (q011, q291, q441) / 2 (q151, q293) |

**Candidate oracle:** 18/20 (q432 and q281 have no correct candidate in the pool). 14 of the 20 questions have more than one candidate.

**Validity discrimination** ("True" rate on correct vs wrong candidates):
| Arm | On correct | On wrong |
|---|---|---|
| S1 | 13/13 | 20/22 |
| S2 | 11/13 | 15/22 |
| S3 | 10/13 | 11/22 |

**Order-inconsistent pairs:** S1 3/28, S2 4/28, S3 5/28.

**Regressions under S2/S3:**
- **q151:** "True" was chosen over "1". Gold encodes true as 1, so this is a form convention, not a semantic error.
- **q293:** the question asks for a "two-word term", and the selector chose "income effect". Gold is the three-word "real income effect". The selector followed the question literally; the gold label is inconsistent with it.

**Wins:**
- **q011:** a semantic fix.
- **q291, q441:** span conventions.

**Still wrong in every arm:**
- **q045:** 365 is in the pool but never selected.
- **q103:** evaporation is in the pool but never selected.
- **q432:** no correct candidate in the pool.

## Validation
Incomplete: the cap was reached. Only 2 questions finished (q072, q105), both with a single candidate, so the test is uninformative. q083, q365, q055 and q086 stopped at the cap; their completed calls are cached and resume at no cost.

The design limitation remains: all 7 historical exposed errors are in the design cohort, so validation can show only regressions.

## Cost
Provider-reported USD 0.143207 over 353 calls, within the 0.15 cap (`SHARED_CAP.json`).

## Decision
- S3 is the best arm on the design cohort: +1 value, +0.044 official score.
- This is evidence only on the questions used to design it, and its net gain is small. It is **not promoted**.
- No candidate produced; 0.904 is unchanged.

# Validation of frozen S3 (and S2), 2026-12-04
## Cohort (`build_val.py` → `VAL_COHORT.json`; `VAL_POOLS_B.json`)
Both were frozen before inference.

**Pools** for the 55 exposed questions outside the design cohort:
- Contents: historical answer + every saved candidate from earlier experiments.
- Fairness filter: a candidate is kept only if it came from the same context or its value is stated verbatim there.
- Size: at most 4 candidates.

**Result:**
- Only **13 mixed pools** exist; 9 of them are pure format variants.
  - 7 of those 9 are True/False vs 0/1.
- Plus 3 pools where every candidate is correct.
- The other 39 are single-candidate.

**The 25–30 target could not be met** from saved artifacts. The 44 other allowlisted questions have no saved production context, so using them would need retrieval regeneration. These validation questions are independent of the design cohort; 5 of them (q072, q083, q105, q365, q489) were first run in the stopped arbitrary-order pass.

**Extra preservation pools:** native SuRe generation on 35 single-candidate questions produced 19 multi-candidate pools. The budget covered S3 on only one of them (q055, preserved).

## Results (value accuracy against allowlisted gold)
| Set | Arm | Mixed-pool selection | Recovery | Regression | TAR (correct judged valid) | FAR (wrong judged valid) | Order-inconsistent |
|---|---|---|---|---|---|---|---|
| Design | S2 | 8/13 | 2/5 | 2/8 | 11/13 | 15/22 | 4/28 |
| Design | S3 | 9/13 | 3/5 | 2/8 | 10/13 | 11/22 | 5/28 |
| Validation | S2 | 5/13 | – | 8/13 | 15/15 | 12/13 | 1/14 |
| Validation | S3 | 4/14 | – | **10/14** | 15/18 | 10/15 | 1/18 |

**Validation overall (n=20):**
| Arm | Value | Official | Citation F1 |
|---|---|---|---|
| S0 | 20/20 | 0.9583 | 0.792 |
| S3 | 10/20 | 0.5817 | 0.783 |

**S3 validation results by wrong-candidate type (S3 correct / pools):**
- boolean format (True/False vs 1/0): 0/7;
- other format: 1/2;
- span convention: 0/1;
- semantic: 1/2 (q190 kept; q557 Raspberry Pi → Jetson Nano);
- measurement binding: 1/1 (q243).

**Without the boolean format cases** (mapping True/False to 1/0), S3 still has 3 regressions (q138, q507, q557) on 7 non-boolean mixed pools, with 0 possible recoveries.

## Decision: S3 not deployed. E5 is kept.
- **Design results:** +3 recoveries / −2 regressions.
- **Validation results:** 0 recoveries / −10 regressions (−3 even with booleans mapped to 1/0).
- **Provenance preservation did lower false acceptance:**
  - design: 15/22 (S2) → 11/22 (S3);
  - validation: 12/13 → 10/15.
- **Why that is not enough:** the validity check still accepts most wrong candidates, and question-conditioned ranking prefers literal question form ("True", "datacenter efficiency", the broader "electricity") over benchmark conventions.

**Candidate generation is the valuable part, and is kept as a finding:**
- design oracle: 18/20 (hist+SuRe);
- SuRe-generated candidates create multi-candidate pools on 19/35 single-candidate questions.

**Projected deployment cost** (test, 317 questions):
- native candidate generation: about USD 0.0012 per question;
- S3 on multi-candidate pools (about 55% of questions, k=2–3): about 0.003–0.005 each;
- total: about **USD 0.8–1.0**.

## Budget
- Committed USD 0.342817 of the 0.35 total. This includes 0.032 booked conservatively for killed workers.
- Provider-reported: 0.310817.
