# Reader closeout: lossless quote repair and semantic capability

The original pilot results remain unchanged: six Reader outputs failed the frozen exact-quote gate and the dependent Reasoners were blocked. This audit uses the saved outputs, makes no paid calls, makes no new Reader or M1 inference, and does not modify frozen CP, the six original failures, or q057's reservation.

## All-observation source mapping

Every observation in each of the six blocked outputs was checked against source-tagged text in its exact CP input, retaining source ID and order. `QUOTE_MAPPING_AUDIT.json` records each original Reader quote, every matching source offset, reconstructed exact source text, and matching method. A full case is recoverable only if **every** observation maps to a single distinct original text under its claimed source ID and the unchanged assembler accepts the complete reconstructed JSON. Repeated occurrences of the same source text are recorded, not presented as a uniquely identified occurrence.

| Case | Observations checked | Exact as generated | Reconstructed formatting | Result |
|---|---:|---:|---:|---|
| q009 | 11 | 9 | 2 whitespace | Fully mapped |
| q029 | 5 | 4 | 1 whitespace | Fully mapped |
| q176 | 1 | 0 | 1 line-wrap dehyphenation | Fully mapped |
| q004 | 7 | 6 | 1 whitespace | Fully mapped |
| q112 | 1 | 0 | 1 whitespace | Fully mapped |
| q252 | 7 | 6 | 1 whitespace | Fully mapped |
| **Total** | **32** | **25** | **7** | **6/6** |

Whitespace normalization only identifies a candidate; the repaired note contains the original contiguous source characters, never the normalized text. For q176 the Reader had joined words split by a source line-wrap hyphen (for example `con-\nsumption`); the mapping restores the exact original characters and retains the source's `theryby` spelling. The q252 AWS passage occurs twice with identical original text under the same source ID, so source-level attribution and quote content are established but a unique occurrence is not. All 32 reconstructed quotes pass the original assembler's exact attributed-source and size checks; all six assembled Reasoner request hashes and full bodies are frozen in `REPAIRED_REASONER_REQUESTS.jsonl.gz`.

This establishes a **formatting-only explanation for the seven exact-string gate mismatches**; it does not establish semantic fidelity, completeness, correct operand assignment, or that the Reader did not choose irrelevant or context-stripped facts. No observation was dropped, rewritten for meaning, or replaced with a more convenient span. Full original CP evidence remains available to the Reasoner.

## Note quality and scope

* **q009:** Notes include GPT-3 training values and several household benchmarks, but they also include an IEA 42.4-GWh excerpt whose immediately preceding source sentence identifies **GPT-4**, not GPT-3. The Reader's selected quote omits that antecedent. Anthony's estimate likewise begins with “this” and leaves its preceding computation context outside the note. These are genuine scope/association risks despite exact source mapping; they are not corrected or removed by this repair. Multiple household reference choices remain plausible.
* **q029:** Notes represent multiple figures and retain `as high as`, 2023 AWS WUE, and consumption/withdrawal distinctions. The 3.14-L/kWh quote omits the immediately following source qualification that the cited water calculation includes hydropower; competing 1.8-L/kWh text explicitly excludes hydroelectricity. This missing qualification may affect a comparison and prevents claiming the note is semantically complete. The original context remains unchanged.
* **q176:** The repaired excerpt retains the direct transparency/accountability reduction and the downstream oversight/market-response relationship. The marker’s formatting error was recoverable; no substantive factual alteration was found in the mapped quote. It may still emphasize a source interpretation over others.
* **q004:** Notes retain the reported “over 40x,” the source figures and competing context. The GAO rows and Strubell row are copied without their table headers, so their numbers' column meanings are not self-contained. The nearby original source headers remain in the CP context; the note can still anchor the Reasoner to decontextualized rows.
* **q112:** The only selected text uses the phrase “Elephant in the Room” metaphorically for AI. It does not state the mass of an animal and should not be treated as direct evidence of an elephant's weight. An inability to find a relevant passage is not proof of absence across all evidence, nor does this diagnostic itself decide abstention.
* **q252:** The notes distinguish an expert's 4-year GPU statement, an internal 4-year assumption, a theoretical five years, and sources about **servers**. One lifetime-series excerpt omits the preceding sentence specifying servers, although a following separate note mentions servers; merely placing them side-by-side does not guarantee the relationship is understood. Neither source proves the question's specific population-wide 2024 average.

No invented source ID or unsupported numerical character was found in the mapped quotations themselves. That narrow result must not be confused with absence of misleading selection, missing contextual boundaries, or validity of a conclusion derived from them.

## What the pilot tested

The completed intervention was an **extractive Reader**: its schema allowed only source IDs and verbatim quotes and explicitly forbade summaries, calculations and conclusions. It could demonstrate question-conditioned evidence selection, and some selected source passages themselves state relationships (q176), scope conditions (q029), or competing values (q252). It did **not** ask the Reader to explicitly encode relationships among passages, label denominators, distinguish statistical quantities across sources, or explain why two interpretations are compatible or competing. Such relationships may be implicit in neighboring excerpts, but their extraction does not establish the Reader understood or communicated them. Scope stripping in q009/q004/q252 shows the practical difference.

A grounded **Semantic Reader** that explicitly represents question-conditioned relationships, scope and competing interpretations in addition to anchored evidence would therefore be a materially different intervention from this extractive pilot, even with the same model and unchanged native M1. It would introduce a new semantic-generation step, with its own risks of invented relationships, unjustified operand bindings, scope collapse, hidden answer selection and Reader anchoring. The failed extractive pilot neither validates nor rules out that different hypothesis. No semantic Reader, verifier, routing, selection or new challenger is implemented or prepared here.

## Repair-only ablation, budget gate

`REPAIR_ABLATION_MANIFEST.json` prepares **six dependent Reasoner calls**, one per previously blocked case, with no Reader calls. Their notes contain every saved observation in its original order and source identity, remapped only to the original source characters. The native CP context and output contract are unchanged. Exact full-body and wire SHA-256s are frozen. This is a **separate exploratory repair ablation**, not a retroactive success of the 12-question pilot, and the original pilot's invalid-output failures and failed acceptance gates remain intact. Report each result against all prior compatible native exact-body responses for that question and alongside its original blocked result. The six-case sample is selected by failure and cannot establish a general pilot recovery rate or justify promotion.

Expected additional cost is **$0.007921656**, or **$0.008713822 with a 10% buffer**. It uses per-question measured native input, the public-template input delta for the exact repaired body, and the six completed same-pilot Reasoners' mean billed completion of 543 tokens including reasoning; it assumes no cache discount. Maximum body size is 174,130 bytes and maximum measured public-template input is 42,221 tokens before 8,192 output; provider hidden framing remains unverified.

The separate conservative reservation is **$0.041844736 per request**, with projected sequential peak **$0.048496108** and total six reservations **$0.251068416** (not expected expenditure). The buffered expected cost is below a single reservation, so it cannot itself serve as a workable hard cap. A separately authorized cap, refreshed Wafer endpoint and pricing checks, sequential settlement and stop-on-uncertain/no-retry policy are required before any call. q057's **$0.008842312** remains separate and untouched. No automatic promotion or Stage 19.
