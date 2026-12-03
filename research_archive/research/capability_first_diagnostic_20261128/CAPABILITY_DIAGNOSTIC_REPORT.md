# Capability-first diagnostics — preparation, not evaluation

No paid calls, selector, verifier, QSG, P3 variant, backbone change, or Stage 19 access. Exact Adaptive E5 is frozen; B2/P3 remain closed. The earlier answer-conditioned citation oracle has only **+0.001694915 mean** headroom and is not a path by itself to 0.96.

## Capped attribution learning

A no-gold packet was frozen before writing these labels: q025, q190 and q134 only, three saved adaptive-window responses each. Sixteen cited-source/response judgments were recorded: **13 direct support, 2 scope mismatch, 1 corroboration, 0 topical-only, 0 uncertainty**. Zero in a class means this deliberately small set did not contain that label, not that the capability is solved. Both q134 references support different required operands; neither alone establishes the complete ratio.

| Case | Question-backed requirement | Frozen attribution observation |
|---|---|---|
| q025 | “all Power Purchase Agreements (PPAs) purchased by corporations worldwide” | `luccioni2025a` directly reports the PPA share (3/3 responses); `wu2021b` reports renewable-energy capacity, a measurement-scope mismatch (2 responses). |
| q190 | “measure energy consumption during inference runs” | `zschache2025` directly supports the package claim (3/3). `morrison2025` is separate-study corroboration in sample 1 and direct support for the explicitly separate study claim in sample 2. The question does not name a study, so a particular paper is not an explicit requirement. |
| q134 | “popular ten-times claim” and “full AI augmentation” | `luccioni2025c` directly supports the reported popular claim; `vanderbauwhede2024` directly supports the separate 60–70× estimate (3 responses each). The calculation still depends on both. |

The packet contains no gold answers or reference labels, and all 16 labels were recorded before any new score comparison. All six unique source excerpts also matched their hash-verified source PDFs after digit-preserving normalization. **However, the same analyst had already seen prior gold and audit outcomes. This is not an independent, genuinely blinded annotation and must not be represented as one.** A truly gold-blind assessment requires a fresh annotator given only the frozen packet. No correct/incorrect requirement label is assigned where the question has no verbatim supporting phrase; units supplied solely in metadata and source preferences inferred from gold are not treated as explicit question requirements.

## Explicit requirement versus unresolved choice

- q025 explicitly says “in 2020” and “all Power Purchase Agreements (PPAs) purchased by corporations worldwide.” A particular paper ID is not named; reference-list preference is not scored as an explicit requirement.
- q190 explicitly asks for a package used to “measure energy consumption during inference runs.” It names no study or source, so preferring either cited paper is ambiguous and excluded from requirement-correctness scoring.
- q134 explicitly asks “How many times larger” the independent estimate is than the “popular ten-times claim,” establishing ratio direction; the target entities and relationship are anchored in the question, not derived from gold.
- q052 explicitly asks for “the very top of the range reported across tasks” and also says “average energy consumption”; q183 explicitly asks for “average energy consumption.” Neither question gives a verbatim decimal-place requirement. Inferring a mandatory precision or source solely from gold is ambiguous and excluded from correct/incorrect requirement scoring.
- q086 explicitly says “most data centers” and “roughly comparable,” but the exact majority evidence, comparability threshold and population are not specified by a verbatim question phrase. Do not turn those unknown details into gold-implied requirements.

## Capability audit

| Required capability | Existing component | Previously measured versus assumed | Verified gap |
|---|---|---|---|
| Retrieval decomposition and fallback | Planner / `planner_controls.py` | **Measured historically:** 39/60 nonliteral plans; 14 budget-exhausted fallbacks; 7 below-budget causes unresolved. This is not semantic-accuracy measurement or proof of the current route. | Planner outputs search queries, not question-anchored requirement proofs, statistical roles or claim-level source support. |
| Statistical roles and ordered operations | `QuestionRequirementContract` | **Schema/fixtures only:** supports numerical roles, ordered operations, comparisons, table requirements and scope. No real-model semantic accuracy on this set established. | Capability to represent a role is not evidence it is inferred correctly; not every numeric/operation field carries a verbatim question quote. |
| Explicit versus ambiguous scope | Requirement contract and Demand Manifest | **Measured offline:** the Demand Manifest has explicit/heuristic/unknown states; the current question-only probe marks q052/q183 relation unknown, and q134/q150 ratio explicit but role order heuristic. Earlier shadow replay corrected source-tag boundaries. | The contract permits an empty scope quote, and Demand may call task metadata explicit; neither automatically meets this diagnostic's stricter “verbatim question phrase” definition for every requirement. |
| Measurement boundaries and populations | Demand Manifest / shadow roles | **Measured previously:** q029 retained separate water/WUE fragments but no verified numerator order or source assignment; q150 retained two question fragments without verifying role binding. | Entity, time, geography and qualifier co-occurrence are not proof that a value belongs to the requested measurement or population. |
| Quantifiers and numerical intent | Requirement contract, Demand Manifest, native M1 | **Measured on exposed responses:** q052 has 2/5 scorer-correct precision forms; q183 has 3/5. The question-only probe does not encode either as a resolved range/mean relation. | No measured general mechanism distinguishes reported endpoints from means or guarantees `most`/`all` scope without overclaiming. |
| Citation claim and operand relevance | Existing source-tag parsing / Evidence Ledger | **Measured previously:** 3,584 shadow occurrences had nearest opening-tag consistency; the capped 16 labels above are exploratory single-reviewer annotations. | Tag consistency and a hash-verified passage do not establish claim entailment, necessity, or whether corroboration should be removed. No trained or validated selection policy exists. |

