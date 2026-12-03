# Step 8 — source-native research integration

## Verified source boundary

Real execution: Linux `gpu154-4029GPTRT2`, authorized WattBot workspace. The full
621-line master mission was read directly. Existing dirty Git changes are saved
in `source_before.zip`, `git_status.before.txt` and `preservation.json`. No reset,
clean, commit, push, scorer edit, corpus rebuild or GPU allocation is performed.
Windows workers stopped: **explicit USER confirmation**, not a Linux observation.

All three new research repositories have clean Git working trees. Exact pins and
license hashes are in [upstream_pins.json](./upstream_pins.json).

| Repository | Real HEAD | License |
| --- | --- | --- |
| TAT-QA | `870accc41953dcde885aabeb963d94aabdc0fbc3` | MIT, Fengbin Zhu |
| FinQA | `0f16e2867befa6840783e58be38c9efb9229d742` | MIT, Zhiyu Chen |
| Program-of-Thoughts | `850399c3eff8c37458a9d642c4a98df287f50f3a` | MIT, wenhu chen |

Paths are under `../../../../../research_upstream/`. No dataset answers from
these repositories are used to optimize WattBot. No training stack is installed.

## Actual execution and mapping

| Upstream implementation | Native mechanism and contract | WattBot use / incompatible parts |
| --- | --- | --- |
| TAT-QA `tag_op/prepare_dataset.py`, `tag_op/data/tatqa_dataset.py::TagTaTQAReader._to_instance`, `TagTaTQATestReader._to_test_instance` | Question/table/paragraph tokenization, token-to-cell/paragraph indices, masks and numbers. `table_tokenize` / `table_test_tokenize` preserve cell ordering; `paragraph_tokenize` / `paragraph_test_tokenize` build text indices. `get_order_by_tf_idf` orders paragraphs. `_concat` / `_test_concat` fit a bounded encoder sequence. | Our existing native Kohaku hierarchy and passage ordering remain primary; no replacement with TAT-QA TF-IDF. Original PDF spans/cells replace dataset-only indices. Grounded candidate numbers retain exact offsets; they are **not predicted TAGOP tags**. |
| TAT-QA `tag_op/predictor.py` → `tag_op/tagop/model.py::TagopPredictModel.predict` → `modeling_tagop.py::TagopModel.predict` | RoBERTa representations, table/paragraph tagging, segmented token-to-cell reduction, learned operator and scale heads, top-two operand scoring and learned order for noncommutative operations. Native span grouping: `get_continuous_tag_slots`; collection/span selection: `get_span_tokens_from_paragraph`, `get_span_tokens_from_table`. | **Actual hash-pinned original `get_continuous_tag_slots` executes** in `operand_inventory`, using a sentinel and numeric-line tags to expose contiguous source windows. This is limited helper reuse, not the trained TAGOP model. No pseudo-confidence or claim of learned TAGOP selection. |
| TAT-QA `tag_op/data/data_util.py::get_operator_class`, `get_operands`, `facts_to_nums`, `SCALE`; `tatqa_utils.py::to_number` | Operator labels SPAN-TEXT, SPAN-TABLE, MULTI_SPAN, COUNT, SUM, AVERAGE, TIMES, DIVIDE, DIFF, CHANGE_RATIO; output scales empty/thousand/million/billion/percent. Training label heuristics compare derivations/facts **with answers**. Model prediction uses its trained operator/order/scale outputs. | Existing `numeric.calculate` already provides source-leaf symbolic multi-step operations and Decimal dimensional conversion. **Do not run answer-dependent label heuristics at inference**, copy float rounding, strip scientific qualifiers, or assume a learned financial scale transfers to scientific units. |
| FinQA `code/retriever/Main.py`, `Test.py`, `Model.py::Bert_model.forward`, `finqa_utils.py` | Learned question/evidence pair classifier selects text sentences and rendered table rows. Contract uses pre_text/post_text/table, indexed retrieval results and scores. | Native Kohaku planner/Jina/frequency aggregation/parent expansion remain intact. No untrained BERT retrieval stack or gold_inds is used. |
| FinQA `code/utils/general_utils.py::table_row_to_text`, `remove_space`; `code/generator/Convert.py::convert_test` | The corrected row template binds row label + column header + cell; ranked selection within topn/max_len, then restores pre-text/table/post-text source order. Training-only `convert_train` inserts gold_inds. | **Actual pinned original renderer and whitespace helper execute** in the candidate inventory. Generated row prose is explicitly navigation-only; citations reference original text/cell geometry, never rendered prose. Native passage order is retained. No copying gold insertion or financial-specific truncation as scientific evidence completeness. |
| FinQA `code/generator/finqa_utils.py::read_mathqa_entry`, `prog_token_to_indices`, `convert_single_mathqa_example`; `Model_new.py::Bert_model.forward` | Extracts numbers/token indices and visible table row labels; builds pointer option masks; learned LSTM decoder selects operators/constants/operands and intermediate `#step` references. | WattBot binds expression fact leaves to exact numeric-token offsets or table cells, explicit numerator/denominator requirements and scoped source evidence. This is a **documented adaptation**, not execution of FinQA's trained pointer decoder. Arbitrary constants and unmatched options remain forbidden. |
| FinQA `code/evaluate/evaluate.py::eval_program`, `str_to_num`, `process_row` | Validates four-token operation steps, executes allowlisted arithmetic and table row reductions with intermediate results. Floats, percentages, financial `const_*`, `greater` yes/no. | Existing Decimal expression tree already covers transferable arithmetic/provenance. No copied float executor, percent guessing or finance-only table reductions. Lists are extended losslessly; operations continue to require bound facts. |
| PoT `run_tatqa.py::create_reader_request_processed` and inference loop → `tool.py::parse_api_result`, `safe_execute`, `floatify_ans`; `synthesize_program` for solver-style tasks | Few-shot table/text → generated Python → interpreter, then scale/answer evaluation; old `code-davinci-002`, 1 greedy or 30 sampled programs. SymPy/NumPy/CVXPY/statistics and func_timeout. | Computation/reasoning separation is already present in WattBot. **No PoT execution code is integrated**: `safe_execute` calls unrestricted `exec`; timeout is not a sandbox, and `floatify_ans` drops list elements. `simplify_ans` can turn zero into missing. Preserve our allowlisted Decimal interpreter and source-leaf citations instead. |

