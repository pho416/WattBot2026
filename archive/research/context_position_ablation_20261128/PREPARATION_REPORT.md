# Frozen-CP position and random-block ablation: preparation only

Exposed-development diagnostic, no inference. There is no globally comparable relevance ranking across base retrieval, C2, B5, selective/child recovery and supplemental evidence in the frozen prompt artifacts. Fallback is therefore **position/order, not relevance**: keep the first ceil(fraction × source-block count) in original wire order. Random controls select exactly that many blocks by SHA-256 order with fixed seed `wattbot-random-block-v1` including QID, fraction, original ordinal, and block hash. Both remove whole tagged blocks, preserve all retained bytes, retain their relative order and original placement relative to the native output instructions. No gold, answer, citation, QID-specific selection rule, or post-hoc selection is used. The 75% and 50% arms are evidence-removal probes, not minimal sufficient-evidence policies. Clarified-question and unpaired-control experiments stay separate and are not included.

## Inventory verification and limitations

13 exposed questions: q009, q029, q052, q183, q004 and q104, q108, q324, q326, q334, q444, q541, q555. The latter eight were previously correct and their selected sources are distinct from target sources, but the cohort and prior results are exposed. 1,044 source-tag occurrences were inventoried against the actual pinned CP user-message bodies, including tags both before and after the native output instructions. Every retained block is hash-checked; one reconstruction test compares the full altered user string against deletion of only the recorded complete intervals. Exactly two text messages per request; original system/configuration, native output schema and answer cue are unchanged. Hashes are recorded for every original request, source-tag block, candidate body and wire body. This is complete for **detected source tags**, not a verified complete structured evidence inventory. There is no proof that a source-tag block corresponds one-to-one to a structured passage, or that untagged/embedded table or visual structure is independently inventoried. C2 attribution cannot be reconstructed from wire tags alone. The saved B5 body only establishes that a block text was present by the B5 stage, not that B5 added it. Some blocks have unresolved origin. Do not claim complete C2/B5 attribution or source-level semantic coverage.

## Retention audit

The ARM_INVENTORY.json lists, per question and arm, retained and removed block ordinals and document IDs, source IDs eliminated entirely, block origin categories, supplemental placements, byte reduction, and lexical numeric, qualifier, table and relation markers. WIRE_BLOCK_INVENTORY.json provides their source IDs, positions and hashes. Marker counts are leads, not verification of operands, quantities, qualifiers, table geometry, relationships or competing interpretations. Passage-level retention is an exact **tagged-block** test only. Claim- and interpretation-level retention remains unverified; do not use these candidate bodies for causal claims about interference without the missing review.

| Arm | Unique bodies / calls | Proxy input tokens per 13 | Removed child descent | Removed other marked selective | Removed present in B5 base | Removed provenance unresolved | Removed supplemental-after-instructions |
|---|---:|---:|---:|---:|---:|---:|---:|
| position_75 | 13 / 39 | 397,674 | 14 | 7 | 228 | 8 | 21 |
| position_50 | 13 / 39 | 261,906 | 14 | 7 | 468 | 31 | 21 |
| random_75 | 13 / 39 | 356,899 | 0 | 3 | 242 | 12 | 3 |
| random_50 | 13 / 39 | 233,772 | 5 | 4 | 488 | 23 | 9 |

Categories overlap: supplemental is a placement, not an independent provenance class. All 14 directly identifiable child-descent blocks and all 21 post-instruction supplemental blocks are removed by both order arms. C2 removals are unknown. An observed performance loss where necessary evidence is removed must be classified as evidence removal, not context interference. These data alone cannot prove which removal caused a loss. q009's absent gold source remains a separate missing-evidence issue.

## Preregistered evaluation

Use the 65 exact-body native responses (five per question) as a distribution, retaining the response-ID caveat; three fresh independent calls per q/arm, 156 total. Do not change the sample count. Score official answer, citation F1 and answerability with original Score.py; also assess scientific source support, k/3 answer correctness and citation support per cell, differences from all baseline observations with equal question weighting, correct-to-wrong and wrong-to-correct changes, and false abstentions. Tag original ambiguity only when no verbatim question phrase resolves plausible readings. Source-grounded manual evidence review must precede interpretation and retain all plausible readings, and no gold is used in selection. Report retained/deleted evidence and block composition for every flip.

Interpretation table allows mixed or unresolved labels: (1) interference only when original question and sufficient evidence remain, with replicated improvement relative to full-context native distribution and suitable random control; (2) evidence removal when a required claim, qualification, competing interpretation, passage, table or recovery block needed for the answer is removed; (3) placement/position confound when deletion changes relative position, segment membership or attention distribution (original positions necessarily shift even though relative order and cue placement are preserved); (4) stochastic variation when arm outcomes overlap the native distribution or three replicates disagree; (5) ambiguity when multiple source-supported original interpretations exist without a disambiguating question phrase; (6) missing evidence when the required underlying evidence was absent already. Equal block counts are not equal token lengths or equal information content, and random-control blocks may remove a different recovery mix. Consequently an apparent improvement is exploratory and does not prove selective noise removal. No automatic backbone promotion.

## Budget and execution gate

Historical committed $0.178646064 includes q057 $0.008842312 once. Previous cap $0.235. Last-verified Wafer/us price: input $0.036/M, billed output $0.50/M. 156 calls estimate $0.162139, or $0.178352 with 10% buffer; expected sequential planning peak including prior commitment and the unchanged $0.041844736 per-request safety reservation is $0.398843. Request a new cumulative cap of at least $0.40 only after blockers are resolved; this forecast is not a completion guarantee. Maintain the existing reservation, do not reduce the sample count, settle each request sequentially, and stop before any next reservation breaches the authorized cap. On the first authorized call record provider-billed prompt/completion/reasoning tokens and update the forecast; do not relax the conservative reservation on that basis. Revalidate provider pricing, availability and actual request/context limits before dispatch. All counts are local Jina-tokenizer proxies, not verified M1 tokens; all bodies pass the existing 256,000-byte wire guard.

## Hashes and readiness

- `WIRE_BLOCK_INVENTORY.json`: `0e2532459a79a56bbf2e4cf2f9d6fc4bdd64e12a1c8eac0846cf669d13674806`
- `ARM_INVENTORY.json`: `c7b010f345752295636c1b2fb6b785a6c6a448fa30323e91372918059406a2df`
- `FROZEN_CANDIDATE_REQUESTS.jsonl.gz`: `d07e36083bc9621bce964986d071e4a5be53ccd45d3faf68d7d25299ea5bbda2`
- `PILOT_SCHEDULE.json`: `966f31ec5e3b54c5743db4ae0fd91b27ad3b1cec8c10953e9ebabaed3fee5078`
- `PILOT_BUDGET.json`: `39b5eed30d96a41d37c67bb8a63f8cceb667640c70a5df5427854f9a68829926`
- `prepare_position_offline.py`: `49d399baf31280e9e2314c1ac3daeb879414e54db96413e28ed7fb1e49284766`

Focused integrity test: 1 passed, reconstructing all 52 requests, request hashes, fractions and preservation. Provider limits, complete evidence inventory and semantic retention have not been verified. These are candidate artifacts; no paid dispatch is authorized or safe on the current budget. Frozen CP and Adaptive E5 are unchanged; q004 remains unwaived; Stage 19 was not accessed.