## Frozen source-grounded contrast set

`SOURCE_GROUNDED_CONTRASTS.json` contains **48 newly authored minimal pairs**, eight pairs per capability, each with the same authenticated source passage on both sides, one changed question factor, distinct source-grounded answers and verbatim requirement phrases. **44/48** pairs use four permitted PDF sources absent from all frozen 59-question CP contexts; the other four use previously exposed sources. “Absent from these contexts” does not establish independence from model pretraining, any earlier work, or the current analyst. Many pairs reuse passages and are correlated; 48 is not 48 independent datasets. Reference-population cases mainly vary methods, hardware baselines or train/test sets rather than demographic populations; reported-versus-derived cases test a reported value against a difference, not every source-precision ambiguity. Citation cases compare two excerpts from one source, not cross-document citation selection. Labels are author-created and have not received independent expert validation.

| Capability | Frozen pairs | Measured pilot result |
|---|---:|---|
| Statistical roles | 8 | not run / 8 |
| Reported versus derived quantities | 8 | not run / 8 |
| Measurement boundaries | 8 | not run / 8 |
| Reference populations / comparison baselines | 8 | not run / 8 |
| Quantifiers | 8 | not run / 8 |
| Citation relevance | 8 | not run / 8 |

Examples include mean versus median, a directly reported factor versus a computed difference, U.S. water withdrawal versus consumption, comparator and dataset scope, `at least` versus `at most`, and choice of the quotation supporting one claim. Both sides use the same source passage. Physical units follow the selected metric; changing a metric with its inherent unit is one semantic factor. The frozen rubric excludes source/requirement ambiguity determined **before** outputs, not wrong or malformed responses. Pair accuracy requires both sides correct; per-side outcomes and exclusions are also reported. Source labels, protocol, prompt and request hashes are frozen; no diagnostic model output has been generated.

## Historical authentication defect

The focused test `tests/test_b2_numeric_normalization_regression.py` records two strict expected failures: the old closed B2 `_norm_pdf` maps `391,509` and `391,123` to the same text, and likewise `70,000` and `70,999`. **2 xfailed**; behavior is intentionally unchanged. A read-only scan flags **at least 20 historically authenticated operand occurrences**, representing **9 distinct question/source/excerpt combinations** across q004, q009 and q086, whose comparison may have been affected. This is a simple-pattern lower bound over the recorded operand excerpts, not an exhaustive scan. The affected claims include the existing remediated option mapping and its PDF-authentication report, and the later constructor plan that inherited those eligibility records. `value_in_excerpt` checks the candidate against the quoted text, not independently against original PDF digits. This is not proof of a false match or a changed experimental outcome. See `LOSSY_AUTHENTICATION_IMPACT.json`; no historical B2/P3 result was reopened or rewritten.

## Smallest pilot and budget

Prepared pilot: **six sequential M1 calls**, one per capability, each containing eight pairs. Model `deepseek/deepseek-v4.1-flash-1017`, `wafer/us`, fallback disabled, temperature 0, medium reasoning, 8,192 maximum output tokens; input/completion ceilings $0.036/$0.50 per million. The public endpoint was read-only checked this turn and was available at those rates, with 1,048,576 context and 943,718 maximum completion. No request was dispatched.

The six exact request bodies, identities and budget are in `CAPABILITY_PILOT_REQUESTS.jsonl.gz` and `CAPABILITY_PILOT_MANIFEST.json`; the rubric and expected labels are stored separately and are not model inputs. Measured message content totals **8,550 tokens using the local Jina XLM-R tokenizer**, with individual counts 1,283 / 1,310 / 1,587 / 1,283 / 1,315 / 1,772. This is **not** the M1 tokenizer, omits server framing, and the local tokenizer emitted a regex warning; it is a cost proxy, not a safe token bound. Output cost uses the historical mean **4,690 billed completion tokens including reasoning** from four M1 constructor calls, although the new 16-answer task may differ.

Expected additional cost **$0.014377800**, with 10% buffer **$0.015815580**. Conservative single-request reservation **$0.041844736**. Forecast sequential peak including prior committed $0.176179676 (q057 included exactly once) is **$0.231190321**. The existing $0.235 limit has **$0.058820324** remaining and is sufficient for this forecast; a higher cap is not forecast to be needed. This does not guarantee completion: actual tokenization or output cost can trigger a safe stop. Crucially, the earlier cap authorized a different diagnostic; **new explicit authorization is still required** even if the same numerical cap is chosen. Endpoint, request identity and actual spend must be rechecked before every paid dispatch.

Focused checks: 5 preparation tests passed; 2 normalization tests xfailed as expected. Contrast/source/label SHA-256 identities are recorded in `CAPABILITY_PILOT_MANIFEST.json`. No k/n claim is made before inference.
