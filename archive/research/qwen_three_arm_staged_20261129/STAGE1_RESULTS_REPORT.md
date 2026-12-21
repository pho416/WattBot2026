# Three-arm Stage 1 results

**Decision: HOLD.** All 36 authorized native calls completed, but none of the three comparisons passed every predeclared necessary native gate. C exceeds B in mean official score on these four exposed development questions, driven by q176, but the improvement has positive net answer flips on only one question. Both reranked arms show the q025 control citation regression. No production promotion or complete E5 comparison is supported.

## Reservation and accounting

Live Wafer metadata confirmed context length 1,048,576, output capacity 943,718 (above the 8,192 requested), $0.036/M input and $0.50/M output, no per-request fee and the pinned `wafer/us` provider. The frozen 12 wire bodies range from 91,572 to 141,802 bytes, with identical byte length across arms per question. The retained conservative reservation covers the entire advertised input context plus maximum requested output: `1,048,576 × $0.000000036 + 8,192 × $0.0000005 = $0.041844736`. Previous smaller estimates used request-byte-based input approximations; this bound does not depend on treating bytes as token counts and was not weakened.

36/36 responses were completed with `stop` and provider IDs; there were no retries or uncertain calls. Actual new spend **$0.027998528**; cumulative committed **$0.294162676** of **$0.350**, leaving **$0.055837324**. The historical $0.008842312 q057 liability is included exactly once in the prior commitment. Stage 2 was not dispatched. Individual chronological responses and costs are preserved in [execution ledger](EXECUTION_LEDGER.json).

## Native results

These are equal-question means of three samples per arm. Citation measures use the official document-reference comparison, not independent evidence-support judgments. Exact consistency is the largest exact-value count / 3, averaged across questions. Oracle means pick the highest official score of the three original responses per question using gold; they are diagnostic upper bounds, not deployable selectors.

| Arm | Official | Answer accuracy | Citation P / R / F1 | Answerability | False abstentions | Exact consistency | Prefix candidate oracle | Oracle correct questions |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| A original CP | .700000 | .666667 | .750000 / .750000 / .750000 | 1.000 | 0 | .833333 | .762500 | 3/4 |
| B binary V2 | .629167 | .583333 | .666667 / .791667 / .708333 | 1.000 | 0 | .666667 | .770833 | 3/4 |
| C score-aware | .754167 | .750000 | .666667 / .791667 / .708333 | 1.000 | 0 | .833333 | .958333 | 4/4 |

| Comparison | Mean official delta | Mean answer accuracy delta | Mean citation F1 delta | Answer flips + / − | Necessary gates |
|---|---:|---:|---:|---|---|
| B−A | −.070833 | −.083333 | −.041667 | 1 / 2 | Fails positive score, two-question net flips, q025 control |
| C−B | +.125000 | +.166667 | 0 | 3 / 1 | Fails two-question net flips |
| C−A | +.054167 | +.083333 | −.041667 | 2 / 1 | Fails two-question net flips and q025 control |

All three satisfy the false-abstention and mean citation-F1 gates. The positive answer flips are matched by replicate number; they do not establish causal effects from four exposed questions and three samples. q025 has no answer correctness flip, but its −.066667 score change for both B−A and C−A exceeds the predeclared −.05 control limit: A always cited Luccioni alone (F1 1); B and C always added Wu (F1 .667). Prior source review associates Wu with a related but different measure; scorer reference mismatch alone is not proof of scientific invalidity.

## Questions, regressions and candidate availability

| Q | A / B / C mean official | Candidate oracle A / B / C | Exact consistency A / B / C | Key observations |
|---|---|---|---|---|
| q009 | .050 / .333 / .333 | .050 / .900 / .900 | 2/3, 1/3, 2/3 | B and C each produce one scorer-correct 119.5; A produces none. C's correct answer appears once and does not reach consensus. Different household benchmarks remain scientifically plausible. |
| q176 | .750 / .250 / .750 | 1 / .250 / 1 | 2/3, 1/3, 2/3 | B−A has two negative answer flips and −.500 score; C−B recovers two matched flips and +.500. Extended answer strings contain additional concepts and are scorer-rejected; scorer rejection alone does not prove scientific falsity. |
| q052 | 1 / 1 / 1 | 1 / 1 / 1 | 3/3 each | Every response gives scorer-accepted 2.9. |
| q025 | 1 / .933 / .933 | 1 / .933 / .933 | 3/3 each | Both B−A and C−A regress .066667 from extra citation, as above. |

C−B also has one negative answer flip on q009 replicate 3, offset by one positive flip on replicate 1; the three-sample mean is unchanged. C−A has one negative flip on q176 replicate 3, offset by a positive flip on replicate 2; its mean is unchanged. All parsed ordered answers, citations, components, per-question changes and gate calculations are in [offline results](OFFLINE_EVALUATION_RESULTS.json).

## Adaptive prefixes

q052 and q025 reach three identical values in every arm at k=3 and their E5 scores equal their native scores shown above. q009 and q176 do not complete E5 in any arm after three calls. Thus **6 of 12** streams have a complete E5 decision; there is no full-cohort E5 comparison or measured aggregation interaction yet. q009's C prefix contains a scorer-correct candidate with two identical copies of a different, scorer-rejected answer, demonstrating candidate availability without exact consensus; it does not establish what E5 would select at five. The current prefix-oracle and final selection loss cannot be substituted for the unknown E5 selection of unfinished streams. Any continuation requires separate authorization and, if authorized, must finish every unfinished arm in the frozen cohort subject to the unchanged hard cap.

The prepared [protocol](EXPERIMENT_PROTOCOL.md) preserves the frozen criteria and structural limitation. Semantic dependency closure was accepted only for this diagnostic, not certified for production. q004's historical regression remains unwaived; q150 remains a fail-closed no-op.
