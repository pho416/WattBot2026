# M1 SCN matched screening results

72 of 72 requests completed sequentially. Fresh routing-pinned CP is the matched baseline. No historical responses were reused. Total settled cost: $0.100643160. The prior q057 reservation is separate and unchanged.

All three interventions fail the required positive-score and zero-control-regression gates. These results do not authorize combination or full evaluation. q004 historical regression remains unwaived. Citation metrics below are scorer-reference agreement, not a determination of semantic support.

| Arm | Official score | Answer accuracy | Citation P | Citation R | Citation F1 | False abstentions | Reasoning tokens | Cost USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 0.8235 | 0.8333 | 0.7963 | 0.8241 | 0.7963 | 0 | 7125 | 0.02409267 |
| M1_S | 0.7513 | 0.7222 | 0.8519 | 0.8241 | 0.8333 | 0 | 10433 | 0.02585515 |
| M1_C | 0.8207 | 0.8333 | 0.7593 | 0.8241 | 0.7815 | 0 | 8531 | 0.02490546 |
| M1_N | 0.6948 | 0.6667 | 0.7963 | 0.7685 | 0.7685 | 1 | 10381 | 0.02578988 |

## Paired per-question official score

| Question | A | S | C | N |
|---|---:|---:|---:|---:|
| q009 | 0.050 | 0.050 | 0.050 | 0.050 |
| q029 | 0.117 | 0.117 | 0.117 | 0.117 |
| q052 | 1.000 | 0.250 | 1.000 | 0.250 |
| q183 | 1.000 | 1.000 | 1.000 | 1.000 |
| q004 | 1.000 | 0.250 | 0.250 | 0.250 |
| q176 | 0.250 | 0.250 | 1.000 | 0.250 |
| q189 | 1.000 | 1.000 | 1.000 | 1.000 |
| q221 | 1.000 | 1.000 | 1.000 | 1.000 |
| q252 | 0.900 | 1.000 | 0.900 | 0.050 |
| q264 | 1.000 | 1.000 | 1.000 | 1.000 |
| q410 | 1.000 | 1.000 | 1.000 | 1.000 |
| q451 | 1.000 | 1.000 | 1.000 | 1.000 |
| q061 | 1.000 | 1.000 | 1.000 | 1.000 |
| q112 | 1.000 | 1.000 | 1.000 | 1.000 |
| q025 | 0.900 | 1.000 | 0.900 | 0.900 |
| q138 | 0.840 | 0.840 | 0.840 | 0.840 |
| q150 | 0.867 | 0.867 | 0.850 | 0.900 |
| q190 | 0.900 | 0.900 | 0.867 | 0.900 |

## Gates and observations

- M1_S: score delta -0.0722; answer wins []; fresh-A correct-to-wrong ['q052', 'q004']; severe score regressions ['q052', 'q004']; historically correct CP questions now incorrect ['q004', 'q176'].
- M1_C: score delta -0.0028; answer wins ['q176']; fresh-A correct-to-wrong ['q004']; severe score regressions ['q004']; historically correct CP questions now incorrect ['q004'].
- M1_N: score delta -0.1287; answer wins []; fresh-A correct-to-wrong ['q052', 'q004', 'q252']; severe score regressions ['q052', 'q004', 'q252']; historically correct CP questions now incorrect ['q004', 'q176', 'q252'].

All arms preserved both NA cases q061/q112. N introduced one false abstention on q252; it said the evidence did not establish the 2024 average. S and N changed q052 from 2.9 to 2.907; every intervention changed q004 from 40 to 40.1. q183 remained 2.907 in all arms. q009 and q029 remained scorer-incorrect in all arms. C changed q176 from the baseline’s longer answer to "transparency and accountability", a scorer-correct answer. C added scorer-unnecessary references on q150 and q190. No causal claim about source support follows solely from the scorer.

The pre-run estimate used the public model-template input counts and the mean of 27 comparable Wafer billed completion counts (335.963, including reasoning). Expected cost was $0.09026946 and the 10% buffered estimate was $0.09929640. The separate per-request reservation was $0.041844736. Actual cost and all response usages are recorded in the execution ledger and results JSON.
