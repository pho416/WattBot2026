# Context interference and question ambiguity: preparation report

Prepared only; no inference. Exposed-development diagnostic, not an independent generalization test. Historical labels, model outputs, and failure analyses were already visible while questions and labels were designed. The frozen 96/96 prior pilot tested jointly presented pairs.

## Arm and safety status

A reuses five exact-body compatible native responses per question (65 total); some historical observations lack provider response IDs. C = original question plus all cited E5/B2 source blocks; E = clarified question plus identical reduced context. D changes only the question in the exact CP body. B dropped: the stipulated rule already includes all cited competing paths, so a separate smaller minimal arm cannot be defined without an extra unsupported exclusion criterion. D/E are clarified-question capability, never performance on the original question.

**C/E are blocked, not dispatch-ready.** Source tags give document attribution, not citation spans. We retain every 512-codepoint window of every cited block; this is deterministic but not proven minimal. Uncited blocks remain unreviewed; q004 excludes original Strubell NAS Table 3, q009 excludes other GPT-3 energy context, and q029 excludes other WUE context. These show relevant material can be lost, not a finding that each contradicts retained evidence. No non-eviction guarantee exists. Do not dispatch C/E without independently resolving that problem; retain contradiction and legitimate uncertainty. A/D preserve full evidence and placement.

A and D have identical gold-document presence: 1/15 missing (q009 patterson2021). Candidate C and E also have 1/15 by document ID; this does not prove the support passage survives. q009 is missing the gold document by construction, not necessarily all adequate evidence.

## Context and token inventory

Full and candidate hashes cover the exact concatenation of source blocks, with 512-codepoint windows individually hashed in PASSAGE_WINDOWS.jsonl. C/E source-block order uses a fixed seed; A/D preserve original ordering. Token values below are Jina tokenizer proxies, not M1 billed tokens. Each A value is the measured mean billed input over saved samples; D/C/E are proxy counts, so do not subtract directly.

| QID | Full context SHA-256 | Candidate SHA-256 | A billed mean | C proxy | D proxy | E proxy | Omitted blocks |
|---|---|---|---:|---:|---:|---:|---:|
| q009 | `0edbd8325f39f1aedd2862e7048be4ef4a19cce637a958fd5f4f4aa580e4d3b2` | `b62db7c23e28493289a8bd1d4cf0d526b80dc0ce4557bf28c877c84d1d33a68c` | 26184 | 11287 | 27551 | 11325 | 48 |
| q029 | `9942d310090c2f85bd28eccdfbc0c3e5bc79dad3319dfa02dc6c3ba48cc358cf` | `0604b1ec3ee3d5f982cda5400e14c3fc44d3dff90fc6c29846cdd9202e44add4` | 41854 | 22740 | 45148 | 22747 | 55 |
| q052 | `369b811aa71f215ff113b812b27de9f0cda62d2e6838df1cc4a667cc9e9c86d8` | `4178061c9e24fcfa8e385df054f603bd9f4423326c8daea8075f79c3bb815696` | 32386 | 5547 | 34520 | 5548 | 72 |
| q183 | `4e9634c842bc3b56d708fbdb087f66c6b7e5083214c602a7b79999340cc77511` | `2f658055afb7ecaa64156d42656cebae8fdc9de8db574cb6259e067ae5d786e8` | 26035 | 3344 | 27260 | 3362 | 53 |
| q004 | `6fd7699e696f183e7df2c0917352fda7312beee9590ae7670b43918c37e5ad6a` | `68dc913889dfaac3d3b18c0c9dd59283d6121db3876d331a960b12dbbea53390` | 29089 | 7053 | 29373 | 7044 | 50 |
| q104 | `f37bed5215e2679b69c8cc32b37ded95404ad6235c8cf0463da1b83fbaeb3e81` | `dbc47826fc0141a600dca7626327da5deb51bbf45ac85f1f1c63e1bd3a453acf` | 43732 | 9290 | 46874 | 9312 | 85 |
| q108 | `5241cf564c68ba461ee221c8543e0f95898cf36522245db75e5bf9826f48ca12` | `f9ce40a7f029b6ea239b8621ae84f8500e7d39bac3cb635cd06269e069af0d37` | 32777 | 2573 | 34273 | 2577 | 70 |
| q324 | `21682fae9b810167682aa47410225655c0f44d92bb0c18f9b91174c7eef35a9a` | `bf848b6132af4ac92838c9c195633cbfed023bf88a319e989303397759d6b3b6` | 24477 | 3266 | 25143 | 3267 | 64 |
| q326 | `6909dbed797c215cb25bff69f44d60cc0a21609daf5a354eb64d2e9c80fbc6d0` | `de2c21272d9cbf59def1997456c92a7c3b2e9516180033f8a6edcc5d651960be` | 32316 | 9296 | 34178 | 9306 | 53 |
| q334 | `4dd976f688d1156fef65a9fad67065c9ab766462f33f816866a23b978b2c01af` | `501734d6cd5fe1736a2b5b4108c7819c9bcfe4b8cb116ad24ae049ad655697cc` | 25211 | 19416 | 25623 | 19423 | 18 |
| q444 | `899984c0c1281d02c8f9e2f0d3c4aa4efc79d047702a820ef9c99cf810db70d5` | `bc70acfc021091ad885ed1bf1f8982c1d2af4b042420d43a92d6890f9a74f846` | 43387 | 9786 | 46232 | 9793 | 86 |
| q541 | `8daf3b2963f37116b877f2f04dac5c7b8e549529b7c783650837837cd686cdd9` | `c80d74b35a6b4d97c90bfbc6227bd4e0211a632eeb85a1c91a1f3276c23e6bb7` | 23991 | 9223 | 25112 | 9221 | 37 |
| q555 | `f7febc065e723ab1bb9b6257f80168deaa328707a68a1de1650ccbff1d4db44a` | `ffa24252291bfb60f0237b69fd9a4717773471b0b00ab1f94ec397b0002933da` | 72538 | 9496 | 72129 | 9502 | 86 |

