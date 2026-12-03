# Chunked extraction: offline implementation and sizing

The isolated experimental layer is implemented and offline-tested, but it is **not ready for production or paid dispatch**. The design needs 155 Map requests plus seven Reduce/fallback requests for the proposed seven-question screen. No API or model inference was performed; committed expenditure remains $0.469280512 including q057 once.

## Context sizing

| Measure, per question | Min | Median | P90 | Max |
|---|---:|---:|---:|---:|
| Occurrences, including supplemental | 25 | 72 | 103 | 106 |
| Regex word/punctuation proxy tokens | 5,946 | 24,511 | 37,657 | 54,516 |
| Distinct source tags | 1 | 19 | 29 | 34 |
| Map chunks | 2 | 20 | 30 | 36 |

All 59 contexts were chunked losslessly in the dry run, with 1,159 chunks; none meets the 4,000-proxy-token short-context bypass. The threshold and 6,000-token chunk target are operational defaults, not experimentally optimized. A 64-chunk limit and 32,000-token source-group safety limit fail closed. Thirty-two chunks exceed the target to keep detected table-bearing source/region groups intact. The 633 table-marked occurrences are keyword/format flags, not an authenticated count of tables. Source-level sizes and positions are in WP1 JSON. A source tag is provenance, not proof of semantic dependency. q150 parses and chunks without changing the frozen parser, and its protected supplemental evidence is retained; this does not change its prior reranking fail-closed status.

All 118 saved message contents were text strings and no image attachments were present in those messages. The implementation **does not support unbound image/multimodal messages**: it returns Original CP instead. Unmarked multi-block tables and cross-source dependencies cannot be authenticated from existing metadata, so preservation of every possible relationship is not proven. The dry run shows no splitting of recognized table-marked source/region groups; it does not establish universal table integrity.

| Probe question | Map chunks |
|---|---:|
| q029 | 18 |
| q009 | 21 |
| q052 | 26 |
| q183 | 24 |
| q252 | 24 |
| q025 | 16 |
| q061 | 26 |

## Experimental interface and tests

The source-tag-based chunker gives each occurrence a request-bound SHA-256 ID, keeps source/region groups separate, preserves occurrence multiplicity and original intra-source order, and validates chunk membership. Map instructions request structured evidence cards rather than answers. The host rejects malformed cards, fabricated source/block IDs, ungrounded verbatim excerpts and unsupported exact fields. Exact field matching authenticates text, not semantic entailment or completeness. Empty extraction and any invalid or missing map cause Original CP fallback rather than treating missed evidence as a genuine NA. Reduce includes cards plus original verbatim blocks, expands detected table-bearing source groups, and preserves the entire original supplemental suffix. It does not establish that an unselected passage is unimportant.

Focused tests: **4 passed**. These cover 59-question source/occurrence coverage, isolated competing sources, q150, card rejection, empty/error fallback, table-group expansion, a synthetic frozen-parser output and Layer 2 packet interface, and fail-closed unknown multimodal binding. Parser and Layer 2 interface compatibility on a synthetic response is not a guarantee about model outputs, E5 behavior, or semantic correctness. The historical implementation manifest records hashes for Layer 2 but not the baseline scorer, parser, E5, CP archive and C; 17/17 recorded entries match. Therefore complete historical hash equality for those other assets cannot be certified from that manifest; none was edited.

## Budget: estimates, not authorizations

Existing configuration uses the same M1 for Map and Reduce; no authenticated cheaper Map configuration was identified. Cached tokenizer message-content counts are local estimates, excluding provider framing. At $0.036/million input and $0.50/million output tokens, assuming 512 output tokens per Map, 1,024 per Reduce and Reduce input at 25% of baseline, the 162-call first screen is **$0.055122328 expected incremental**. These are unmeasured assumptions: table expansion, preserved supplemental evidence, card overhead, failures and original-CP fallback can raise costs. An 80–90% context reduction has not been demonstrated.

Three total Reduce samples per question reuse Map cards: 155 + 21 = 176 calls and approximately $0.066124184 under the same assumptions. Shared Maps make Reduce samples conditionally dependent. The exact minimum cap needed to finish cannot be known before actual settlement. Under a $0.041844736 reservation for each sequential call, the first request needs at least $0.511125248 cumulative cap. Expected last-reservation peak is approximately $0.565907315 for 162 calls and $0.576873726 for 176 calls under a uniform-cost assumption; these do **not** guarantee completion. Worst-case guaranteed caps assuming every call consumes its full reservation are $7.248127744 and $7.833954048, respectively. Recheck provider pricing and framing before any authorized dispatch.

Full 59: 1,159 Map calls, plus 189 historical-baseline E5 calls as a purely illustrative consumption scenario, yield $0.530701948 incremental; five Reduce calls for each question (295) yields $0.614896968 incremental under the same assumptions. The actual unchanged E5 consumption and new Reduce lengths are unknown. These numbers exclude any original-CP controls, retries and execution overhead.

The JSON contains exact intended chunk identifiers and question-by-question order, and explicit probe gates including recovery, citation and abstention guards. Any future execution requires separate authorization, actual safety and protocol checks, and a budget decision; the present work makes no downstream improvement claim.
