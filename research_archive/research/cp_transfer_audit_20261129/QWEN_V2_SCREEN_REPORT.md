# Matched native-M1 screening: frozen CP original (A) vs Qwen-v2 whole-block promotion (P)

12 physical calls, frozen interleaved schedule (`QWEN_V2_SCREEN_SCHEDULE.json`), canonical native M1 config, no retries, all requests completed (none uncertain). Policy, scores, threshold, evidence content untouched. Dependency closure remains **unverified**; whole-block serialization integrity only. Historical responses were not used as substitutes.

**Spend.** Actual $0.012152152 (budget expectation $0.012–0.020). Committed $0.266164148 against cap $0.374011996, remaining $0.107847848. q057's $0.008842312 liability remains inside the prior committed total exactly once. Reservation per call was $0.0104 (above the hard per-call ceiling).

| | q029 A | q029 P | q004 A | q004 P |
|---|---|---|---|---|
| answers (rep 1,2,3) | 10, 10, 10 | 10, 10, 17.2 | 40.1, 40, 40 | 40, 40, 40 |
| accuracy | 0/3 | 1/3 | 2/3 | 3/3 |
| citation P / R / F1 (mean) | .50/.50/.50 | .67/.67/.67 | 1.0 | 1.0 |
| official score (mean) | 0.150 | 0.433 | 0.750 | 1.000 |
| false abstentions | 0 | 0 | 0 | 0 |
| cost | $0.00309 | $0.00328 | $0.00318 | $0.00261 |

Matched pairs: q029 one positive flip (rep 3), two ties; q004 one positive flip (rep 1), two ties; **0 negative flips**, 0 false abstentions, all parses valid. Prompt tokens identical between arms (41,854 and 29,089), so the reordering changed no input size.

**q029.** Both arms mostly chose the Talukder hydro-excluded 1.8 L/kWh measurement (ratio 10) with citations Talukder + Amazon. Only P rep 3 selected the Li U.S.-average 3.1 L/kWh operand (17.2, in the gold range [16.9,17.6], citing li2025b + amazon2023); it did not give the 17.46 value. So measurement selection improved in 1 of 3 samples and exact-answer agreement across samples is absent (10, 10, 17.2). The Talukder value is a plausible competing interpretation, not an error in itself.

**q004.** All six responses cite only luccioni2025c and give about 40 (A rep 1 gave 40.1). P gave 40 in all three; A's deviation was a single 40.1 sample, so the positive flip is consistent with baseline sampling variation as much as with reordering. The historical answer regression (unwaived) did not recur in either arm in these samples, but three samples cannot waive it, and no citation regression versus the baseline appeared. The unwaived status is unchanged.

**Limits.** Three samples per cell, two questions, one provider/model. No Exact Adaptive E5 performance is claimed. Latency was not recorded by the ledger. A positive screening result would not authorize promotion.

## Decision: HOLD
The direction is favourable (2 positive flips, 0 negative flips, no extra cost) but the evidence is inconclusive: q029's improvement appears in one of three samples and still contradicts the gold answer's exact value, the q004 gain is within baseline variance, and dependency closure is unverified. This neither supports REJECT nor justifies treating the policy as validated. A separate broader matched validation, followed by unchanged Exact Adaptive E5 validation, would be needed before any promotion, and requires separate authorization and budget.
