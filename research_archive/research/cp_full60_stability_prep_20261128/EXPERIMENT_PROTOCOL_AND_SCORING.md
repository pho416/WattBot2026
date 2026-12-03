# Full 60-question native stability and operand feasibility — prepared only

## Frozen decision and constraints

No paid calls or new model outputs; no CP/prompt/serializer changes, selector, automatic verifier, protected-question content or Stage 19. The prior q057 uncertain reservation USD 0.008842312 remains untouched; never retry its interrupted request. q004 is unwaived; accepted evidence-displacement exceptions remain scoped. The original 15 protected questions remain protected, even though a later metadata audit found some prior question-text artifacts.

## Experiment 1: 60 × 5 native stability

Use the exact 60 pinned CP request bodies in `FROZEN_60_PINNED_REQUESTS.jsonl.gz`, with full canonical and wire SHA-256 identities and unchanged model, evidence, messages, visual observations, answer contract and settings. All 60 canonical and wire identities, Wafer-only routing, fallback disabled, price ceilings and max_tokens were independently verified. The predeclared sequence and accounting are in `STABILITY_60X5_MANIFEST.json`; reuse record provenance is in `STABILITY_EXACT_REUSE_INVENTORY.json`.

Across the known 60q matched response stores, historical stability source stores and the 24-response stability store, **80** saved Wafer responses match the exact full pinned request SHA and qid, have a successful stop and nonempty raw response, and remain after conservatively collapsing equal raw+usage+cost fingerprints. Of these, 38 lack a provider response ID: they are distinct records by conservative fingerprint but do not prove independent generations; preserve this limitation and never conflate routing-only compatible responses with exact requests. Scan is over the documented 13 known stores, not every possible archival file. If a further verified unique exact-body response is discovered, review and refreeze the manifest before dispatch; do not silently alter its sample set.

Target 300 observations; under the frozen inventory **220 new** are needed. The q057 exact body has an unresolved interrupted request, no eligible exact pinned observation, and five missing samples. All five q057 entries remain **blocked**, not automatically retried; thus only **215** new requests across the other 59 cases can be prepared for potential dispatch. This cannot achieve full 60 × 5 without separately resolving the condition and obtaining any necessary authorization; do not release its existing reservation or pretend a new independent sample is different from a prohibited retry.

Group sequentially in qid and sample-number order; do not reuse the same response twice. Before each dispatch revalidate endpoint/provider/price, exact full-body identity and limits; check actual settled spend plus every unresolved liability plus the next conservative reservation against the applicable authorized hard cap. Settle actual usage before the next call; preserve incomplete results, never retry an uncertain request, never evict evidence or change request settings. This is preparation, not dispatch authorization.

Report exact per-question number of observations, parsed and raw answer agreement, correctness frequency, citation-set agreement, citation F1/precision/recall, abstention variability, official weighted-score variation, usage/reasoning tokens, provider/model revision, latency and cost; give denominators for incomplete cases. The study is descriptive. There is no automatic promotion, selector, voting, self-consistency or threshold asserting a causal effect. Report q004 and NA separately, and note small per-case n and dependence of historical observations.

### Budget — USD, snapshot price, no cache discount

Prior comparable exact-body observations provide billed prompt tokens and completion tokens including reasoning. Per-question measured means are used when available; otherwise the question's actual wire bytes are scaled by the 24-request prompt-token/byte ratio, and the 24-request billed output mean is used. The sample is small and may not represent the full cohort; this is an expectation, not a safe upper bound. Model hosting and rate can change. Wafer-specific endpoint and cost ceiling must be checked again immediately before a future authorization/dispatch.

| Quantity | 215 currently unblocked | All 220 missing, counterfactual only |
|---|---:|---:|
| Expected expenditure | $0.287154055 | $0.294033065 |
| Expected + 10% | $0.315869460 | $0.323436372 |
| Conservative reservation / request | $0.041844736 | $0.041844736 |
| Estimated sequential peak, experiment ledger only | $0.327466681 | $0.334345691 |
| Estimated sequential peak plus existing q057 liability, if the same cap applies | $0.336308993 | $0.343188003 |
| Sum of conditional request reservations | $8.996618240 | $9.205841920 |

Reservation assumes full 1,048,576-token input capacity plus 8,192 billable output tokens at $0.036/M input and $0.50/M output. It is a per-request safety envelope, not expected cost; it requires verification of provider enforcement and pricing and does not guarantee that 215 requests complete under any particular cap. Sequential peak uses estimated previous settlements, not a guarantee. q057 liability is separate unless explicitly included in the same hard-cap scope. A 10% buffer does not replace a safety reservation; no budget is authorized here.

## Experiment 2: structured operand candidates

`OPERAND_CANDIDATE_EXPERIMENT_MANIFEST.json` freezes two diagnostic targets q009/q029 separately from transfer/regression controls q056/q086/q134/q149/q150/q156/q221. It includes existing CP prediction, correctness, citation F1 and failure/control mechanisms for each; exact CP request and wire SHA-256s match experiment 1. A detailed gold-free generation and annotation plan remains in `outputs/research/cp_offline_review_20261128/OPERAND_CANDIDATE_EXPERIMENT_PLAN.md`.

Use only existing ECLL demand manifest, evidence ledger and corrected existing shadow extractor. Candidate generation sees the original question, complete CP evidence and non-gold receipts, never gold answers, gold references or evaluation labels. Freeze generated outputs before independent annotation. Preserve source/offset, entity, metric, time, scope, qualifier, unit, statistical quantity, competing facts and unknown roles; no automatic operand/answer selection. Existing unbounded extraction is a diagnostic baseline, not an exhaustive evidence universe. No additional Top-K tuning, prompt changes, extra retrieval or runtime verification.

Predeclared evaluation: candidate occurrence recall with denominators, complete role-set coverage, source/offset accuracy, qualifier/competing-fact preservation, ambiguity retained, unknown/unsupported-role rate, size and loss by case; distinguish absent evidence from extraction or representation failures. Review source-grounded claims and transfer controls, with zero fabricated provenance or forced ambiguous assignments and no evidence loss. Candidate-generation coverage **cannot** be reported as candidate-selection performance. No selector is built or evaluated; any blinded selection experiment requires its own protocol and approval.

The planned experiment makes **0 paid API requests**, expected cost **$0**, expected +10% **$0**, per-request reservation **$0**, sequential peak **$0**. Local compute, annotation labor and any source licensing are not priced by this estimate. There is no inference authorization or dispatchable paid manifest.

## Scoring reconciliation

`Score.py` has SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4` and defaults `REF_SCORE='f1'`. The official full evaluation is **0.75 × mean answer-value match + 0.20 × mean document citation F1 + 0.05 × mean NA correctness**; unit weight is zero. F1 uses set overlap on normalized document IDs. `row_bits()['ref']` is instead **Jaccard** even when `REF_SCORE='f1'`.

The historical `score_cp_wafer_compatible.py` uses `.20 * bits['ref']` to make per-question and aggregate historical scores. Its 60q CP **0.9234** and comparator **0.9184** therefore use Jaccard, not the official default F1. Applying actual `Score.score()` offline to the same predictions gives CP **0.9277777778**, comparator **0.9222222222**. Excluding pairs using screening responses gives 45q CP **0.9170370370**, comparator **0.9503703704** using F1; the nonrandom subset is not held out. Historical results are not changed or overwritten. Future reports must compute F1 directly or call `Score.score()`, not label Jaccard as official F1.

`INDEPENDENT_SCIENTIFIC_QA_PROPOSAL.md` proposes a new independently labeled corpus without touching protected content; it is a design only and has no budget authorization.
