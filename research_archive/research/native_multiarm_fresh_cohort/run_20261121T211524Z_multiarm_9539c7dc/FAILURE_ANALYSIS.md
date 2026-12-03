# Paired outcome review

Per-question outputs and scorer results are in `PAIRED_COMPARISON.csv`. Answer changes are reported without attributing causality from answer movement alone. Inspect each row against `PROMPT_AND_EVIDENCE.jsonl` and the archived raw response. A table benefit is evaluable only for questions where authenticated partial relations appear in F/G prompt-visible evidence; otherwise F/G are request-identical to their base arm for that row. Document-level citation matching does not establish claim-level support.
## Measured paired outcomes (12-question local development cohort)

The unchanged scorer was `Score.py` SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`, matching `MULTIARM_OFFICIAL_SCORES.json`. Prediction freeze preceded label access.

| Arm | Correct | Accuracy | Citation F1 | Official Score | False abstentions | Incorrect nonblank |
|---|---:|---:|---:|---:|---:|---:|
| A_native | 8/12 | 0.6667 | 0.6667 | 0.683333 | 4 | 0 |
| D_P | 8/12 | 0.6667 | 0.8333 | 0.716667 | 2 | 2 |
| E_P | 7/12 | 0.5833 | 0.7500 | 0.637500 | 3 | 2 |
| F_P | 8/12 | 0.6667 | 0.8333 | 0.716667 | 2 | 2 |
| G_P | 7/12 | 0.5833 | 0.7500 | 0.637500 | 3 | 2 |

Paired official row-score wins/losses/ties versus A were D: 2/1/9, E: 3/2/7, F: 2/1/9, G: 3/2/7. E versus D was 1/2/9; F versus D was 0/0/12; G versus E was 0/0/12. Row-score wins from citation credit do not necessarily represent answer correctness gains.

Answer changes relative to A:

- `q460`: A `rebound effects` was scorer-correct. D/F answered `rebound effects inducing new consumption` and were wrong; E/G abstained and were wrong. Added context coincided with regression, but this single generation does not establish causality.
- `q289`: A/D/F answered `geographic region` correctly; E/G abstained. This is a set-selection regression in this run; the underlying reason remains uncertain.
- `q536`: A abstained; D/E/F/G answered `702.06` correctly. This is the sole baseline-to-hybrid correctness recovery.
- `q469`: A/D/F abstained; E/G emitted `False`, which was incorrect despite citation credit. This is an incorrect nonblank answer, not a correctness win.
- `q355`: A abstained; D/E/F/G emitted incorrect `False`. Citation credit raised the official row component, while answer accuracy remained incorrect.
- Other seven questions had the same scorer outcome across all arms.

F added verified table relations in only `q031` (10 relation records) and `q511` (3); G exposed 10 and 1 respectively. Both questions' answers were unchanged from their corresponding base arms: q031 remained correct at `200`; q511 remained abstained. Thus table structure reached model-visible context, but this cohort showed no measured answer-quality gain from it. F's request/prediction was identical to D for 10 questions; G was identical to E for 10. Those rows reuse the exact response and are not independent generations.

No claim is made that document-valid citations prove claim-level scientific support. The likely mechanisms for q460/q289/q469/q355 remain unknown without further source-level causal evaluation; no post-result tuning was performed.