TAGOP assumes supervised mapping/derivation/operator/order/scale labels, RoBERTa
large, Python 3.7/PyTorch 1.7/torch-scatter; its README describes roughly two days
on a 32-GB V100. FinQA assumes trained BERT/RoBERTa retrieval and pointer decoder,
PyTorch 1.7.1 / Transformers 4.4.2. Neither entire stack/checkpoint is installed
or validated in the existing Python 3.11 CPU environment. PoT's obsolete paid
completion entry points and unrestricted generated code are not production-safe.

## Diagnosed failures, not generic audits

- `q222`: Gemma-family/Gemma2 identity ambiguity, borrowed/missing unit header,
  invalid cell coordinates. Table/header binding and scope recovery are needed;
  dividing nearby values is not sufficient scientific proof.
- `q243`: exact benchmark/model/parameter passage missing despite broad document
  retrieval. Real native recovery expands 48 original unique packets to 72 in
  2.460 s on CPU, zero paid calls. This **does not establish answer accuracy**.
- `q213`, `q291`: adequate source passages/semantics but categorical output repeats
  a question-named object/modal prefix. Original line breaks also defeated exact
  serializer membership; whitespace-only matching fixes this without altering
  source punctuation or stored original spans.
- `q508`: acronym/level noun-phrase overlength; previously verified alias contract
  retained. Explicit True/False to 1/0 remains lossless, including blank-unit tasks.
- `q135`: semantically correct Boolean but different cited source than scorer
  references; no gold-reference-driven citation rewriting is introduced.
- Previously diagnosed figure/equation fidelity is not solved by operand regexes,
  table detection or locating an image. No precise chart values are invented.

