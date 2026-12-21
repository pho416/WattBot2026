# P0 clean implementation and offline dry run

No paid calls or local inference. Committed expenditure remains **$0.533090584**, including q057 once.

## Implementation and verification

- M1-Scope v2 is an isolated opt-in request transform; v1 remains untouched. Exact unified diff is in `M1_SCOPE_V2_PROMPT_DIFF.patch`. All ten Screen A saved original requests were checked: only the system message receives the specified addendum; user messages, context, configuration and output schema remain unchanged. Frozen parser and default prompt were not changed.
- `build_packet` remains unchanged. The reviewed normalization and per-operation isolation replace the prior proposal function. Existing and new focused tests: **11 passed**. Default `verifier=None` fails closed.
- The compact packet includes every cited occurrence, and deterministic numeric/author-year selection includes at most 16 uncited occurrences. The adapter only parses model verdicts; using its opt-in callback treats those verdicts as the host verifier. This is not an independent trusted semantic verifier. Lexical overlap is not proof of entailment, and compact uncited selection can miss evidence.
- Structural gold-leak check passed: packet fields are exclusively the question, locked answer, value, unit, explanation, original citations, abstention, and original occurrence fields. No gold/scorer fields or gold-based selection enter packet construction. The source text itself is preserved verbatim.
- Both additions were scanned against diagnostic IDs and named entities from prior prompt checks; no question-specific terms, entity names, or paper names are in the new prompt text.

## Offline packet sizing

Eight citation-loss cases: q086, q138, q150, q156, q171, q190, q252, q025. Five controls: q004, q029, q009, q052, q061. Proxy tokens use the existing `tokens()` heuristic; CP is the full original user message and packet is the serialized compact packet (including locked fields), so the two include different overhead. Input-token counts use the local tokenizer without model inference.

| QID | Full CP proxy | Packet proxy | Cited included / total | Uncited included | Local input tokens | Wire bytes |
|---|---:|---:|---:|---:|---:|---:|
| q086 | 22422 | 11798 | 12 / 12 | 9 | 12361 | 51882 |
| q138 | 23733 | 5487 | 14 / 14 | 0 | 6420 | 27987 |
| q150 | 31039 | 24659 | 32 / 32 | 16 | 28975 | 104324 |
| q156 | 40680 | 11537 | 13 / 13 | 2 | 16256 | 49692 |
| q171 | 16937 | 9800 | 45 / 45 | 1 | 12589 | 49283 |
| q190 | 33812 | 1197 | 3 / 3 | 0 | 1602 | 6927 |
| q252 | 22539 | 1816 | 7 / 7 | 0 | 2450 | 10288 |
| q025 | 18597 | 9449 | 4 / 4 | 16 | 11485 | 46910 |
| q004 | 24176 | 7946 | 9 / 9 | 5 | 9435 | 39248 |
| q029 | 37873 | 23970 | 25 / 25 | 16 | 28068 | 113417 |
| q009 | 23149 | 4080 | 7 / 7 | 0 | 4763 | 21267 |
| q052 | 27687 | 12967 | 16 / 16 | 9 | 15380 | 61368 |
| q061 | 32893 | 12382 | 0 / 0 | 16 | 14181 | 60080 |

## Screen sizing, not dispatch

Estimates use exact local message-content token counts and the earlier 1,024-output-token assumption per request; input $0.036/million, output $0.50/million. Provider framing, output length, caching and actual billing are unknown, so actual expected cost cannot be exact. Sequenced in the listed order, the peak assumes previous calls settle at the estimate and the last reserves $0.041844736. Worst-case cap assumes all calls consume the full reservation.

Current headroom under $0.580: $0.046909416; under $0.600: $0.066909416; after a first reservation: $0.005064680 and $0.025064680, respectively.

**Screen A** (10 calls; q004, q150, q025, q171, q029, q009, q252, q052, q183, q061): q004: 29236 tokens / $0.001564496, q150: 36693 tokens / $0.001832948, q025: 21688 tokens / $0.001292768, q171: 19920 tokens / $0.001229120, q029: 42001 tokens / $0.002024036, q009: 26331 tokens / $0.001459916, q252: 27565 tokens / $0.001504340, q052: 32533 tokens / $0.001683188, q183: 26182 tokens / $0.001454552, q061: 37928 tokens / $0.001877408. Estimated incremental $0.015922772; estimated cumulative $0.549013356; estimated last-reservation peak $0.588980684; margins vs $0.580: $-0.008980684, vs $0.600: $0.011019316. Full-reservation worst-case cap $0.951537944.

**Screen B, 12 calls (four controls)** (12 calls; q086, q138, q150, q156, q171, q190, q252, q025, q004, q029, q009, q052): q086: 12361 tokens / $0.000956996, q138: 6420 tokens / $0.000743120, q150: 28975 tokens / $0.001555100, q156: 16256 tokens / $0.001097216, q171: 12589 tokens / $0.000965204, q190: 1602 tokens / $0.000569672, q252: 2450 tokens / $0.000600200, q025: 11485 tokens / $0.000925460, q004: 9435 tokens / $0.000851660, q029: 28068 tokens / $0.001522448, q009: 4763 tokens / $0.000683468, q052: 15380 tokens / $0.001065680. Estimated incremental $0.011536224; estimated cumulative $0.544626808; estimated last-reservation peak $0.585405864; margins vs $0.580: $-0.005405864, vs $0.600: $0.014594136. Full-reservation worst-case cap $1.035227416.

**Screen B, 13 calls (five controls)** (13 calls; q086, q138, q150, q156, q171, q190, q252, q025, q004, q029, q009, q052, q061): q086: 12361 tokens / $0.000956996, q138: 6420 tokens / $0.000743120, q150: 28975 tokens / $0.001555100, q156: 16256 tokens / $0.001097216, q171: 12589 tokens / $0.000965204, q190: 1602 tokens / $0.000569672, q252: 2450 tokens / $0.000600200, q025: 11485 tokens / $0.000925460, q004: 9435 tokens / $0.000851660, q029: 28068 tokens / $0.001522448, q009: 4763 tokens / $0.000683468, q052: 15380 tokens / $0.001065680, q061: 14181 tokens / $0.001022516. Estimated incremental $0.012558740; estimated cumulative $0.545649324; estimated last-reservation peak $0.586471544; margins vs $0.580: $-0.006471544, vs $0.600: $0.013528456. Full-reservation worst-case cap $1.077072152.

The packet builder also supports abstentions, but the host lock rejects citation changes for them. Individual request wire bytes are listed above; future execution must check provider limits and reservation before each call. No execution is authorized by this estimate.