The eight source-disjoint already-correct exposed controls are q104, q108, q324, q326, q334, q444, q541 and q555. They are independently sourced from the target source documents, not held out from model selection or prior analysis. The 16 unpaired questions come from eight prior source-grounded contrast pairs in four PDFs, one question per request, with fixed random order and balanced citation-option positions; they have already appeared in the joint pilot. Repeated sources and earlier joint exposure limit independence.

## Preregistered assessment

Use all baseline responses with equal question weighting and show individual observations. Compare original full versus original reduced for potential interference only if reduced evidence is demonstrably complete; distinguish original ambiguity from newly introduced specificity. Clarified full versus clarified reduced is a context effect on the clarified question. Explicit requirements must quote a verbatim original-question phrase. Multiple labels can coexist: interference, ambiguity, missing evidence, reasoning limitation, not reproduced. One observation per cell cannot establish a reproducible causal mechanism. Report each question, exact answer and citations, context and source support, uncertainty, and reasoning traces where available; scoring is secondary to scientific support. q004 historical regression remains unwaived.

## Budget and limits

Based on the last verified Wafer price, $0.036/M input and $0.50/M billed output, 55 hypothetical fresh calls estimate $0.039104; with 10% buffer $0.043015. Historical committed is $0.178646064, including q057 liability once. Existing per-request safety reservation is $0.041844736; estimate plus buffer and one reservation gives a planning peak $0.263506, above the prior $0.235 cap. Estimates are not a completion guarantee. Recheck provider pricing, token/context bounds and the reservation before any future authorization. Model tokenizer and provider input accounting are not established by the local proxy. All wire payloads are below the existing 256,000-byte guard; this does not prove provider context compatibility.

| Planned arm | New requests | Input proxy tokens | Estimated billed output incl. reasoning | Estimated USD | Estimate +10% |
|---|---:|---:|---:|---:|---:|
| C | 13 | 122,317 | 5,447 | 0.006934 | 0.007628 |
| D | 13 | 473,416 | 5,447 | 0.019070 | 0.020977 |
| E | 13 | 122,427 | 5,447 | 0.006938 | 0.007632 |
| unpaired | 16 | 10,049 | 11,669 | 0.006162 | 0.006778 |

Forecast assumes historically measured per-question input scaled by the new/old proxy ratio and mean billed output, and for unpaired requests the previous pilot average billed output per request. No provider request has been sent.

## Artifact hashes

- `PROTOCOL.md`: `092faaab1b5d00973c78a94ce11d8176941e5496645fcdfefc9e5a79228f2bee`
- `CONTEXT_SELECTION_GOLD_FREE.json`: `31626c867cba339a7d2106458b03a591e2dae85194c831c81e358be672a92975`
- `PASSAGE_WINDOWS.jsonl`: `6162e32060f550beb329a6e21fd60b90a0972a15e5c2579dab4fd04161be9d42`
- `GOLD_SOURCE_AVAILABILITY_AUDIT.json`: `932559b798cecd3996f7efb59134857175c45c58ba507492722b7be5d92307be`
- `PREREGISTERED_CLARIFIED_QUESTIONS.json`: `73a8cfaae0e43335a33cc96d7b0ab3677293df65d5641a2e379ca40f373f9b7e`
- `UNPAIRED_CONTROL_PREREGISTRATION.json`: `3613e54af876fdb76d423aa920e0a264bbbee8075b34eb5dbabd83a7d93092cd`
- `A_BASELINE_REUSE_INVENTORY.json`: `f3b84cfe95ae6befdaf0bcfadc296a5b8da392423403a1d5c6bd763a41a9f62c`
- `PLANNED_REQUEST_BODIES.jsonl.gz`: `c06d0d0f8b4985c89da78e981df9fdaf94267214b926529e50fe354f0d3f4700`
- `BUDGET_ESTIMATE.json`: `bcd925a1b930ab8fa3f581eb3cf2e62e431f79b1494888c797431def579930e8`
- `REQUEST_COST_ESTIMATES.json`: `d1020ca836fc4731bdaa19ad6a8541f898dcf8fb0373f159f3e07cf51a3342a9`

The request archive includes canonical and serialized-wire SHA-256 for every body. C/E are candidate hashes only, not a safe final freeze. Focused offline integrity tests: 3 passed (hashes, D-only question change, provider fallback setting, candidate status, evidence-window checks, gold-source accounting, independent control structure and balanced citation positions). These tests do not establish semantic completeness, passage entailment, endpoint availability, or provider token limits.
