# Final decision

## Result

The paid matched native-only experiment completed all 20 questions for each answer model. Both arms used the same control-model planner, native retrieval result, evidence packet IDs and answer prompt for every question. No Scientific Proof LLM was called.

| Metric | DeepSeek control | GPT-5.6 Luna treatment |
|---|---:|---:|
| Official Score | 0.6450 | 0.5725 |
| Answer Accuracy | 0.6000 (12/20) | 0.5500 (11/20) |
| Citation F1 | 0.7250 | 0.5500 |
| NA component | 1.0000 | 1.0000 |
| False abstentions | 5 | 9 |
| Incorrect nonblank answers | 3 | 0 |
| Answer-model cost | $0.023876996 | $0.079805775 |

Total actual experiment cost, including 20 shared planners and the previously completed q209 requests, was USD $0.104332655. There were 60 completed physical requests, 57 dispatched in the final run and 3 hash-verified q209 requests reused without redispatch.

## Treatment changes

- q170: changed a correct `Contaminants` answer into an abstention; this was a confirmed scorer regression.
- q284, q432 and q214: replaced incorrect nonblank control outputs with abstentions. This removed incorrect nonblank outputs but did not produce correct answers; all three became false abstentions under the official labels.
- q085: both answers scored correct (`53.6` and `53.625`) with the same citation. This experiment did not authenticate original table-header/cell association.
- q215: both scored correct with the same citation, but treatment reversed the pair order (`[1.65,0.5]` vs `[0.5,1.65]`). The official scorer accepted both; the order-sensitive source meaning still deserves review.
- q470: both scored correct with the same citation; treatment retained the `+` qualifier (`19000+`).
- No question changed from scorer-incorrect to scorer-correct. One correct answer was lost. Treatment lowered overall Score by 0.0725 and Citation F1 by 0.1750.

## Decision

GPT-5.6 Luna did not outperform the current DeepSeek control on this exposed development cohort and does not merit a larger paid pilot against Scientific Proof on the present evidence. It produced fewer incorrect nonblank answers by abstaining more, but increased false abstentions and reduced citation F1. The different provider endpoints (Wafer for control, OpenAI Flex for treatment) are also a comparison confound.

These native citations were validated for membership in retrieved document IDs, not independently for claim-level support. q085 and q215 therefore must not be described as scientifically source-verified solely from scorer success. The historical proof-only 0.7825 is a frozen-response diagnostic, not a matched live arm.

Remaining ledger authorization is USD $0.895667345 under the user’s $1.00 ceiling and USD $0.595667345 under the stricter $0.70 experiment allocation. No additional inference is authorized by this report.
