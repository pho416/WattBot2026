# Official native Kohaku score comparison

Predictions were frozen before the selected development labels were read. The scorer is unchanged and its SHA-256 is recorded in the run receipt.

| Metric | Control: DeepSeek V4.1 Flash | Treatment: GPT-5.6 Luna |
|---|---:|---:|
| Official Score | 0.6450 | 0.5725 |
| Answer Accuracy | 0.6000 (12/20) | 0.5500 (11/20) |
| Citation F1 | 0.7250 | 0.5500 |
| NA component | 1.0000 | 1.0000 |
| False abstentions | 5 | 9 |
| Incorrect nonblank | 3 | 0 |
| Answer calls | 20 | 20 |

Shared planner calls: 20. Total experiment physical calls: 60. Total actual cost: $0.104332655.
The historical proof-only 0.7825 score is diagnostic context only and is not a matched live arm.
