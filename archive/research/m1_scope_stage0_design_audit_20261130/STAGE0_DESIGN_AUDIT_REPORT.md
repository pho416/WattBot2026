# Stage 0: M1 scope and citation-attribution design audit

**Recommendation: evaluate an answer-locked citation pass first, then independently test a scope-aware answer prompt.** This is a staged design, not an implemented architecture or authorization for a pilot. The evidence supports a testable question-scope hypothesis for q029 and q025, but it does not establish a single cause for all citation loss. q052/q183 contain a useful range-endpoint cue with real precision ambiguity; q009's household benchmark is underspecified. An answer-locked pass can protect the answer field only with future host-side enforcement; it can still degrade citations or fail.

All findings use exposed frozen CP A, prior audits and saved response explanations. No inference, paid calls, code/prompt/parser/E5 changes or strict zero-touch questions were used. The [exact prompt inventory](WP1_M1_PROMPT_INVENTORY.json) and [prompt audit](WP1_M1_PROMPT_AUDIT.md) record the frozen source messages, request hashes, current generation configuration and parser references.

## Current prompt and scope gaps

The frozen system requires context-only evidence, `is_blank` for unsupported answer value and citations, and a value expressed in `answer_unit`. Its appended serialization contract explicitly says an `is_blank` **unit** means unitless, not abstention. The user prompt repeats context-only/units and specifies `[lower,upper]` for ranges. The schema is a strict JSON object with `explanation`, `answer`, `answer_value`, `ref_id`. The instructions do not explicitly require full-context scanning, qualifier/scope comparison, distinguishing differently scoped facts from contradiction, or claim-bound citation exclusion. They also do not instruct early stopping; an early-anchor explanation remains a hypothesis, not a demonstrated causal command.

- **q029:** A repeatedly used hydro-excluded 1.8; C repeatedly used the separately reported national-average 3.1. A general qualifier check is testable, but no ordering difference proves its causal mechanism.
- **q252:** C abstained 3/3 after discussing a direct four-year estimate and other server/theoretical figures. Different subjects and qualifiers should not automatically count as contradiction, but the direct passage does not establish the question's exact 2024 population; a valid abstention remains possible.
- **q025:** Wu's capacity share and Luccioni's PPA share are different properties even when both mention 30. A source's topical relevance or numeric match is not proof it supports the answer.
- **q004/q293:** numeric precision and exact answer strings vary; neither generic rounding nor an answer paraphrase rule is established. The historical q004 failure remains unwaived.

Parser compatibility requires the existing four fields, supported unit and range serialization, and visible known `ref_id` values; the parser's tolerant recovery is not a license to rely on malformed JSON. The parser may collapse missing/malformed value and explicit `is_blank`, so an instruction cannot guarantee the requested distinction. A future pilot must audit raw responses separately and fail on parse uncertainty.

## q052, q183 and q009: wording versus source

The [verbatim audit](WP2_AMBIGUOUS_CASES_VERBATIM.json) includes exact questions, gold answers/citations, five baseline explanations and authenticated original source blocks. The long and short Luccioni blocks are byte-identical across q052 and q183.

- q052 asks for the **“very top of the range”**, while also saying “average.” The source prose gives the range endpoint and a rounded image-generation mean as 2.9; its table gives 2.907 as the image-generation mean. **ACTIONABLE_BY_GENERAL_SCOPE_RULE**, narrowly: recognizing an explicit range-endpoint request is a testable general distinction, not proof the question uniquely requires one precision or a reason to round every mean.
- q183 asks for the average for 1,000 image-generation inferences but does **not** specify a table or required precision. The table's 2.907 and rounded prose mean 2.9 are both present. Its gold prefers 2.907, but source text does not by itself establish a universal rule selecting table precision. This is an ambiguity and an essential negative control; q052 and q183 are not verbatim-identical questions, but their gold preferences cannot be generalized merely from numerical closeness.
- q009 asks for US household-years without selecting a household population, year, benchmark or scalar/range. Jegham residential, WPF single-family and the Shehabi approximate average are plausible scoped conversions; gold Patterson is absent from the frozen context. **IRREDUCIBLE_AMBIGUITY_DO_NOT_OVERFIT** means underspecified by this question and visible evidence, not that no additional source could ever clarify it.

## Eight unique citation-only losses

The table reports benchmark document-reference comparisons, not judgments that each FP source is false or each visible FN source supports the claim. Losses are total official-score **question-points**, not percentage points of the 59-question mean. q156's oracle gain also changes the numeric candidate, though both values pass the scorer; it is not a pure same-answer citation choice. The [JSON](WP3_CITATION_8Q_PRECISION_RECALL.json) and [CSV](WP3_CITATION_8Q_PRECISION_RECALL.csv) include all source IDs, exact fractions, selected explanations, source-tag locations and uncertainty.

