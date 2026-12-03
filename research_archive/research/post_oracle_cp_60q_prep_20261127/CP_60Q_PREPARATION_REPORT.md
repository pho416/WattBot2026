# CP full 60q evaluation preparation

**Status: BLOCKED by the 77q baseline-evidence non-eviction gate; no dispatch authorized.** The comparator is the frozen provisional PRV + R_v2_tbl backbone (0.8934 on the exposed 60q development set). No paid calls were made in preparation, and there was no promotion, new architecture, zero-touch exposure or Stage 19.

## Integrity gates

The 60q native-request reconstruction matches all 60 frozen full canonical SHA-256 identities. All 60 CP candidates preserve the original user-message prefix and every complete baseline post-cue source block, including duplicates; other messages, roles, request fields and visible source IDs are preserved. Each candidate has one final answer cue and remains under 256,000 serialized bytes (maximum 230,892). All 15 visual-evidence cases whose backbone answers were correct retain their baseline evidence blocks. This establishes request/evidence preservation, not model correctness. Previously run CP screening answers for visual controls q008 and q097 were correct; no new visual answer calls were made.

The 77q historical retrieval/packing proxy preserves judged gold-document recall 84/86 and judged gold-group recall 41/55 (36/49 complete), with no individual judged gold-group losses. q469 retains both judged groups (2/2). q516 retains the `greenserv2026:sec8:p9` `0.64-0.65` protected span in the separate synthetic serialized prompt, and has no lost selected node in the 77q replay. These are proxy and synthetic checks, not full native end-to-end tests.

However, CP replaces four baseline recovery node IDs in the 77q proxy: q092 `iea2025:sec224:p311`, q194 `amazon2023:sec29:p63`, q241 `guidiburden2024:sec39:p47`, and q437 `hassid2024:sec6:p9`. For all four, the exact baseline recovered text is absent from the CP proxy-selected node and recovery text; this paired reranking exposes a non-eviction failure that aggregate gold recall hides. No architecture change was made. The budget manifest is preparatory and cannot be treated as dispatch-ready until the evidence-loss gate is resolved within the user's constraints. See `cp_77q_integrity.json` for per-question details.

q004 remains a mandatory, unwaived guard. Its saved CP screening answer was 40 versus the backbone's 40.1; the historical regression is not waived or resolved by this result. The full 60q report must assess q004 separately even though it is excluded from the screening-reuse sensitivity.

## q252 evidence audit

The frozen backbone already contained the gold GAO source's industry-expert statement that a GPU lifetime is four years. Its exact saved raw answer nonetheless abstained, explaining that the context did not clearly establish the requested 2024 average. Child descent additionally recovered `morrison2025:sec6:p6:s137`, which says the study internally assumes a four-year lifespan for its GPUs. Both C and CP produced answer value `4` and cited `gao2025` and `morrison2025`; CP's exact raw response is:

```json
{
  "explanation": "The context states that an industry expert estimates a GPU lifetime of 4 years, and another source assumes a 4-year GPU lifespan; the answer_unit is years, so the numeric value is expressed as 4 without including the unit name.",
  "answer": "The estimated GPU lifetime is 4 years.",
  "answer_value": "4",
  "ref_id": ["gao2025", "morrison2025"]
}
```

The extra consistent assumption is a plausible reason the model stopped abstaining, not proof of causation or a measured population-wide 2024 average. The official score is 0.9000: the answer matches and the second citation is extra relative to the gold `gao2025` reference. `q252_evidence_audit.json` contains the exact source block and all four raw responses.

## Full-hash matched preparation and sensitivity

The manifest contains 60 matched pairs, full canonical and serialized-wire SHA-256 hashes, exact response-store identities, 39 changed CP bodies and 99 distinct bodies overall. Thirty-two CP responses are available by full hash; 28 distinct CP requests would require new responses. Identical baseline/CP bodies reuse the baseline's exact recorded response. Full hashes of every saved body and wire serialization were independently recomputed. An exact local response hash is a provenance record, not independent proof of upstream provider processing.

The primary comparison must include all 60. The prespecified sensitivity excludes 19 paired questions when either selected response came from a screening store (including the factorial screen), retaining 41; its baseline mean is 0.9480 and its CP mean cannot be computed before the remaining responses exist. The excluded IDs are in the manifest. Screening reuse is nonrandom; the sensitivity is descriptive and does not make the remaining questions an untouched holdout. q004 remains an independently reported mandatory guard.

## Conditional budget only

For the 28 fresh requests, under the locked local pricing snapshot ($0.036/M input and $0.50/M output), no retries, one request at a time, and no provider-cache discount:

| Measure | USD | Assumption |
|---|---:|---|
| Estimated actual | 0.039870432 | 3.8 wire bytes per input token and 450 output tokens per request; not a bound |
| Estimated sequential peak | 0.044596360 | Prior estimated settlements plus next reservation, in manifest order |
| Sum of existing-method reservations | 0.162312472 | 2.8 wire bytes per input token + 2,048 framing tokens; 8,192 output tokens |
| Sum of more cautious byte-envelope reservations | 0.244321948 | One input token per serialized wire byte + 2,048 framing tokens; 8,192 output tokens |
| Estimated sequential peak with byte envelope | 0.049939876 | Prior estimated settlements plus next byte-envelope reservation |

Neither estimated peak is a guaranteed spending ceiling. Even the byte envelope depends on provider tokenization, framing, current price and fees, which have not been verified. Under its stated assumptions, the sum of byte-envelope reservations is the conditional cumulative worst case; sequential scheduling does not eliminate cumulative exposure. No budget is authorized and the failed 77q gate must be resolved before any dispatch.

S, B operand organization and numerical canonicalization remain on HOLD. Focused tests passed: 12.