## Production implementation

- [upstream_mechanisms.py](../../../../wattbot/upstream_mechanisms.py): hash-checks
  audited original files, compiles **only** their named pure helpers; imports none
  of the research model/dependency stacks. No model-generated code executes.
- [evidence_selection.py](../../../../wattbot/evidence_selection.py): question-only
  contracts; original numeric-token inventory/spans and table cell/header navigation;
  explicit requirements and expression-operand roles; source-backed entity/year/
  metric/scenario/unit bindings; strict critical year/version anchors; numeric
  offset, adjacent-unit and scale checks; citations include bound scope evidence.
- [kohaku_recovery.py](../../../../wattbot/kohaku_recovery.py): proof-planned bounded
  queries through the **same pinned `RAGPipeline.retrieve`**, Jina embedding, store,
  dedup, frequency ranking and parent expansion. Only the recovery planner is an
  explicit pass-through for already generated queries. No generic RRF/hybrid
  search or extra paid planner. Diagnosed cell/header/unit failures permit at most
  two original bound pages of table extraction, cached by PDF hash; no blind
  all-table augmentation or index write/rebuild.
- [scientific.py](../../../../wattbot/scientific.py)::refine retains two proof
  attempts/native fallback; adds injectable prompt/evaluator/incompleteness callback
  so historical default prompt behavior remains reproducible. `evaluate_proof`
  now supports bounded numeric/categorical lists without dropping elements.
- [numeric.py](../../../../wattbot/numeric.py)::calculate adds bounded compatible
  lists, preserving Decimal zeros/units/order/source leaves and existing operators.
- [answer_serialization.py](../../../../wattbot/answer_serialization.py)::predicate_phrase
  removes only an exact question-named object and explicitly requested considering
  prefix from an original-supported categorical action. Keeps negation, references,
  explanation, original quantities and source spans. Internal proof remains separate
  from concise `submission.answer_value`.
- [kohaku_production.py](../../../../wattbot/kohaku_production.py)::refine_native is
  shared by the actual `answer` production entry and controlled ablation, not an
  unused parallel pipeline. Evidence selection has its own Boolean policy switch
  and promotion receipt; new source hashes intentionally invalidate old policies.
  Old policies/configurations/predictions are preserved, never silently overwritten.

Limits: semantic decomposition/relevance, operand/header association beyond
explicit lexical checks and semantic entailment remain **model assessed**. A
mechanically valid completeness receipt is not an independent operand-correctness
label or proof of scientific entailment. No 90% general accuracy claim is made.

## Offline ablations and readiness

229 tests pass; three existing pandas warnings originate in unchanged `Score.py`.
Tests cover real pinned helper execution, exact text/cell references, source
fabrication, missing operand roles, version/year mismatch, adjacent-unit borrowing,
ordered lists including zero, native pass-through recovery, diagnosed-page-only
table recovery/cache, and predicate serialization with preserved negation.

Frozen-response ablations (no paid inference, **not independent accuracy**):

| Exposed cohort | Saved production | Current serializer | Citation F1 before/after |
| --- | --- | --- | --- |
| First eight fresh cases, replayed | 5/8; official .693750 | 7/8; official .881250 | .875 / .875 |
| Second eight fresh cases, replayed | 5/8; official .668750 | 7/8; official .856250 | .750 / .750 |

Neither replay regresses correctness. The first replay repeats already verified
Boolean/acronym gains; **only the second replay demonstrates two new predicate
fixes**. Preserve `serialization_replay.json` as the intermediate failed
line-break-sensitive attempt; final evidence is `serialization_whitespace_replay.json`.

Actual native offline recovery and original packets are recorded in
`native_recovery_offline.json`; selection prompt after recovery is 392,908 bytes.
Authentication and two eligible current providers pass free GET checks. A fresh
public OpenAPI GET returns HTTP 403; the earlier authenticated official schema's
exact hash is verified and reused, explicitly disclosed in `provider_contract.json`.
Zero-request-fee opt-in remains enforced per request. No paid setup calls occur.