| Q | E5 / saved-candidate oracle | Citation P / R / F1 | FP under gold-reference scoring | FN under gold-reference scoring | Loss points |
|---|---:|---|---|---|---:|
| q086 | .800 / .800 | 0 / 0 / 0 | gao2025, guidiburden2024 | shehabi2024, wpf2026: tags present; claim support unverified | .2000 |
| q138 | .8667 / .8667 | 1/3 / 1/3 / 1/3 | guidi2026, morrison2025 | shehabi2024 tag present; bolaoszuiga2026 tag absent | .1333 |
| q150 | .9143 / .9143 | 2/5 / 1 / 4/7 | chen2025grid, hybridcluster2024, li2025b | none | .0857 |
| q156 | .900 / .9333 | 1/2 / 1/2 / 1/2 | dodge2022 | strubell2019: tagged bibliography fragment at main block 91; Patterson block 2 co-refers to Strubell, but direct PUE support is not authenticated | .1000 |
| q171 | .9333 / .9333 | 1/2 / 1 / 2/3 | glc2025 | none | .0667 |
| q190 | .900 / .9333 | 1/2 / 1/2 / 1/2 | morrison2025 | luccioni2024 tag absent | .1000 |
| q252 | .9333 / .9333 | 1/2 / 1 / 2/3 | morrison2025 | none | .0667 |
| q025 | .9333 / 1.000 | 1/2 / 1 / 2/3 | wu2021b | none | .0667 |

Source-specific interpretations matter. q025 and q171 have documented scope mismatches; q150's Hybridcluster can support a necessary operand despite being non-gold; q190's Morrison can corroborate a separate study; q252's Morrison supports a separately stated assumption in the selected explanation. For q086/q138 and other items, the saved explanation does not establish a source-to-claim binding, so the per-ID reason remains unresolved. A source-tagged block can be a bibliography or unrelated fragment; co-reference inside a cited block does not make the referenced article's own passage visible.

**Reconciliation of the prior .719 estimate:** total loss is exactly **0.819047619** question-points. The prior .719 recoverable / .100 absent figures allocated equal point shares to individual reference items; because F1 is nonlinear, those allocations are not an exact achievable split. Under a deliberately gold-assisted *reference-tag-only upper-bound* that permits selecting every gold ID with a visible source tag and no other IDs, the minimum residual from absent gold tags is **0.106666667** and the maximum not ruled out by tag absence is **0.712380952**. This is still optimistic: e.g., q156's visible Strubell tag is bibliography-only and source support is unverified. No gold-free selector is established.

Under that explicitly defined upper-bound accounting, mutually exclusive question classes are **0.285714286 precision-only**, **0 recall-only**, and **0.426666667 mixed FP + FN**. Mixed loss cannot be additively assigned to pruning or recall without an arbitrary allocation convention; q086 illustrates the interaction because neither pruning alone nor adding references alone reproduces the joint correction. These figures are not a claim that a citation pass can recover them, nor an addition to the already counted saved-candidate oracle.

## Stage 1 design, not execution

The [design](WP4_STAGE1_DESIGN_AND_BUDGET.md) drafts domain-general instructions that preserve the existing output schema and avoid source IDs, question-specific terms and gold tolerances. It proposes a 22-question cohort: all eight citation-loss cases, q029, q052 as a precision/role control, q183/q252/q004/q061/q112/q150 and other existing guards, four designated split-pool controls, and four stable successes selected using seed 20261130. q009 is not an answer-target because its scope is unresolved. q150 uses original A; its invalid C is not repaired.

A fresh one-sample three-arm design—A, its locked attribution pass, and an independent scope-prompt candidate—would require **66 calls**, with historical mean cost **$0.089562** and mean-cost projected peak reservation **$0.561152816**. An independent fresh three-sample version requires **198 calls** before any E5 continuation; maximum generation and paired attribution continuation reaches **330 calls**. These are forecasts, not guarantees. The existing **$0.041844736** sequential per-call reservation remains; the first future call would require cumulative cap at least **$0.472947816**, and any future cap must be explicitly authorized. Worst-case bounds and a smaller citation-first alternative are in the [budget JSON](WP4_STAGE1_DESIGN_AND_BUDGET.json). S1 cannot approve promotion; the plan defines parser/lock, false-abstention, q004/q025/q183/NA, citation and matched native/E5 gates for later review.

The 32-call S2 ledger reconciles prior $0.408360176 + $0.022742904 = **$0.431103080**, including q057 once. No spending, local Qwen inference, or pilot was initiated in this audit. All historical failed gates, frozen CP and Exact Adaptive E5 remain unchanged.
