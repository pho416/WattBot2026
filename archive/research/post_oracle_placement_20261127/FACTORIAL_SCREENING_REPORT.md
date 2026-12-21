# Revised factorial screen: preparation only

Status: **STOPPED AT BUDGET AUTHORIZATION GATE**. No calls were sent and no completed evaluation was rerun. The earlier 10-question screen and its $0.094827940 reservation sum are superseded by the design below. PRV + R_v2_tbl remains the exposed-development backbone at 0.8934.

## Corrected Oracle evidence placement

The original Oracle report correctly described the saved O2 prompts. The first placement audit incorrectly inferred the replacement branch from the transformed O2 message. For each of eight cases, direct comparison with its saved O0 request shows that the original `Question:` marker precedes the first `[ref_id=...]`, so `_build_o2_o3` took its fallback: verified blocks followed by two newlines and the **entire original O0 user message**. Full canonical hashes, marker offsets and suffix checks are recorded per question in the new manifest. O1 inserted verified blocks immediately before the original question. O3 used the O2 fallback with an additional operand note. O2 retained the original distractors and front-loaded additional, gold-selected evidence: its response cannot identify the effect of placement alone. The previous audit report is corrected.

## Identity and matched design

All 60 full reconstructed backbone SHA-256 identities match full `request_sha256` values in the actual response stores referenced by the completed paired results, and match the previously recorded abbreviated request identifiers. The manifest records the full 60 identities and their response stores. For every selected factorial cell it records both the canonical, sorted-JSON hash used by the repository for cache and response identities and the SHA-256 of the actual unsorted JSON bytes used by the repository's HTTP serializer. The full candidate hashes were recomputed from the saved request objects and compared with the earlier assembly artifacts; the child-only and combined bodies were independently reconstructed. A stored response hash is a local provenance record, not independent proof of what an upstream provider ultimately processed. Provider routing and context treatment remain externally unverified.

For each of 11 exposed-development questions, use four cells:

| Cell | Child descent | Evidence placement |
|---|---|---|
| B | off | original |
| P | off | corrected |
| C | on | original |
| CP | on | corrected |

Compare P−B and CP−C for placement, and C−B and CP−P for child descent; CP−C−P+B is the paired interaction. No single B→CP contrast isolates either change. Exact identical requests share one response and do not supply independent variation. For q176, P equals B, while C and CP differ: the placement comparison within the child-descent condition is the informative placement contrast. q004 remains a required guard; B=C and P=CP for it, so it cannot identify child descent.

The cohort has five target or guard questions (q004, q029, q176, q189, q252), four successful textual controls (q061, q190, q221, q471), and two successful raster-evidence controls (q008, q097). For every control, all four factorial edges change the request hash, the frozen backbone answer was correct, and visual controls contain raster evidence. This is an exposed, selected diagnostic cohort, not an unbiased generalization estimate. Existing exact-SHA historical responses are reused where present; differences in provider conditions and sampling time remain possible, so the contrasts are not variance-controlled fresh replicates.

## Budget, sequencing, and gate

The 44 cell rows reduce to 39 distinct effective request bodies; 17 distinct bodies already have matching recorded responses and **22 require fresh requests**. The exact list, deterministic dispatch order and full hashes are in the manifest. No retries and one outstanding request at a time are assumed.

| Quantity | USD | Meaning |
|---|---:|---|
| Estimated actual spend | 0.031181084 | No provider-cache discount; for each question, scale its historical backbone prompt-token count by the new-to-baseline wire-byte ratio and use its historical completion-token count. This is an estimate, not a bound. |
| Estimated sequential peak commitment | 0.035500220 | Maximum of prior estimated settled spend plus the current request's reservation, in the manifest order. This depends on the spend estimates and order. |
| Sum of request reservations | 0.129334612 | Conditional worst case if every request settles at its reservation and all 22 run. This is also the sequential cumulative peak under that assumption. |

Reservations use the existing `wire_bytes / 2.8 + 2048` input-token assumption, 8,192 output tokens, and the locked local pricing snapshot ($0.036/M input and $0.50/M output). The byte/token assumption is not a proven tokenizer upper bound; output cap, current pricing, request fees, provider eligibility and context limits must be checked before use. The estimate assumes unchanged completion usage and does not guarantee a safe spending cap. Sequential execution does not reduce worst-case cumulative spend to the estimated peak. Any retries or uncertain settlements require separate policy and authorization.

Screening preparation approval is not spending authorization. No dispatch is authorized by this preparation; the next gate is explicit budget approval after reviewing the request identities and assumptions. S, operand organization B and numerical canonicalization remain on HOLD; q004 is not waived. No zero-touch exposure or Stage 19. Focused tests: 12 passed.
