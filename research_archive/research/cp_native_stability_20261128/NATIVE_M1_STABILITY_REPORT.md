# Native M1 stability on frozen CP

The citation-guided primary-source recovery workstream is closed; its feasibility findings are retained in `outputs/research/cp_citation_feasibility_20261128/`. No paid calls, modifications to CP or M1, or Stage 19. q057's $0.008842312 unresolved reservation remains untouched; q004's historical regression remains unwaived.

## Historical identity and sample

The audit matched saved response records to the 60 frozen CP request bodies and their provider-pinned equivalents. Full canonical body hashes were recomputed. For each original/pinned pair, every field except provider routing was confirmed equal. It found 90 distinct saved response records across the 60 cases, with **11 repeated exact-request groups covering nine unique questions**. Each group has exactly two saved observations. The other records are mostly single observations and cannot establish within-request stability. Repeated groups are request-level, so q009 and q025 each appear twice under different bodies. Distinct stored records were deduplicated by request hash, raw content, usage and billed cost; older records frequently lack a generation ID, which limits independent-run attestation.

A second, weaker comparison contains **19 questions** with observations on both original and pinned provider bodies whose model-visible content and requested settings match. Original provider routing was not pinned and backend revision/endpoint were not established; these are not full-request repeats. Prompt variants S/C/N and backbone/CP comparisons with changed evidence are excluded. The complete per-observation provenance and scorer outputs are in `HISTORICAL_STABILITY_OBSERVATIONS.json`.

## Exact-body repeat outcomes

| Measure | Same outcome in groups | Different outcome | Definition |
|---|---:|---:|---|
| Answer value | 7/11 | 4/11 | Exact parsed answer value, not semantic equivalence |
| Citation set | 10/11 | 1/11 | Grounded source ID sets, order ignored |
| Abstention | 11/11 | 0/11 | `answer_value` blank versus nonblank |
| Official weighted score | 9/11 | 2/11 | Official row components, before aggregate rounding |
| Correctness | 9/11 | 2/11 | Official scorer answer match |

**Intermittently scorer-correct:** q052 and q183 each alternated between 2.9 and 2.907; their official score changed 1.0 ↔ 0.25. Both values occur as different precision presentations of the same task in the source. Scorer correctness is not by itself proof that the alternative is scientifically wrong.

**Consistently scorer-wrong in observed repeats:** q009 under both original and pinned exact bodies, and q029 under pinned body. q009 had different answer values in both exact-body groups and changed citations in the original-body group; q029 repeated the same value and citation set. Two wrong samples are not proof of a permanent failure.

**Consistently scorer-correct in observed repeats:** q004, q025 (both body groups), q150, q264 and q410. q004's two pinned repetitions answered 40, but its earlier historical backbone regression remains unresolved. These are observed labels, not guarantees of future correctness. q009's original body is the only exact group with a changed citation set; both outputs are scorer-wrong. No exact group changed abstention status. No exact group in this sample had more than two responses; uncertainty about rates is therefore substantial.

Among the 19 model-visible-content matches, q176 changed from scorer-correct to scorer-wrong as the answer-value field included extra source-supported consequences. q190 kept its answer but changed citations and score. q009 changed values/citations; all its observed outcomes were scorer-wrong. Other 16 questions showed no variation in these coarse fields across the available observations. These comparisons are not evidence of exact endpoint or model-server identity. In particular, q176 cannot be used to assert that a repeated *identical full pinned request* alone caused that change.

## Implications for selective re-inference

The exact-body q052/q183 repeats establish that another inference can produce an alternative result on some exposed cases. They do **not** establish that a system can identify those cases in advance, select the scientifically preferable result without gold, improve aggregate scores, preserve citation support or avoid new regressions. q009/q029 illustrate persistent failure in the small sample; repeated inference can merely reproduce or vary the wrong outcome. q176/q190 suggest answer granularity and citation variation worth measuring but have routing limitations. Therefore the evidence justifies a **descriptive stability experiment**, not an operational selective re-inference policy or answer-level selection, voting, self-consistency or verifier implementation. Do not use gold labels to choose a production candidate.

## Prepared repeat experiment; authorization required

`NATIVE_STABILITY_REPEAT_MANIFEST.json` freezes 24 sequential fresh requests: two independent repeats of each of 12 already exposed cases, using exactly the existing pinned CP A body and full canonical and wire SHA-256s. Diagnostics: q009, q029, q052, q183, q176, q190. Controls: q004, q061, q112, q150, q264, q252, covering the historical guard, both genuine NA cases, multidocument/numeric, visual/categorical, and recovered textual/numeric examples. q057 is not included. Frozen question order and request hashes are listed in the manifest. All 24 rows were checked against the exact frozen request bodies, wire hashes and routing settings. No novel prompt, retrieval, post-processing, answer selection, or response reuse as a fresh repeat.

For each question, the estimate uses its available prior **exact pinned-body** measured input tokens and billed output tokens, including reasoning, at the previously verified $0.036/M input and $0.50/M output rates; no cache discount is assumed. Total expected expenditure is **$0.033496800**; with the requested 10% buffer it is **$0.036846480**. This is an expectation, not a safety cap or guarantee. Provider availability and price ceilings must be checked again before any future dispatch.

The separate conservative per-request reservation remains **$0.041844736** (full published context as input plus max output at ceiling). Under the frozen order and expected prior settlements, projected sequential peak is **$0.074057988**; the sum of 24 reservations is **$1.004273664**, not expected expenditure. Any authorized run must set a hard cap, settle each response before the next, update projections using actual spend, and stop before a request whose reservation exceeds remaining cap or after an uncertain response. q057's pre-existing reservation is separate and untouched; budget reporting must continue to show it. The buffered expectation is less than one safety reservation, so authorizing only that expectation would permit **zero** dispatches under this reservation policy.

Two fresh observations per question plus the existing one or two can reveal additional variation, but are insufficient to estimate precise per-question probabilities or validate candidate selection. Record raw responses, answer correctness, citation-set and scorer metrics, abstention, latency, prompt and completion/reasoning tokens, and actual cost; report all cases and controls without automatically applying an intervention. Do not dispatch until explicit budget authorization.
