# Option C campaign completion

**Status: COMPLETED** ? frozen and authorized evaluation phases completed. This is a development evaluation, not a Kaggle leaderboard result. No Kaggle submission, push, or deployment occurred.

## Historical failures and budget

Requests #2094 (q153/X, $0.009649154) and #2104 (q434 planner, $0.000877192) remain `ACCEPTED_UNRECONCILED`. Their combined $0.010526346 liability remains accounted for. The separately authorized $0.010526346 campaign-scoped SharedBudget capacity extension was recorded append-only; it is not provider credit and does not settle either liability.

The proof phase resumed using its exact existing $0.580190208 reservation. The runner now validates and reuses that same immutable hold exactly once. It does not needlessly reserve it again. The amended campaign ceiling remains $2.00 hard / $1.95 working.

- Campaign exposure: **$0.065327820**
- Remaining campaign authorization: **$1.934672180**
- Physical requests: **81** = 24 planners + 49 unique answer requests + 8 proof requests
- Unresolved campaign request entries: **0**
- Proof phase actual cost: **$0.018503476** (8 requests, two per selected abstention)
- SharedBudget remaining working capacity: **$0.683102219**; remaining hard capacity **$0.883102219**
- Accepted historical liabilities still carried: **$0.010526346**

## Retrieval results

| Arm | Correct | Accuracy | Citation F1 | Official Score | False abstentions | Incorrect nonblank |
|---|---:|---:|---:|---:|---:|---:|
| B | 19/24 | 0.7917 | 0.7361 | 0.7910 | 4 | 1 |
| BD | 20/24 | 0.8333 | 0.7625 | 0.8275 | 4 | 0 |
| BF | 20/24 | 0.8333 | 0.7625 | 0.8275 | 4 | 0 |

BD recovered q430 from abstention to the correct value. q468 lost citation score while keeping its correct answer; q576 improved citation score; q220 changed from an incorrect nonblank in B to abstention in BD. Paired official row outcomes: BD won 2, lost 1, tied 21 versus B. The frozen rule selects **BD as the experimental retrieval winner**, not as a production promotion.

BF exposed nine source-verified relation rows for q496. No incremental answer or Official Score benefit appeared: BF matched BD on all 24 questions. This result applies to the frozen cohort and bounded table adapter; it does not establish that table retrieval is generally ineffective.

## Proof ablation

| Proof policy | Correct | Accuracy | Citation F1 | Official Score | False abstentions | Incorrect nonblank |
|---|---:|---:|---:|---:|---:|---:|
| P0 ? BD native-only | 20/24 | 0.8333 | 0.7625 | 0.8275 | 4 | 0 |
| P1 ? proof only after explicit abstention | 20/24 | 0.8333 | 0.7833 | 0.8317 | 3 | 1 |

P1 ran only on q516, q482, q220 and q565. It kept accuracy at 20/24, lowered false abstentions from 4 to 3, but introduced one incorrect nonblank answer at q220. Its small Official Score lift came without an accuracy gain and alongside the unsafe answer. Therefore P1 is **not selected**; P0 is selected for this experimental retrieval comparison. The actual current production candidate behavior is unchanged; its distinct normal proof path was outside this frozen P1 authorization and is listed as a submission-readiness limitation.

## Final local candidate

The local candidate remains **B** and was not modified. Current SHA-256: `2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724`. BD remains experimental pending broader confirmation. The unchanged scorer SHA-256 is `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.

## Validation and artifacts

Focused campaign, budget, submission serialization, production-environment and Stage 9 contract tests: **112 passed**. No provider requests occurred during these checks. The final receipt records artifact fingerprints and exact accounting.

- [Run protocol](protocol.json)
- [Native official scores](OFFICIAL_SCORES.json)
- [Table opportunity audit](TABLE_OPPORTUNITY_AUDIT.json)
- [Proof scores](proof_phase/OFFICIAL_SCORES_P1.json)
- [Proof execution receipt](PROOF_PHASE_RECEIPT.json)
- [Completion receipt](CAMPAIGN_COMPLETION_RECEIPT.json)
- [Submission readiness assessment](SUBMISSION_READINESS_ASSESSMENT.md)

Reproduce focused checks from the workspace root:

```powershell
Set-Location E:\GPU154_Export\WattBot2026
.step5-local-env\Scripts\python.exe -m pytest tests\test_campaign_proof_phase.py tests\test_campaign_phasewise_resume.py tests\test_api_budget.py tests\test_submission.py tests\test_production_environment.py tests\test_stage9_answer_contract.py -q
```
