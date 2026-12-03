# Prompt placement audit and provisional backbone

PRV + R_v2_tbl is frozen provisionally for development at official score **0.8934**, 54/60 answer accuracy, using the already-completed evaluation. The result is exposed development evidence, not held-out validation; the 58-question sensitivity excluding the two reused screening questions is tied at 0.8898. The freeze records reconstructed full request hashes and hashes of the existing summary, paired results, and reuse map. Reconstruction matched all 60 recorded 12-character request hash prefixes. No evaluation was rerun.

> Correction: The O2 description in the original version of this report was wrong. The verified reconciliation and factorial screen are in `FACTORIAL_SCREENING_REPORT.md`; they supersede the Oracle and screening descriptions below.

## Assembly and Oracle reconciliation

PRV and the R_v2 reconstruction append selective-recovery and V1 blocks after the existing user message, whose final cue is `JSON Answer:`. The underlying B5+RAFR message can already have source-tagged raster evidence after that cue. Thus relocating only PRV's newly added blocks would leave other post-cue evidence behind. The opt-in adapter moves the entire validated sequence of post-cue source blocks before the cue, within the same user message. It retains their original text, order, source metadata, answer contract and all other messages; it adds a newline separator and fails closed on unknown suffixes or an ambiguous cue. The production default is unchanged.

The actual saved Oracle requests all have the question marker, and no source content follows their answer cue: 9 O0, 7 O1, 8 O2 and 4 O3. O1 inserts verified nodes before `Question:` while retaining the original context. For all eight saved O2 requests the first source tag follows `Question:`, so the builder took its fallback and prepended verified nodes to the complete original user message; O3 did likewise with an added operand note. O2 adds gold-selected evidence and front-loads it, so its improvement is not an estimate of a placement-only effect. These are diagnostic, gold-informed probes, not deployable settings.

## Offline variants against the frozen backbone

Both arms reconstructed 60/60 requests with no adapter failures, within the 256,000-byte request limit. Placement-only changes 29/60 bodies, including 26 answer-successful controls and three answer failures. Child-descent-plus-placement changes 39/60, including 34 successful controls and five failures. The two arms are independent comparisons with the same frozen backbone; no answer accuracy or score for either arm can be inferred without model responses. The audit checks relocation byte-for-byte apart from its separator, other messages and request fields, and original complete source blocks between arms. The q004 guard remains mandatory and unresolved.

For q176, placement alone leaves the backbone unchanged and lacks the required target span. Child descent adds `ebert2024:sec6:p6:s245`, including its disclosure antecedent and the sentence about reduced transparency and accountability; the complete tagged source block appears before the answer cue in the serialized candidate. This verifies propagation, not answer correctness.

## Matched screening and budget gate

The prepared exposed-development screen includes q004, q029, q176, q189 and q252 plus genuinely changed, answer-successful controls q061, q150, q190, q221 and q471. Each control has a different candidate request from the backbone in both arms. q176 has no placement-only change and is evaluated only for the combined arm. Identical candidate bodies across arms are deduplicated: 19 arm/question rows correspond to 16 unique fresh requests, with no exact-SHA response found in the scanned JSONL stores. The retained backbone responses are reused. Local conservative reservations sum to **$0.094827940**, conditional on the locked local pricing and byte/token reservation assumptions; retries, current pricing and provider context eligibility are not verified. This is not an authorized spending cap. Inspect the manifest, confirm pricing, cache and retry policy, and obtain a separate budget authorization before any dispatch. No paid calls were made here.

S, B and numerical canonicalization remain on HOLD. No zero-touch set was exposed and Stage 19 was not started. Focused tests: 12 passed.
