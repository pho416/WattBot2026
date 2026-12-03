# Offline impact and cost estimates — no hidden test answers

Source-only replay over all317existing test traces:

- **28 changed**: original second-proof pool reconstructed and C adds original
  evidence packets under the fixed historical native/proof trajectory.
- **285 definitely unchanged in that replay**:164accepted first proofs never call
  recovery;121reconstructed recovery pools receive no new C packets.
- **4 unknown**: required source/proof trajectory missing. Never treated as unchanged.

[TEST_IMPACT.csv](./TEST_IMPACT.csv) records every ID, reason and changed packet
IDs. This is **not a forecast of28changed answers**. “Definitely” is conditional on
reusing the exact historical native/proof trajectory; rerunning fresh LLM/native
queries may independently change outputs. Raw initial-search candidates were not
invented or inferred from missing logs. C cannot certify the hidden test answers.

## Cohort-specific forecasts at the enforced uncached price ceilings

Use actual historical token counts for the affected cohort rather than assume
pilot cache-discounted bills transfer. Allow15%token/model variability,25%additional
physical attempts,10%margin. No new correctness gain assumed. Cached-native means
reuse preserved genuine native controls, not reuse a final answer under a changed
context. No rerun is authorized by these forecasts.

| Rerun option | Historical-token projection | With variability/retries/margin | Strict exposure bound | Bound +10%margin |
|---|---:|---:|---:|---:|
| 28demonstrably affected, reuse native controls | $0.104 | **$0.164** | $1.671 | $1.838 |
| 28affected, fresh native + proofs | $0.139 | **$0.219** | $3.341 | $3.675 |
| 32including unknown, fresh pipeline | $0.159 | **$0.252** | $3.818 | $4.200 |
| Clean full317fresh pipeline | $1.492 | **$2.360** | $37.826 | $41.609 |

[COST_FORECAST.json](./COST_FORECAST.json) is the authoritative refined estimate.
The initial aggregate-average projections in TEST_IMPACT_SUMMARY.json are preserved,
not silently overwritten. Strict bounds use maximum512000serialized bytes plus
8192framing token allowance,8192output tokens,12request-pilot-compatible price
caps, zero request fees, bounded retries. They are deliberately much larger than
token-mean forecasts; a statistical estimate is not an enforceable guaranteed cap.

No clean full-run allowance exists now; credit cannot cover the conservative
full worst case. Any later selective/full run requires a fresh bounded authorization,
credit/ledger reconciliation and accepted scientific evidence. The pilot already
hit its12request ceiling even though dollars remain. Do not restart it to use the
unused cash or launch any automatic submission worker.
