# GPT-6.1 Sol Medium Flex — Batch 1 results

All six frozen Batch 1 requests completed sequentially under the separate $3.00 cap. Settled cost: $0.22646675. The requested provider route was pinned to `openai/flex` with fallback disabled; each response reports provider `OpenAI`, model `openai/gpt-6.1-sol`, and `service_tier=flex`. No retries. CP and q057’s separate $0.008842312 reservation remain unchanged. Batch 2 has not been authorized or run.

The Flex endpoint did not list temperature support, so `temperature: 0` was omitted as documented in the frozen preparation; effective temperature is unknown and the comparison is not a pure model-only contrast. Medium reasoning was requested. The returned usage reports the token counts below, but does not independently attest actual reasoning effort or internal behavior.

| Question | Native correct / samples | Native mean score | Sol answer | Sol score | Citation P / R / F1 |
|---|---:|---:|---|---:|---|
| q009 | 0/4 | 0.050 | 119.3 | 0.900 | 1.000 / 0.500 / 0.667 |
| q029 | 0/4 | 0.117 | 10 | 0.117 | 0.500 / 0.500 / 0.500 |
| q052 | 1/4 | 0.438 | 2.9 | 1.000 | 1.000 / 1.000 / 1.000 |
| q176 | 1/3 | 0.500 | The potential for public oversight and market responses | 0.250 | 1.000 / 1.000 / 1.000 |
| q004 | 4/4 | 1.000 | 40.1 | 0.250 | 1.000 / 1.000 / 1.000 |
| q112 | 3/3 | 1.000 | is_blank | 1.000 | 1.000 / 1.000 / 1.000 |

On these six questions, equal-question-weighted native score **0.5174**, Sol **0.5861** (delta +0.0687); answer accuracy **0.4306** vs **0.5000**. Native citation P/R/F1 **0.7500 / 0.7500 / 0.7500**; Sol **0.9167 / 0.8333 / 0.8611**. Citation scorer agreement does not by itself prove semantic support.

Distribution-weighted PFR **51.22%**, NFR **51.61%**, net recovery **+6.94%**, baseline preservation **48.39%**. Each question receives equal weight: compare the Sol answer with all 3–4 exact-body native observations for that question; PFR divides expected positive flips by native-wrong weight and NFR divides negative flips by native-correct weight. These statistics are descriptive, not independent replications.

q009 is the sole new scorer-correct answer versus its four native samples: Sol answered `119.3` using Jegham’s 1,287 MWh and 377,685 MWh per 35,000 households. Jegham supports those operands; the question does not uniquely specify the household benchmark. The gold-reference Patterson citation was absent from CP; Sol cited the visible Jegham source, yielding scorer citation F1 0.667. This supports a new benchmark-aligned answer, not proof that other source-supported estimates are scientifically invalid.

q052 `2.9` is scorer-correct but already occurred in one native repeat, so it is not a new recovery. Its source also reports the table mean 2.907. q029 repeated `10`; the cited 1.8 L/kWh passage says “as high as” and excludes hydroelectricity, while other visible sources provide differing values, so the scope and qualifier matter. q176 returned a source-related downstream consequence rather than the scorer’s expected transparency/accountability phrase.

q004 returned `40.1`, a scorer-wrong result relative to all four pinned native answers of `40`. It is a **severe −0.75 guard regression**; the derived ratio is source-related but the source’s reported comparison is “over 40x.” q004’s historical regression remains unwaived. q112 correctly returned `is_blank`; no false abstentions were observed in these six cases. The full 12-question gates cannot be evaluated from Batch 1, but the mandatory q004 guard is already violated; no promotion follows.

Empirical scorer-oracle answer coverage among these six is **4/6** for native observations and **5/6** after adding Sol, solely from q009. Per-question best-score mean rises from 0.6944 to 0.8361. This uses answer labels and is not a deployable selector.

Resource usage: 177,361 input tokens, 954 completion tokens including 239 reported reasoning tokens, with 177,343 cache-write tokens. Per-case reported reasoning tokens: q009 103, q029 62, q052 0, q176 0, q004 74, q112 0. Zero reported reasoning tokens should not be interpreted as a verified absence of internal computation. Total elapsed time summed across calls was 27.09 seconds. All raw answers, actual costs, token accounting, returned provider/model/tier, request hashes and reservations are preserved in the response file and execution ledger.

## Saved-artifact verification and frozen gate assessment

The six raw response records match the six frozen request canonical and wire SHA-256 identities, their ledger entries, and the frozen manifest hash. All six ledger entries are settled; each response usage cost matches the ledger charge, and prompt plus completion tokens equals total tokens. Summed settled cost is $0.22646675. All six report `OpenAI`, `openai/gpt-6.1-sol`, `service_tier=flex`, and `finish_reason=stop`. These reported identifiers do not independently prove the provider's internal model revision or effective reasoning effort. Temperature was omitted because the endpoint did not advertise it; effective temperature remains unknown. No additional inference was required for this verification or rescoring.

The acceptance gates apply to all 12 questions; Batch 1 cannot establish an overall pass. On the six completed cases:

| Frozen gate | Batch 1 evidence | Status |
|---|---|---|
| Positive mean official-score delta | +0.06875 versus per-question native means | Positive on subset; full gate pending |
| Preserve every all-native-correct control | q004 changed 40 to scorer-wrong 40.1; q112 remained correct | **Failed on q004**; other controls pending |
| No severe loss >=0.5 vs native mean | q004 −0.75 | **Failed** |
| No increase in false abstention | Zero observed vs zero native for these questions | No increase in subset; full gate pending |
| Both genuine NA correct | q112 correct; q061 is in Batch 2 | q112 passes; full gate pending |
| Citation recall no lower | 0.8333 vs 0.7500 native on subset | Higher on subset; full gate pending |
| Preserve evidence and output integrity | Submitted bodies preserve frozen native messages, evidence order and output instructions; all six parsed; temperature omission disclosed | Request-layer check passes with setting limitation; semantic source support reviewed separately |
| Unique recoveries and oracle headroom | q009 scorer-correct where 0/4 pinned native samples were; observed native oracle 4/6, native + Sol 5/6 | One new scorer-aligned recovery; no deployable oracle |

The existing q004 historical regression is not waived by q009 or any positive aggregate result. No claim of a full-study pass or automatic promotion is warranted. Batch 2 requires separate authorization and was not started.