Before this continuation: canonical actual $0.488450090; known historical actual
$0.029929432; authenticated cumulative $0.518379522; uncertain historical excess
$0.162631 held; conservative liability $0.681010522; remaining operational
allowance $1.118989478. Hard authorization remains $2.00 **global**, reserve $0.20.

## Targeted multimodal decision

Existing Docling and MinerU snapshots are readable but have **no Git history**.
Their earlier manifest records commits `31d14a74b7bddc850541ab8363b8585085845313`
and `f0497e0c6e9575fa553ce57cc9aa867906a00572` respectively; these are recorded
provenance, not independently verified HEADs. Docling is MIT. Current MinerU
`LICENSE.md` specifies Apache 2.0 plus commercial thresholds and service
attribution; do not describe it as unqualified Apache-2.0.

Docling `docling/models/stages/table_structure/table_structure_model.py::TableStructureModel.predict_tables`
binds text/OCR cells and structure predictions, using
`docling-project/docling-models` revision `v2.3.0`, `model_artifacts/tableformer`.
`stages/code_formula/code_formula_model.py::CodeFormulaModel.__call__` enriches
element crops with formula/code output, using `docling-project/CodeFormulaV2` with
an **unpinned main** download. Source output/geometry must be preserved and model
transcriptions must not be described as original PDF character spans.

MinerU `mineru/backend/analysis/pdf/formulas.py::_build_formula_inputs` explicitly
keeps LaTeX blank when recognition has not run; `optimize_hybrid_formula_number_blocks`
merges equation numbers/bboxes. `model/mfr/pp_formulanet_plus_m_onnx.py::PPFormulaNetPlusMONNX`
needs an ONNX graph, YAML/token vocabulary and crop geometry; it is not plug-and-play
with our source-bound text-only proof. `backend/analysis/pdf/tables.py` uses
`docvortex.analyzers.pdf` recovery and layout contracts absent from WattBot.
Neither stack/checkpoint is installed/reparsed across the corpus. Narrow existing
PDF-cell recovery is the first measured experiment; blind tables already failed.

For a diagnosed numeric-chart-only failure, next candidate checkpoint is
`google/deplot@6e76d62430da16986be3426bae32301fb9115397` (Apache-2.0), actual public
metadata recorded in `deplot_checkpoint_metadata.json`; safetensors 1,129,177,976
bytes. Use Transformers Pix2Struct crop → table text in an isolated resource
probe, one authenticated page crop, CPU first; GPU use requires separate shared
allocation permission, FP16 (no BF16 on RTX 2080 Ti). Check model/code compatibility,
RAM/disk, axes/legend/scale transcription and uncertainty **before integration**.
This model is not downloaded, installed or claimed to solve our remaining chart
failures. Existing formula checkpoint pin/license/resource inspection is still
needed before formula recognition can be evaluated.

## Controlled paid results and production decision

The completed results below use the canonical global guard, per-question journals
and current source/provider/ownership authorization; no repeated baseline
inference or unknown-charge retry. Results and promotion decisions follow.

### Completed negative ablation: reject duplicate requirement schema

The eight-case frozen native-evidence changed-head ablation is complete:

| Candidate | Correct | Official | Citation F1 |
| --- | --- | --- | --- |
| Existing source-bound head + verified serializer replay | 7/8 | .856250 | .750 |
| New explicit requirement/inventory head | 3/8 | .406250 | .375 |

14 physical requests cost **$0.052491368**. Regressions: `q135`, `q213`, `q291`,
`q457`. New mandatory metadata caused ignored/missing requirement schemas and
incorrect quoted scope spans; Boolean quotes also extended beyond selected lines.
Native recovery executes, but `q243` remains without an identifiable exact scoped
operand. This experiment fails retention and **is not promoted**. Its complete
implementation/configuration remains an explicitly guarded experiment, not an
accuracy claim or a replacement of the working production head.

### Supported smaller mechanism: actual source-native span selection

