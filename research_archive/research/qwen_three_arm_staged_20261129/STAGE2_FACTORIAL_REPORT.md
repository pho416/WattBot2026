# Frozen three-arm factorial: completed diagnostic

**Decision: HOLD.** Stage 2 completes the original analysis; it does not waive any Stage 1 native gate failure or authorize promotion. C's higher Stage 1 candidate oracle did not translate to a gain over original CP under E5: C2 scores .745833 versus A2 .762500. C2 exceeds B2 by .187500, largely because B2 selects a scorer-rejected q176 fallback, but all results are from four exposed development questions with small candidate streams. Semantic dependency closure was accepted only for this diagnostic.

## Collection and cost

The original 36 Stage 1 candidates were preserved in chronological order. Stage 2 used **9** additional physical requests, stopping completed streams as soon as an exact value reached three votes and using a maximum of five per stream. All 45 requests completed with provider IDs and `stop`; no retries, uncertain calls, new questions, Qwen inference or policy changes. Stage 1 cost $0.027998528 and Stage 2 cost $0.005653968, for **$0.033652496** new actual spend. Cumulative commitment is **$0.299816644** under the $0.350 cap; **$0.050183356** remains. The $0.008842312 q057 liability is included once in the prior commitment. A full-context reservation of $0.041844736 was applied before every call and settled to actual cost. See [ledger](EXECUTION_LEDGER.json).

## Native and E5 results

Native metrics use exactly the first three chronological samples per arm; E5 metrics use the actual consumed prefix and the original selected response/citations. Equal weight is given to each question. Candidate oracles use gold to choose the best intact candidate, cannot be deployed, and never inspect unobserved later responses. Native oracle uses the first three samples; E5 oracle uses the consumed prefix. Consistency is the most frequent exact value divided by the number of consumed samples, averaged over questions.

| Configuration | Official | Answer accuracy | Citation P / R / F1 | Answerability | False abstentions | Candidate oracle | E5 prefix selection loss |
|---|---:|---:|---|---:|---:|---:|---:|
| A1 original native | .700000 | .666667 | .750000 / .750000 / .750000 | 1 | 0 | .762500 | — |
| B1 binary native | .629167 | .583333 | .666667 / .791667 / .708333 | 1 | 0 | .770833 | — |
| C1 score-aware native | .754167 | .750000 | .666667 / .791667 / .708333 | 1 | 0 | .958333 | — |
| A2 original E5 | .762500 | .750000 | .750000 / .750000 / .750000 | 1 | 0 | .762500 | .000000 |
| B2 binary E5 | .558333 | .500000 | .625000 / .750000 / .666667 | 1 | 0 | .958333 | .400000 |
| C2 score-aware E5 | .745833 | .750000 | .625000 / .750000 / .666667 | 1 | 0 | .958333 | .212500 |

Native false abstention count is across its 12 observations; E5 count is across four selected outputs. None occurred. Mean native exact consistency A/B/C is .833333/.666667/.833333; the consumed-prefix values are reported per question below. The measured oracle-selection gaps are score gaps, not claims that a gold-independent selector exists.

| Comparison | Native difference | E5 difference | Interaction: E5 difference minus native difference |
|---|---:|---:|---:|
| Binary promotion B−A | −.070833 | −.204167 | −.133333 |
| Incremental ranking C−B | +.125000 | +.187500 | +.062500 |
| Total reranking C−A | +.054167 | −.016667 | −.070833 |

Aggregation change E5 minus fixed-three native is A +.062500, B −.070833, C −.008333. These interaction figures also reflect sampling and different selection/consumption, not evidence of a causal mechanism or generalization.

## Question-level E5 and candidate selection

| Q | A2 / B2 / C2 score | A / B / C calls used | Prefix oracle A / B / C | Selection loss A / B / C | Exact consistency A / B / C |
|---|---|---|---|---|---|
| q009 | .05 / .05 / .05 | 4 / 5 / 4 | .05 / .90 / .90 | 0 / .85 / .85 | 3/4 / 2/5 / 3/4 |
| q176 | 1 / .25 / 1 | 5 / 5 / 4 | 1 / 1 / 1 | 0 / .75 / 0 | 3/5 / 2/5 / 3/4 |
| q052 | 1 / 1 / 1 | 3 / 3 / 3 | 1 / 1 / 1 | 0 / 0 / 0 | 3/3 each |
| q025 | 1 / .933333 / .933333 | 3 / 3 / 3 | 1 / .933333 / .933333 | 0 / 0 / 0 | 3/3 each |

On q009, C's first answer 119.5 is scorer-correct (.90); three later identical `[117,129]` values win at k=4 (.05). This is wrong-answer exact consensus against the benchmark, not evidence that the alternative household benchmark lacks scientific plausibility. B contains the same .90 candidate but reaches no three-vote majority at five, so the frozen first-response fallback selects 123 (.05). A's consumed candidates are all scorer-rejected. The q009 B/C score-selection loss is .85 each.

On q176, B has several exact serializations of extended transparency/oversight answers; no value reaches three votes. A scorer-accepted answer appears on response 5 but fallback selects response 1 (.25), a .75 selection loss. This is exact-value fragmentation and fallback; scorer rejection does not independently establish the longer formulations are scientifically false. A reaches its correct third vote at response 5; C does so at response 4. Complete ordered values and citations are retained in [scored results](OFFLINE_EVALUATION_RESULTS.json).

The only gain in candidate oracle from newly observed Stage 2 responses is B's q176: .25 to 1.00 (response 5), contributing **.1875** to B's equal-question mean oracle; the other streams have no increase relative to their first-three candidate oracle. This is headroom from responses actually observed before each policy stopped, not a claim about unobserved fifth samples. Full five-response counterfactual pools do not exist for early-stopped streams.

## Regressions and citations

B2−A2 regresses q176 by .75 and q025 by .066667. C2−A2 regresses q025 by .066667. C2−B2 improves q176 by .75 and has no score regression. q009 and q052 tie across all E5 arms. The predeclared native gate failures and individual matched-sample regressions remain documented in the unchanged [Stage 1 report](STAGE1_RESULTS_REPORT.md).

For q025 all selected answers are 30. A cites `luccioni2025a` only; B and C also cite `wu2021b`, reducing benchmark citation F1 from 1 to 2/3. The existing [answer-conditioned citation audit](../e5_answer_conditioned_citation_audit_20261128/ANSWER_CONDITIONED_CITATION_REPORT.md) found Luccioni directly states the corporate PPA share, whereas Wu discusses renewable-energy capacity, a related but different measure. This establishes a scope mismatch for the requested direct claim and a benchmark extra-reference penalty; it does not prove that every statement in the Wu source is scientifically unsupported. The E5 choice preserves each selected response's citations without union or repair.

The historical q004 regression remains unwaived and q150 remains a fail-closed no-op. No further experiment is initiated.
