# Native20 evaluation: BD_C2 vs BD_C2_V vs BD_C2_F_V

**Runs:**
- `native20_594263ff_754f7500` (parent): planners and the first 3 answers; stopped at a provider connection reset.
- `native20c_9a3eef17_3f534b73` (user-authorised continuation with one retry): the remaining answers, prediction freeze and scoring.

**Unchanged from the earlier native A vs BD_C2 run:**
- model `deepseek/deepseek-v4.1-flash-1017` on Wafer, no fallback;
- temperature 0, reasoning off, max 4,096 output tokens;
- the Stage 9 answer contract, citation normalisation, serializer and official `Score.py` (sha `73f3099a`).

**Freeze order:** predictions were frozen before any label was read (`PREDICTION_FREEZE.json`: `labels_accessed: false`).

## Cohort results (reported separately)

**Untouched (n = 16)**

| Config | Official Score | Correct | Citation P / R / F1 | False abstentions | Incorrect non-blank |
|---|---|---|---|---|---|
| BD_C2 | 0.8344 | 13/16 | 0.875 / 0.875 / 0.875 | 2 | 1 |
| BD_C2_V | 0.8344 | 13/16 | 0.875 / 0.875 / 0.875 | 2 | 1 |
| BD_C2_F_V | 0.8344 | 13/16 | 0.875 / 0.875 / 0.875 | 2 | 1 |

**Diagnostic (n = 4)**: q222, q469, q565, q511.

| Config | Official Score | Correct | Citation F1 | False abstentions |
|---|---|---|---|---|
| BD_C2 | 0.2875 | 1/4 (q469) | 0.25 | 3 |
| BD_C2_V | 0.525 | 2/4 (q469, q565) | 0.50 | 2 |
| BD_C2_F_V | 0.525 | 2/4 (q222, q565) | 0.50 | 2 |

**Caution.** 13/16 on 16 untouched questions is a small-sample observation. It does **not** establish a population accuracy of 81% (or any figure). A 95% binomial interval on 13/16 is roughly 0.54–0.96.

## Paired outcomes (official row score)

| Pair | Untouched: W / L / T | Diagnostic: W / L / T |
|---|---|---|
| BD_C2_V vs BD_C2 | 0 / 0 / 16 (all 16 requests byte-identical) | 1 (q565) / 0 / 3 |
| BD_C2_F_V vs BD_C2_V | 0 / 0 / 16 (15/16 requests differ) | 1 (q222) / 1 (q469) / 2 |
| BD_C2_F_V vs BD_C2 | 0 / 0 / 16 | 2 (q222, q565) / 1 (q469) / 1 |

- **Official Score changes without a correctness change:** none. Every tie has a row delta of exactly 0.
- **Untouched failures, the same in all three configs:**
  - q088: false abstention;
  - q566: false abstention;
  - q387: answered "yes" where the gold is `1` (boolean serialisation).
- **Evidence coverage** (document-level probe): identical across configurations in both cohorts.
  - Untouched: 7 answer-evidence-in-request, 4 partial, 4 document-only, 1 insufficient.

## Attribution of every changed answer (`MANUAL_CHANGE_ATTRIBUTION.json`)
| Question | Change | Origin |
|---|---|---|
| q565 | BD_C2 abstained → V and F_V answered 1.970 (correct) | **Vector evidence** (Stage 12 scoped figure tie); reproduced by an independent dispatch under F_V |
| q222 | V abstained → F_V answered 24.7 (correct) | **Lexical fusion**: the judged gao2025 table node enters the request only under F_V |
| q469 | V correct (0) → F_V abstained | **Model reasoning under a changed context.** Both operand sentences remain in the F_V request; fusion swapped 3–7 supplements. Not an evidence loss. Stochasticity cannot be separated (different requests, single samples) |

No change originated from citation behaviour.

## q516: is F1's offline gain incremental after full C2?
**No.**
- The full-C2 BD_C2 request (R0) already contains the gold answer literal (64), with the same gold-quote coverage (0.833) as F1.
- F1 adds only the judged sentence's text.
- The one independent offline gain behind selecting F1 is therefore redundant once C2 runs, consistent with BD_C2 answering q516 correctly in the earlier native run.

## Selection (pre-declared rule, applied without change)
> Adopt BD_C2_F_V only if, on the 16 untouched questions, it has no official row-score regressions against BD_C2_V and at least one row-score gain; otherwise keep BD_C2_V, or BD_C2 if BD_C2_V regresses against BD_C2.

- **BD_C2_F_V vs BD_C2_V, untouched:** 0 gains, 0 losses → **not adopted**.
- **BD_C2_V vs BD_C2, untouched:** 0 losses (requests identical) → **BD_C2_V retained.**

**Selected development backbone: BD_C2_V.**

Its support is diagnostic only: q565, one fix. On the untouched cohort, figure ties never fired, so they had zero effect and zero cost there.

## Requests, tokens, latency, cost
| Item | Value |
|---|---|
| Logical answer slots | 60 |
| Distinct requests | 40 |
| Dispatched | 33 new + 3 in the parent |
| Reused from the earlier native run | 4 (byte-identical request + identical inference configuration; re-parsed and checked against the stored predictions) |
| Physical requests | 53 (16 planner + 37 answer, incl. 1 transport-failed) |
| **Total cost** | **$0.042784** |

- **Cost reconciliation:** the account debit since the pre-planner snapshot equals the sum of completed ledger charges exactly. The transport-failed entry 20 was not billed. The $0.20 cap was never approached.
- **Median request size:**
  - untouched: 196,084 B (BD_C2 / V) vs 196,061 B (F_V);
  - diagnostic: 174.6 KB / 176.6 KB / 176.9 KB.
- **Prompt tokens, untouched:** 689,622 (BD_C2 / V) vs 690,371 (F_V).
- **Mean latency:** 2.3–3.4 s per answer.

**Deduplication disclosure:** identical requests across configurations shared one response, so inference stochasticity between configurations is not measured.

**Execution incidents:**
- **EXECUTION_AMENDMENT_001 (parent):** the `questions/` directory was missing.
- **Provider connection reset on parent entry 20:** handled by the user-authorised continuation with one retry. The continuation's hard cap was $0.18, keeping the experiment total within $0.20.
