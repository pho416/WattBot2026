# q009 score-aware C with adjacent denominator

The authorized diagnostic completed five calls. The first three answers were all benchmark-accepted and used the residential-household denominator, versus one of three under historical original C. Their exact answer strings differed, so E5 did not reach three votes and selected the first response by its unchanged five-response fallback. This is promising evidence for investigating operand locality, but not evidence of improved exact-answer consistency or a causal effect: the comparison uses one exposed question, small samples, and historical controls.

The request was the frozen C-plus-denominator body, canonical SHA-256 `8406033dcdbe302552a41310f7c70ae81bb2361476f6a1de9b45976ed0ad810c`, wire SHA-256 `409351ec67c98def1011f7eca4ee970bc7b8f6130750f27998094b24dbab353d`. The existing Jegham training numerator stayed at block 3, and the residential denominator moved from C block 39 to 4. All other evidence kept relative order. Source tags, block bytes and multiplicity, fixed separators and protected regions were validated. Existing semantic dependency closure remains unverified.

## Chronological new responses

| Sample | Answer | Citations | Benchmark answer correct | Citation P / R / F1 | Official | Explanation's operand choice |
|---|---|---|---|---|---:|---|
| 1 | 119.3 | jegham2025 | yes | 1 / .5 / .667 | .933333 | Jegham 1,287 MWh ÷ (377,685 MWh / 35,000 households/year) |
| 2 | 119.5 | chen2025grid, jegham2025 | yes | .5 / .5 / .5 | .900000 | Chen 1,290 MWh ÷ same Jegham household denominator |
| 3 | 119 | chen2025grid, jegham2025 | yes | .5 / .5 / .5 | .900000 | Chen/Jegham approximately 1,290/1,287 MWh ÷ same denominator; rounded |
| 4 | [117,129] | chen2025grid, wpf2026 | no | 0 / 0 / 0 | .050000 | Chen 1,290,000 kWh ÷ WPF 10,000–11,000 kWh/year for single-family homes |
| 5 | 119.5 | chen2025grid, jegham2025 | yes | .5 / .5 / .5 | .900000 | Chen 1,290 MWh ÷ same Jegham residential denominator |

These are the model's saved visible explanations; they establish the operands it stated, not a verified account of its hidden decision process. The Jegham household equivalence appears in a GPT-4o inference comparison, so using it as a denominator for GPT-3 training is a derived cross-context calculation. The WPF single-family range is a narrower, source-grounded benchmark; rejection by the scorer does not make it scientifically invalid. Shehabi's approximate average-household benchmark is another plausible interpretation. The question does not specify a unique household population, source year, precision or scalar/range.

First-three native accuracy **3/3**, official **.911111**, citation precision/recall/F1 **.666667/.5/.555556**, best-of-three intact-candidate oracle **.933333**, exact-answer consistency **1/3**, false abstentions **0**. The fixed-three native metrics do not include samples 4 and 5. Over all five, 119.5 occurs twice and each other exact value once; no answer has three exact votes. E5 therefore stops at 5 and selects the first **119.3**, citations `[jegham2025]`, official **.933333**, citation F1 **.666667**. Its consumed-prefix oracle is .933333 and selection loss is 0 for these observed candidates.

## Historical q009 references

These are previously collected controls, not contemporaneously matched to the new calls. A and score-aware C are the original factorial streams; whole-block B is the separate later broad-experiment arm, not factorial binary V2. Native metrics always use the first three. E5 for whole-block B is unfinished and is not inferred.

| Stream | First-three chronological answers; citations | Accuracy | Official | Citation P / R / F1 | Exact consistency | Best-of-three oracle | E5 |
|---|---|---:|---:|---|---:|---:|---|
| Original CP A | [117,129] (Chen+WPF), [117,129] (Chen+WPF), 123 (Chen+Shehabi) | 0/3 | .050 | 0 / 0 / 0 | 2/3 | .050 | k=4, [117,129], .050 |
| Original score-aware C | 119.5 (Chen+Jegham), [117,129] (Chen+WPF), [117,129] (Chen+WPF) | 1/3 | .333333 | .166667 / .166667 / .166667 | 2/3 | .900 | k=4, [117,129], .050 |
| Previous whole-block B | 123 (Chen+Shehabi), 119.3 (Jegham+Chen+Abera), 119.3 (Jegham) | 2/3 | .621111 | .444444 / .333333 / .355556 | 2/3 | .933333 | unfinished after 3 |
| C-plus-denominator | 119.3 (Jegham), 119.5 (Chen+Jegham), 119 (Chen+Jegham) | 3/3 | .911111 | .666667 / .5 / .555556 | 1/3 | .933333 | k=5, 119.3, .933333 |

Original C's fourth value was [117,129] (Chen+WPF); original A's fourth was also [117,129] (Chen+WPF). All answers, citations and scores are in the existing factorial evaluation and new [scored results](DIAGNOSTIC_RESULTS.json). q025's previously completed original CP/C-minus-Wu identity comparison is unchanged: original A's three 30 answers cite Luccioni only and score 1/F1 1; original C's three 30 answers cite Luccioni plus Wu and score .933333/F1 .666667. C-minus-Wu is byte-identical to A, so its observations are reused and it does not isolate Wu's causal effect.

## Budget and decision

Five provider calls completed with verified `stop` responses and actual costs **.001684124, .000702712, .000670712, .000767212, .000789212 USD**, totaling **USD 0.004613972**. The starting commitment of USD 0.341334648 was reconciled against prior ledgers, including q057's USD 0.008842312 liability exactly once. Current cumulative commitment is **USD 0.345948620**, under the experiment-specific USD 0.400 cap. Each request's USD 0.041844736 conservative reservation was checked and settled before the next; no retry, uncertain call or cap increase occurred. [Execution ledger](EXECUTION_LEDGER.json).

The three initial outputs all stated the Jegham denominator and were scorer-accepted, which is associated with the closer arrangement; the later fourth output still used the competing WPF range. Even the first three accepted answers fragmented as 119.3, 119.5 and 119, so numerical/serialization consistency did not improve in exact-vote terms. This single historical comparison supports further investigation of operand locality, not production use, a general sorting rule, or any waiver of existing failed gates. No additional experiment has been initiated.
