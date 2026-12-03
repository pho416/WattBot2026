# Focused local coverage check

**EXISTING REPOS SUFFICIENT** for the first controlled intervention. This is not
evidence that all answer failures are solved. No new clone, weight, dependency,
index or paid inference is needed for this experiment.

Reviewed the existing audit README, inventory, solution matrix, technical design
and ROUND 2 plan rather than repeating the full audit. The source mapping records
concrete implementation contracts. q243/q222/q133 are exposed development
diagnostics, not independent validation and not hidden-test labels.

## 1. Relevant passage absent from final context — A

- Current: `KohakuWattBot.refine_native` → `recover_incomplete` → `recover_native`.
  The proof supplies at most two recovery queries to the same native pipeline.
  Native `RAGPipeline.retrieve` uses three planner queries, top_k=16, frequency
  aggregation, parent_depth=1, child_depth=0, bm25_top_k=0.
- Local implementation: `recover_source_hierarchy` already traverses native
  `StoredNode.child_ids` and calls `KVaultNodeStore.get_node/get_context`, but
  its paragraph predicate is limited to exact request-rate ranges and at most
  two failed-proof documents.
- Missing: a bounded question-directed complement for non-rate incomplete
  evidence. q243's selected Dodge contexts omit the indexed 6.1-billion passage.
  q222 is different: Gao is absent from selected native documents; within-document
  recovery cannot guarantee finding it.
- Implemented first experiment: `recover_question_pages`; original native text,
  document/page/PDF identity (native sections inherit a verified root hash), stable lexical candidate ordering, deduplication,
  explicit trace and request-size gates. No extra learned ranker or LLM planner.
- Deployment: same native index and installed store; CPU reads only. At most
  8 eligible documents, 2048 hierarchy visits total, 6 new packets, 32768 added
  **rendered prompt** UTF-8 bytes. Context expansion uses the original depth-one
  API and may make additional bounded ancestor reads. Existing proof-call maximum
  remains two; input-token cost may increase. Actual accuracy benefit is unmeasured.

## 2. Wrong entity/scenario/header/operand — A/B

- Existing: `source_coordinates`, `evaluate_source_bound`, `require_rate_evidence`
  → unchanged `evaluate_proof` → Decimal/unit checking; `recover_tables` adds
  original diagnosed PDF-page tables. q133 already has a specific rate-range
  guard and native hierarchy recovery. Do not duplicate that fix.
- Local helpers actually executed: TAT-QA `get_continuous_tag_slots` groups the
  character mask of an already located unique quote; FinQA `table_row_to_text`
  renders header/row navigation, explicitly not original evidence.
- Missing: guaranteed entity/year/scenario-to-operand entailment and faithful
  merged-cell/footnote geometry. The trained TAGOP token tags, operator/scale heads
  and FinQA retriever/program generator are **not integrated**. Copying their
  helpers does not import their trained evidence selection.
- Local FinQA `Convert.convert_test` gives an actual score/budget/source-order
  selection pattern without training-gold insertion. It cannot restore unseen
  source documents or infer missing geometry. Local Docling `predict_tables`
  is a structural alternative if original-page geometry is proven missing;
  its model assets and isolated runtime are not currently validated.
- Decision: use existing components first; do not bundle scope/schema/parser
  changes into passage recovery. Stronger learned scope selection remains a
  later controlled hypothesis, not a reason to clone now.

## 3. Incomplete citation/source evidence chain — A/B

- Existing: `evaluate_proof` binds used facts/support facts to source spans;
  `submission_csv.material_sources/prediction_row/validate_rows` preserve pinned
  source IDs/URLs. Do not replace this with generated summaries as citations.
- Local PaperQA `Docs.aget_evidence` and
  `VectorStore.max_marginal_relevance_search` offer source-preserving candidate
  diversity/selection patterns. MMR is relevance minus redundancy, not complete
  scientific entailment. Generated `Context` must stay distinct from original `Text`.
- Missing: reliable selection of every necessary cross-paper assertion, without
  adding irrelevant citations. A mismatch with development gold references is
  not automatically an invalid scientific citation; precision and recall differ.
- Decision: preserve current used-source contract; recover missing authentic
  passages first. A later MMR/chain ablation can reuse local PaperQA patterns
  without replacing Kohaku or duplicating ingestion. No external code is essential.

## Limits

`PassageReranker` currently has initialization/window construction but no rerank
method; it must not be reported as an active learned passage selector. OpenScholar
does contain an executable cross-encoder ranking/mapping pattern, but weights,
dependencies and runtime would be a distinct experiment. The current experimental
lexical ordering is only candidate navigation, not a verified entity or unit filter.
No new correctness score or >=0.960 claim follows from source coverage or tests.
