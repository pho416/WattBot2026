# Native CP 59-question stability: F1 results

## Scope and accounting

215/215 authorized fresh requests completed sequentially. The 59 questions have 295 observations: 80 previously saved exact pinned-body records and 215 fresh. q057 is excluded, not retried; its $0.008842312 unresolved reservation remains intact. Fresh actual settled cost **$0.155331900**; including the separate q057 liability, committed exposure **$0.164174212** against the authorized $0.35 cap. All 215 new response identities, hashes, Wafer provider, stop finish, usage and settled costs were reconciled against the frozen manifest/ledger; no missing fresh provider response IDs or unresolved new requests.

Fresh calls used 6,765,637 input, 78,922 billed output and 53,212 reasoning tokens; 4,911,232 input tokens were cache reads. Summed request latency 655.345 s; median 2.717 s.

## Aggregate and sensitivity

Equal-question-weighted native single-response distribution: answer accuracy **0.9254**, citation F1 **0.9009**, official weighted score **0.9243**. On excluding the 38 reused observations without provider response IDs, **257** observations remain across the same 59 questions: answer accuracy **0.9297**, citation F1 **0.9012**, weighted score **0.9275**. These two aggregates use equal question weight; samples within each question have equal weight. Historical request SHA is exact but no provider ID means independence is not established; backend revisions also remain unattested.

The five-sample descriptive strict-majority ensemble has accuracy **0.9492** and score **0.9429**. If no answer receives >2 votes, it takes the first frozen observation; 2 cases required fallback. It retains the selected response's citations. This is a post-hoc offline analysis, not an implemented/validated runtime selector. Per-question best observed (gold oracle) yields **57/59** with at least one scorer-correct answer and best-score mean **0.9579**; it is an unattainable-without-labels upper bound within these samples, not an expected model performance.

Across 59 cases, 10 show differing answer strings, 8 differing citation sets and 11 differing F1 scores. Two false abstentions occur on q252; the two genuine NA controls q061/q112 each abstained 5/5. q004 is correct 5/5 in this sample but its historical regression remains unwaived. q009 and q029 are wrong in all five against the scorer; q052 is correct 2/5 and q183 3/5. Scorer agreement does not settle ambiguous scientific evidence.

## Distribution across all 295 samples

| Official F1 weighted score | Count |
|---:|---:|
| 0.0500 | 7 |
| 0.1167 | 1 |
| 0.1500 | 5 |
| 0.2500 | 9 |
| 0.8000 | 5 |
| 0.8667 | 4 |
| 0.8800 | 1 |
| 0.9000 | 11 |
| 0.9143 | 1 |
| 0.9333 | 14 |
| 0.9600 | 1 |
| 1.0000 | 236 |

## Full per-question score distributions

All rows contain five exact-body observations. Citation sets are grounded document IDs; historical score is Jaccard only and is retained in the JSON samples. Counts refer to parsed answer_value and F1-based scores. `ensemble` is the five-observation post-hoc choice, not an extra call.