[source_selection.py](../../../../wattbot/source_selection.py)::source_coordinates
uses the **original pinned TAGOP span-grouping implementation** on source-coordinate
tags of a unique exact whitespace-normalized quotation. It selects the actual
original character/line interval, preserving punctuation and stored quotes. It
never repairs paraphrases or ambiguously repeated text. This is source-native
helper reuse with explicitly adapted inputs, not a trained TAGOP integration.

`evaluate_source_bound` reuses the existing proof's operand/scope/unit/expression
contracts instead of duplicating mandatory FinQA/TAGOP model metadata. A Boolean
`quote_lines:true` contract copies an original assertion by lines; its semantic
verdict/rationale remains explicitly assessed by the head. `source_prompt` provides
question-only evidence requirements and **actual original FinQA row rendering**
only for structured table navigation, never as a citation quote. Production
`refine_native` wires this smaller mechanism to the same bounded native recovery.

On the frozen raw responses above, holding each attempt's original evidence IDs
and responses fixed:

| Parser (offline replay) | Correct | Official | Citation F1 |
| --- | --- | --- | --- |
| Existing plain scientific proof parser | 6/8 | .737500 | .625 |
| Native source-coordinate parser | 7/8 | .856250 | .750 |

The gain is `q457`, no regressions and **no new API calls**. Its exact source phrase
uniquely spans the next original line that the generated line pair omitted.
The duplicate requirement head is still rejected; removing redundant schema
barriers is not a new independent accuracy measurement. See
`span_replay_freeze.json` and `span_replay_evaluation.json`.

The subsequent fresh production experiment freezes eight disjoint permitted IDs
before reading question text, excludes all saved/journaled IDs, and uses the actual
production entry. It compares native versus current source-bound production;
the additional raw-response plain-contract comparator is a paired parser ablation,
not a newly generated original-head baseline. 233 offline tests pass before this
fresh run. Completed results follow.

### Completed fresh production measurement

Eight disjoint development questions are frozen and officially scored. No locked
or frozen-validation answers participate. **25 physical requests, $0.023805394**:

| Candidate | Correct | Official | Citation F1 |
| --- | --- | --- | --- |
| Original native output | 4/8 | .625000 | 1.000 |
| Source-bound production | 7/8 | .906250 | 1.000 |
| Same raw responses through plain parser | 7/8 | .906250 | 1.000 |

No correctness regressions. The three official gains (`q163`, `q360`, `q368`) are
**Boolean serialization**, not newly solved scientific judgments: native already
said False/True/True. This fresh measurement does not isolate a new semantic QA
gain from the span adapter. The remaining error is `q133`: citation/document
correct, selected A100 in a **0–1 req/s** scenario, while the question asks **1–2**.
The native dense recovery alone also misses the exact supporting paragraph.

`q552` remains a native fallback: native answer 1 is officially correct, but an
invalid cell reference followed by merged detector rows prevents an independently
verified numeric proof. Preserve this source-fidelity gap rather than fabricate
table operands. `q422` has the right number, but its compound unit previously
introduced a spurious tail `2.1000000000000000000000000002592`; 60-digit intermediate
Decimal unit/base arithmetic fixes this to `2.1` without changing scientific value.

### Completed evidence-complete rate/hierarchy mechanism

The generic `rate_requirements` / `require_rate_evidence` functions bind an explicit
question request-rate interval to original selected assertion/operand evidence.
They do not treat another low-rate scenario as interchangeable. Missing rate
evidence triggers two **question-only** targeted native queries. If these still
miss the passage, `recover_source_hierarchy` traverses **native StoredNode.child_ids**
via `KVaultNodeStore.get_node`, inside at most two already retrieved/proof-bound
documents, up to 2,048 nodes/document and four matching paragraphs. It applies
original `get_context(parent_depth=1, child_depth=0)` expansion. This is bounded
source-scoped paragraph selection, not generic flat neighbor retrieval, RRF,
gold-document hints, a new index or fabricated learned scores.

