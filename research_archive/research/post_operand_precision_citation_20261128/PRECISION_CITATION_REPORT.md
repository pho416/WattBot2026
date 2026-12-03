# Frozen CP: source precision and citation attribution

Status: **offline investigation; no paid calls or production changes.** Operand organization is closed, ECLL remains shadow-only, q009/q029 remain on HOLD. Frozen PRV + R_v2_tbl remains the provisional backbone and CP remains experimental. No zero-touch questions were used.

## q052/q183: question wording and original geometry

The local original `data/papers/luccioni2024.pdf` has SHA-256 `997025051680fd262e80da571ddb74d2af4e8f023baea9b6d4bd7539d163ab33`, matching the parse manifest. Direct inspection of physical page 6 and its PDF word geometry shows the task row `image generation`, the mean column cell **2.907**, and the standard-deviation cell 3.31. The adjacent caption states energy per 1,000 queries. The prose on the same page states the range 0.06–**2.9** and separately describes image generation as 2.9 kWh. The page image and coordinates are saved as `LUCCIONI2024_PAGE6.png` and `LUCCIONI2024_PAGE6_GEOMETRY.json`.

* q052 explicitly asks for the **top of the reported range**; the prose endpoint is 2.9. It also says “average energy consumption,” so a model can reasonably associate the task with the table's mean. The accepted reference is 2.9.
* q183 asks for the **average** for 1,000 image-generation inferences, without explicitly saying “table” or specifying precision. The table reports 2.907, while the prose reports 2.9 for the same mean. The accepted reference is 2.907, but the wording alone does not uniquely identify the source format.

2.907 is the source's **more precise reported table number**, not proof of a physically exact underlying value. Both 2.9 and 2.907 are source-supported reports; official tolerance rejects their 0.007 difference in either direction. This exposes a task/reference-format ambiguity. A rule keyed to the question ID or known answer would leak gold; globally rounding would break q183 and other controls. The existing optional Stage 17 precision cue asks to preserve source precision but does not resolve which source form a question intends. Its combined contract was previously rejected; that outcome does not isolate the precision clause. It remains OFF and no answer was rewritten.

A general research hypothesis is to distinguish **explicitly requested reporting form** (e.g., a reported range endpoint versus an explicitly named table cell) while preserving uncertainty where the question is not specific. That may help q052 but cannot honestly guarantee q183's gold convention. No policy for otherwise ambiguous reported forms is validated.

## Original-source citation checks

`PDF_CITATION_CHECKS.json` records 22 targeted phrase checks across the citation cases other than q009/q029. All checked PDF hashes match their local parse manifests and each phrase is present on the recorded original physical page. These checks verify text provenance, not full semantic entailment, image/table geometry on every page, or that a secondary source is the intended reference.

* q025: the gold source states almost 30% of corporate PPAs; the additional cited source states 30% of corporate renewable-energy capacity. Related, but measure equivalence is not established.
* q057: the cited prefill/decode and response-length passages are relevant; the reference `tokenpowerbench2025` was absent from the matched prompt. The interrupted q057 request remains financially unresolved and was not retried.
* q086: cited sample capacity ranges and new-facility examples do not by themselves prove a distributional statement about “most” facilities.
* q138: cited original passages distinguish on-site and electricity-generation water, but do not alone quantify the question's conditional “mostly” claim.
* q150: Jegham's projected energy and HybridCluster's 1,287 MWh are source-supported; Patterson also supports the training figure. A non-gold source can be genuinely relevant.
* q156: Dodge reports global 1.59 and a Google fleet 1.10; Strubell reports the 2018 global 1.58 and Patterson reports the GPT-3 facility 1.10. These are not interchangeable merely because a ratio scores within tolerance.
* q171: AGL's capacity-to-withdraw threshold differs from GLC's 30-day-average reporting trigger.
* q190: both cited papers explicitly use CodeCarbon in their own inference experiments; only one of them is the expected reference. Study identity matters.
* q252: GAO reports one expert's four-year lifetime; Morrison describes an internal four-year assumption. Agreement is corroboration of a number, not proof of the question's broad 2024 average.

## Independent offline evaluations prepared

`OFFLINE_EVALUATION_MANIFEST.json` freezes two exposed-development evaluations without using q009/q029. The numerical track separates q052/q183 source-anchored development cases from **37 other exposed numeric controls**, including mandatory q004 and exact/rounded/table/multi-operand controls. This is disjoint from the two target questions, not a previously untouched cohort. Eight additional constructed precision fixtures test explicit range, explicit table, ambiguous average, competing scopes, arithmetic, absent evidence and qualitative controls. Their source inputs and adjudications are stored separately; they were authored after seeing the target failure and are not a blinded external validation set. No candidate answers have been generated for them.

The citation track replays the existing observational mapper on **58** saved CP cases (q009/q029 excluded). All 58 pass its ID-integrity check, including all **nine** remaining official citation-F1 mismatches. The mapper was not supplied metadata-index validation, span anchors, source passages or gold labels; the result confirms visible-ID mapping only. On six independent synthetic source examples with manually recorded expected support, the mapper passes all six IDs, including four examples labeled contradiction, missing operand citation, wrong scope or unsupported population inference. Those results are expected for a component that explicitly does not perform semantic verification; they do not measure end-to-end M1 accuracy. Two synthetic examples demonstrate valid support including a valid alternative source.

A reviewable evaluation must separately measure claim support, source scope, required multi-source completeness, valid alternatives, reference-list F1 and answer accuracy. The present mapper cannot establish those semantics; forcing a minimum citation count or deleting non-gold IDs would be inappropriate. ECLL remains observational.

## Paid-screening decision

**No paid screening manifest is justified yet.** Neither an ambiguity-preserving task-form intervention that resolves the underspecified q183 convention nor a source-faithful semantic citation attribution method has passed the offline evaluations. The synthetic precision set has no candidate outputs, and the existing citation mapper's checks are deliberately not semantic. Preparing a dispatch-ready plan would imply an intervention and passing offline evidence that do not exist. If a general source-form or attribution hypothesis later passes predeclared offline tests and preserves q004, q052/q183, exact-decimal, multidocument, alternate-source and visual controls, a separately budgeted, matched screen can be prepared then. No forced citation selection, global rounding or gold-specific rules are authorized.

q004's historical regression remains unwaived; q052/q183 remain unresolved. The four accepted CP displacement exceptions remain documented. No paid calls, zero-touch exposure or Stage 19 occurred.