| qid | correct/5 | answer values (count) | citation F1 mean | F1 score distribution (count) | ensemble answer | oracle correct? | sensitivity n |
|---|---:|---|---:|---|---|---|---:|
| q004 | 5/5 | 40 (5) | 1.0000 | 1.00000000 (5) | 40 | yes | 4 |
| q008 | 5/5 | 0 (5) | 1.0000 | 1.00000000 (5) | 0 | yes | 4 |
| q009 | 0/5 | [117,129] (2); 123 (2); 123.5 (1) | 0.0000 | 0.05000000 (5) | [117,129] | no | 4 |
| q015 | 5/5 | 40000000 (5) | 1.0000 | 1.00000000 (5) | 40000000 | yes | 4 |
| q023 | 5/5 | 33.33 (5) | 1.0000 | 1.00000000 (5) | 33.33 | yes | 4 |
| q025 | 5/5 | 30 (5) | 0.8000 | 0.93333333 (3); 1.00000000 (2) | 30 | yes | 4 |
| q027 | 5/5 | 0 (5) | 1.0000 | 1.00000000 (5) | 0 | yes | 4 |
| q029 | 0/5 | 10 (5) | 0.5000 | 0.15000000 (5) | 10 | no | 4 |
| q032 | 5/5 | [10,50] (5) | 1.0000 | 1.00000000 (5) | [10,50] | yes | 4 |
| q052 | 2/5 | 2.907 (3); 2.9 (2) | 1.0000 | 0.25000000 (3); 1.00000000 (2) | 2.907 | yes | 4 |
| q056 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 4 |
| q061 | 5/5 | is_blank (5) | 1.0000 | 1.00000000 (5) | is_blank | yes | 5 |
| q086 | 5/5 | 0 (5) | 0.0000 | 0.80000000 (5) | 0 | yes | 5 |
| q097 | 5/5 | 5600000000 (5) | 1.0000 | 1.00000000 (5) | 5600000000 | yes | 5 |
| q104 | 5/5 | 1.33 (5) | 1.0000 | 1.00000000 (5) | 1.33 | yes | 4 |
| q108 | 5/5 | 74 (5) | 1.0000 | 1.00000000 (5) | 74 | yes | 4 |
| q112 | 5/5 | is_blank (5) | 1.0000 | 1.00000000 (5) | is_blank | yes | 5 |
| q134 | 5/5 | [6,7] (5) | 0.8600 | 1.00000000 (3); 0.90000000 (1); 0.96000000 (1) | [6,7] | yes | 4 |
| q137 | 5/5 | 14.1 (2); 14 (2); 14.0 (1) | 1.0000 | 1.00000000 (5) | 14.1 | yes | 4 |
| q138 | 4/5 | electricity generation (4); electricity (1) | 0.3333 | 0.86666667 (4); 0.11666667 (1) | electricity generation | yes | 5 |
| q149 | 5/5 | 7.14 (5) | 1.0000 | 1.00000000 (5) | 7.14 | yes | 4 |
| q150 | 5/5 | [304,360] (5) | 0.5143 | 0.91428571 (1); 0.90000000 (4) | [304,360] | yes | 4 |
| q153 | 5/5 | 15 (5) | 1.0000 | 1.00000000 (5) | 15 | yes | 5 |
| q156 | 5/5 | 1.45 (3); 1.44 (2) | 0.5667 | 0.90000000 (3); 0.93333333 (2) | 1.45 | yes | 4 |
| q171 | 5/5 | 100000 (5) | 0.6667 | 0.93333333 (5) | 100000 | yes | 4 |
| q175 | 5/5 | 0.10 (5) | 1.0000 | 1.00000000 (5) | 0.10 | yes | 5 |
| q176 | 3/5 | transparency and accountability (3); public oversight and market responses (1); transparency and accountability, and the potential for public oversight and market responses (1) | 1.0000 | 1.00000000 (3); 0.25000000 (2) | transparency and accountability | yes | 5 |
| q183 | 3/5 | 2.907 (3); 2.9 (2) | 1.0000 | 1.00000000 (3); 0.25000000 (2) | 2.907 | yes | 4 |
| q189 | 5/5 | 1.59 (5) | 1.0000 | 1.00000000 (5) | 1.59 | yes | 5 |
| q190 | 5/5 | CodeCarbon (5) | 0.5133 | 0.90000000 (3); 0.93333333 (1); 0.88000000 (1) | CodeCarbon | yes | 5 |
| q191 | 5/5 | Edward J. Markey (5) | 1.0000 | 1.00000000 (5) | Edward J. Markey | yes | 4 |
| q193 | 5/5 | 0.42 (5) | 1.0000 | 1.00000000 (5) | 0.42 | yes | 4 |
| q219 | 5/5 | 3 (5) | 1.0000 | 1.00000000 (5) | 3 | yes | 4 |
| q221 | 5/5 | 86.8 (5) | 1.0000 | 1.00000000 (5) | 86.8 | yes | 5 |
| q249 | 5/5 | 178.97 (5) | 1.0000 | 1.00000000 (5) | 178.97 | yes | 5 |
| q252 | 3/5 | is_blank (2); 4 (3) | 0.4000 | 0.05000000 (2); 0.93333333 (3) | 4 | yes | 5 |
| q264 | 5/5 | 4 (5) | 1.0000 | 1.00000000 (5) | 4 | yes | 4 |
| q266 | 5/5 | 1.5 (5) | 1.0000 | 1.00000000 (5) | 1.5 | yes | 4 |
| q272 | 5/5 | 95 (5) | 1.0000 | 1.00000000 (5) | 95 | yes | 4 |
| q293 | 3/5 | real income effect (3); income effect (2) | 1.0000 | 1.00000000 (3); 0.25000000 (2) | real income effect | yes | 5 |
| q324 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 5 |
| q326 | 5/5 | [1.2,4] (5) | 1.0000 | 1.00000000 (5) | [1.2,4] | yes | 4 |
| q334 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 4 |
| q390 | 5/5 | 6.7 (5) | 1.0000 | 1.00000000 (5) | 6.7 | yes | 4 |
| q392 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 5 |
| q410 | 5/5 | 2007 (5) | 1.0000 | 1.00000000 (5) | 2007 | yes | 4 |
| q415 | 5/5 | 75 (5) | 1.0000 | 1.00000000 (5) | 75 | yes | 4 |
| q416 | 5/5 | 0.002 (5) | 1.0000 | 1.00000000 (5) | 0.002 | yes | 4 |
| q425 | 5/5 | John Hennessy (5) | 1.0000 | 1.00000000 (5) | John Hennessy | yes | 5 |
| q444 | 5/5 | 90 (5) | 1.0000 | 1.00000000 (5) | 90 | yes | 4 |
| q451 | 5/5 | node and system (5) | 1.0000 | 1.00000000 (5) | node and system | yes | 5 |
| q471 | 5/5 | 1.3 (5) | 1.0000 | 1.00000000 (5) | 1.3 | yes | 5 |
| q474 | 5/5 | [29,49] (5) | 1.0000 | 1.00000000 (5) | [29,49] | yes | 4 |
| q499 | 5/5 | 7 (5) | 1.0000 | 1.00000000 (5) | 7 | yes | 4 |
| q515 | 5/5 | (15,14.6) (4); [15,14.6] (1) | 1.0000 | 1.00000000 (5) | (15,14.6) | yes | 4 |
| q529 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 5 |
| q541 | 5/5 | 8 (5) | 1.0000 | 1.00000000 (5) | 8 | yes | 4 |
| q555 | 5/5 | 2 (5) | 1.0000 | 1.00000000 (5) | 2 | yes | 4 |
| q574 | 5/5 | 1 (5) | 1.0000 | 1.00000000 (5) | 1 | yes | 5 |

## Artifacts and remaining validation

`STABILITY_59_F1_RESULTS.json` contains all 295 parsed/raw samples, per-question score/citation distributions, ensemble, oracle and sensitivity results. `STABILITY_59_EXECUTION_LEDGER.json` and `STABILITY_59_FRESH_RESPONSES.jsonl` retain all fresh request records. `PHASE_A_AND_B_REPORT.md` records offline Phase A and the separately budgeted, undisbursed ten Phase B requests. `GPU_INDEPENDENT_VALIDATION.md` records why the unchanged single-device Qwen pipeline could not run. The F1 scorer is `Score.py`; old 0.9234 Jaccard scores remain historical diagnostics only. No Phase B paid call or Stage 19 occurred.