For `q133`, native dense recovery is inadequate. The native hierarchy visits 55
nodes from already cited `griggs2024`, locating **`griggs2024:sec10:p23`, page 10**:
“1-2 req/s, H100 is significantly underutilized and incurs exorbitant costs.”
This is original textual evidence, not inferred chart pixels. The old A100
paragraph on page 7 described another rate. Source packets/hierarchy trace are
saved in `native_scope_q133_hierarchy.json`.

Hold the original first proof fixed; do **not regenerate it**. A single genuinely
new recovery proof costs **$0.003212800**. It selects the correct H100 assertion,
but emits the entire rate/claim as its categorical answer. A general lossless
entity contract now selects the sole exact source identifier for a requested
accelerator/GPU/device/model, preserving the full scope assertion/citations in
facts. It rejects ambiguous multi-identifier or unsupported phrases. This is not
an ID-specific H100 substitution and requires no additional API request.

| Controlled exposed comparison | Correct | Official | Citation F1 |
| --- | --- | --- | --- |
| Original fresh production checkpoint | 7/8 | .906250 | 1.000 |
| New scope recovery, raw full-clause answer | 7/8 | .906250 | 1.000 |
| New scope recovery + lossless identifier | 8/8 | 1.000000 | 1.000 |

No regressions. `scope_ablation` preserves original first responses and seven
other raw predictions; `scope_serialization_replay` adds only final serialization.
**8/8 is exposed mechanism/replay evidence, NOT independent 100% accuracy or a
general 90% claim.** The last independent frozen cohort remains 7/8 = 87.5%.
The native primary generation path remains unchanged; the supported smaller
span/scope/hierarchy/serialization mechanisms are retained, duplicate schema off.

See [per-question outcomes](./per_question_results.csv), source-bound
[current policy](./production_selection.json), `final_validation.json` and
`accounting.json` for exact provenance, hashes, latency, cost and preservation.

### Final accounting and remaining gaps

New work here: **40 physical inference requests, $0.079509562 total**. Canonical
authenticated actual $0.567959652 + verified historical actual $0.029929432 =
**$0.597889084 cumulative actual**. Historical uncertain excess **$0.162631**
remains held. Conservative global liability **$0.760520084**, operational allowance
**$1.039479916**, safety reserve **$0.20** intact. Metadata, tests, source inspection
and native offline recovery spend zero inference dollars. No paid calls occur
outside the canonical guard and no uncertain historical charge is cleared.

Remaining: independent confirmation of the final scope/identifier configuration;
exact benchmark/model operands for `q243`; merged-cell scoped proof for `q552`;
Gemma-family/version ambiguity for `q222`; broader scenario/year/entity completeness
still partly model-assessed; unsupported precise chart/formula evidence; and the
small-sample uncertainty of the backbone decision. No Top-1 or general 90%+ result
is claimed. The full 18-case comparison was already complete and was not rerun:
PaperQA2 and Kohaku tie at 10/18; Kohaku stays provisional on runtime/cost evidence.

Reproduce frozen official scoring with `python -m wattbot production-evaluate
--output outputs/research/linux_migration_20261115/source_native_integration/fresh_production`.
Use the current policy for new question-only frozen `production-run` protocols
with freshly bound source/provider/ownership receipts. Do not rewrite old run
authorization or mix old and current source configurations. Source snapshots,
raw requests/responses, original predictions and indexes remain preserved.

Final readiness: **237 tests passed**, three existing scorer/pandas warnings;
editor diagnostics report no errors in the changed proof/span/recovery/serializer
files. `final_validation.json` verifies the exact original scorer, native index,
protected question bank/split/lock and historical policy hashes are unchanged.
The current production policy passes `selected_head` with
`source_bound_scientific`, duplicate evidence-schema head off, source span/rate/
native hierarchy recovery on. Fresh cohort median latency is approximately
**9.69 s/question** (first-process model load included in its 71.95-s first case);
exact per-question and provider records are in `latency.json`. No GPU allocation,
full research dependency installation, model download or index rebuild occurs.
