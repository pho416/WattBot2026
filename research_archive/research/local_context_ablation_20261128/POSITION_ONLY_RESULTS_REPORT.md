# Position-only native M1 diagnostic

Exposed-development diagnostic. Frozen full CP source blocks were permuted only within their original placement segments; no evidence was removed. No context-reduction claim or promotion follows. The prior 156-call position/truncation preparation is closed without dispatch or promotion, and evidence-preserving reduction remains unestablished. q004's historical regression remains unwaived.

| Question | Full context correct / 5; answers | Position-only correct / 3; answers | Full mean official score | Position mean official score | Citation F1 full / position |
|---|---|---|---:|---:|---:|
| q052 | 2/5; 2.907, 2.907, 2.9, 2.907, 2.9 | 1/3; 2.9, 2.907, 2.907 | 0.550 | 0.500 | 1.000 / 1.000 |
| q029 | 0/5; 10, 10, 10, 10, 10 | 3/3; 17.4, 17.46, 17.2 | 0.150 | 1.000 | 0.500 / 1.000 |
| q183 | 3/5; 2.907, 2.907, 2.907, 2.9, 2.9 | 1/3; 2.9, 2.9, 2.907 | 0.700 | 0.500 | 1.000 / 1.000 |
| q004 | 5/5; 40, 40, 40, 40, 40 | 3/3; 40, 40, 40 | 1.000 | 1.000 | 1.000 / 1.000 |

All 12 new responses parsed successfully, finished with `stop`, and produced citation F1 1.0. q029's three new answers cite li2025b and amazon2023, in place of the baseline's talukder2026 and amazon2023. Their explanations use U.S. electricity water consumption of approximately 3.1/3.14/3.142 L/kWh and AWS's 0.18 L/kWh, and score correct under the original scorer's numerical comparison. The 3.142 value is present in the U.S. Average table under EWIF; 3.14 and approximately 3.1 are also stated in prose. This is a newly observed outcome relative to these five saved native observations, not proof that ordering alone caused the change or that every interpretation is unambiguous.

For q052 and q183, the two source representations 2.9 and 2.907 appear in both conditions. Their observed score changes overlap the native distribution and cannot establish an ordering effect with three vs five observations. The new q183 1/3 correctness versus historical 3/5 is a possible regression; q004 remained 3/3 compared with 5/5 historical. q029 3/3 versus 0/5 is consistent with ordering sensitivity, but historical samples and new inference were not interleaved and serving variability cannot be excluded. q004's historical unwaived regression record is unchanged.

All requests passed canonical and wire SHA-256 verification, exact block-permutation integrity, fallback-disabled Wafer routing, and price-ceiling checks; provider metadata at dispatch showed `wafer/us`, context 1,048,576, and rates $0.036/M input and $0.50/M output. Three focused tests passed, covering evidence integrity, duplicate/uncertain-request handling, and cap stops. The per-request reservation was $0.041844736; actual costs were settled sequentially. There were no retries or unresolved new reservations.

12 settled calls: **$0.010488840**; cumulative committed **$0.189134904** of $0.245, including q057's $0.008842312 liability once; remaining $0.055865096. The retained first response showed 26,036 billed input and 290 billed output tokens, including 158 reasoning tokens. Later calls benefited from provider input caching.

Raw responses, provider IDs and usage are preserved in `POSITION_ONLY_EXECUTION_LEDGER.json`; parsed per-response scores and values are in `POSITION_ONLY_RESULTS.json`. SHA-256s:

- `POSITION_ONLY_EXECUTION_LEDGER.json`: `774e9dab8d59fe15cf53307e10b6a7d66496080e58975635e94dd455a7f4f8cb`
- `POSITION_ONLY_RESULTS.json`: `b45becaa694b4a80a51379c259e7eabe0ecfc7b626bd998055d5a23c0b2c21a6`
- `POSITION_ONLY_CANDIDATES.jsonl.gz`: `661f995704fa5673ba23d989234c41923dbb952836935475a4f37f92defa132c`
- `POSITION_ONLY_SCHEDULE.json`: `85f539943417995a073f0d67faf52a399aee5f23b0046e4b968cd5f597de1d3a`
