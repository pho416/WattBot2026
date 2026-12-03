# Source-backed comparison, not benchmark-ranking selection

Revisions/licenses and exact file SHA256 receipts are in
[LOCAL_SOURCE_REVIEW_MANIFEST.json](./LOCAL_SOURCE_REVIEW_MANIFEST.json) and
[PUBLIC_SOURCE_REVIEW_MANIFEST.json](./PUBLIC_SOURCE_REVIEW_MANIFEST.json).
Local reviewed tracked files have no changes relative to their pinned HEADs.
OpenScholar is a source snapshot **without a Git HEAD**; its file hashes are the
reproducible identity, not an invented commit. No new repository cloned, dependency
installed, weights downloaded, or downloaded Python imported/executed.

## IRCoT — useful control-flow pattern, not a replacement backend

Official [repository](https://github.com/StonyBrookNLP/ircot), Apache-2.0,
commit `3c1820f698eea5eeddb4fba3c56b64c961e063e4`.
Reviewed pinned [ircot.py](./public_source_review/ircot/commaqa/inference/ircot.py):

- `RetrieveAndResetParagraphsParticipant.query`: query source can be original
  question, last answer, or question/last generated non-reasoning sentence;
  BM25 retrieval through Elasticsearch; optionally cumulative title/paragraph
  state and a global paragraph bound.
- `StepByStepCOTGenParticipant.query`: generates one sentence from evidence and
  accumulated generation; recognizes an answer termination pattern.
- `StepByStepExitControllerParticipant.query`: stops by answer condition, sentence
  ceiling or paragraph ceiling.
- `safe_post_request`: up to10 retries with20-second sleeps but no explicit
  request timeout. **Do not copy this transport into WattBot.** Preserve the
  canonical guarded transport/timeouts/retries.

WattBot already has a bounded proof→retrieval→second-proof loop. It lacks a robust
question-directed fallback when the proof returns no useful retrieval query.
The tested Google/Gemma2 entity query is supported by source identity, not a
generated assertion or gold source title. Adapt the **state→focused query→retrieve→
stop** pattern, not unrestricted chain-of-thought generation, old Codex clients,
Elasticsearch corpus rebuilds,600-word paragraph dropping, or external dataset
prompts. This minimal adaptation is IRCoT-inspired, **not full IRCoT integration**.

Full IRCoT dependencies include spaCy3.4.1, Elasticsearch7.9.1, model-serving tools
and a pinned Transformers Git revision; dependency conflict risk is unnecessary
for the small existing-Kohaku fallback. No new weights/GPU required for a pure
question-only query decomposition; reuse the existing native embedder/store.

## FinQA / TAGOP — structured binding and execution are largely present

FinQA official [repository](https://github.com/czyssrs/FinQA), MIT,
commit `0f16e2867befa6840783e58be38c9efb9229d742`.

- [convert_test](../../../../research_upstream/FinQA/code/generator/Convert.py#L18):
  sort retrieved table/text items by score, enforce count/length bounds, then
  restore original pre-text/table/post-text order. This is **not operand-completeness
  verification**. Do not copy training conversion that uses gold evidence.
- [table_row_to_text](../../../../research_upstream/FinQA/code/utils/general_utils.py#L21):
  attaches headers to row descriptions. WattBot already adapts this as
  navigation-only text; original cells/headers remain the scientific evidence.
- [eval_program](../../../../research_upstream/FinQA/code/evaluate/evaluate.py#L72):
  explicit operators and references to previous step results; table aggregates
  resolve row names. Upstream uses floats; replacing WattBot's bounded Decimal
  evaluator is **not** a precision improvement.

TAGOP official [repository](https://github.com/NExTplusplus/TAT-QA), MIT,
commit `870accc41953dcde885aabeb963d94aabdc0fbc3`.
[modeling_tagop.py](../../../../research_upstream/TAT-QA/tag_op/tagop/modeling_tagop.py):
`get_continuous_tag_slots`, `get_span_tokens_from_table`, and
`TagopModel.predict` group tagged source tokens/cells and predict operation/scale
and noncommutative operand order. WattBot already adapts the dependency-free span
grouping and source row navigation. **No upstream trained TAGOP/FinQA generator
or retriever is integrated.** Their learned systems need encoder weights and
task-specific training/data contracts; not downloaded or installed here.

Missing small mechanism B: persist explicit semantic roles for each operand
(entity/version, measured period, scenario/boundary, metric/unit, row/header/
footnote and fact/source chain), then compare required roles against bound facts
before accepting the existing expression. Model-assessed free prose currently
permits Gemma2→Gemma2B+9B substitution. This ledger would expose/reject missing or
incompatible roles, but cannot discover Gao by itself; simple lexical fields do
not prove semantic entailment. Treat uncertain equivalence as unresolved rather
than inventing a universal alias map.

## HippoRAG — materially different, but unsupported cost/architecture here

Official [repository](https://github.com/OSU-NLP-Group/HippoRAG), MIT,
commit `d5c8329422e0a0b834a15874545cb6a74b4f9b26`.
Reviewed [HippoRAG.py](./public_source_review/HippoRAG/src/hipporag/HippoRAG.py):

- `index`: chunk preprocessing, OpenIE, chunk/entity/fact embeddings and graph state.
- `OpenIE.ner/triple_extraction/batch_openie` in
  [openie_openai.py](./public_source_review/HippoRAG/src/hipporag/information_extraction/openie_openai.py):
  entity/triple extraction from chunks, not exact PDF/table operand validation.
- `retrieve/get_fact_scores/rerank_facts`: query-fact relevance and LLM recognition
  filtering, dense fallback when no facts survive.
- `graph_search_with_fact_entities`: entity seeds weighted by associated passages,
  combined with dense passage seeds; `run_ppr` uses undirected personalized
  PageRank through the provenance graph and ranks passage nodes.
- `retrieve_ircot`: retrieve, reason one step, retrieve from the thought, merge
  documents by maximum score, preserve metadata, terminate by answer/step bound.

The metadata/graph-seed receipts are interesting for genuine multi-hop missing
bridge cases. WattBot does **not** implement this graph/OpenIE/PPR index. However,
q222 needs one existing table; the replay already finds it without a graph. A
HippoRAG replacement requires new entity/fact/graph stores and extraction;
not plug-compatible with the existing native node embeddings/ID contract. Even
as a sidecar, extra indexing/extraction costs and PDF/table provenance mapping
must be justified separately. Current requirements pin Torch2.5.1, Transformers
4.45.2, igraph/networkx and LLM clients; cannot assert11GB-GPU fit without testing
the chosen embedder/extractor. API-based models reduce local GPU demands but add
unapproved extraction/reranking calls. No numerical cost or expected gain invented.

Reuse its bounded iteration/metadata pattern if helpful; **do not deploy its graph
or retrieve_ircot LLM loop in the first experiment**.

## Existing Kohaku / PaperQA / OpenScholar

- Kohaku official [repository](https://github.com/Kohaku-Lab/KohakuRAG),
  `f3d27c8d24616b75508795766355632640979e5b`; Apache-2.0 declared in pyproject,
  root LICENSE absent in this reviewed checkout. Existing integration is native
  retrieval/parents, not only a paper-inspired adaptation. Its `retrieve` plus
  `KVaultNodeStore.get_context` are sufficient for the observed footnote→table
  recovery. No additional source clone or index rebuild needed.
- PaperQA official [repository](https://github.com/Future-House/paper-qa),
  `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`, Apache-2.0.
  `Docs.retrieve_texts`→`VectorStore.max_marginal_relevance_search` trades query
  relevance against redundancy (fetch_k=2k, cosine matrix, partitioning option).
  `Docs.aget_evidence` optionally summarizes/scores selected passages using LLMs.
  This exists in the separate WattBot PaperQA research path, **not** active Kohaku
  production. MMR helps diversity but cannot certify Gemma generation/operand
  completeness; summarization can lose source-critical headers/footnotes and
  costs additional calls. Original source spans must remain separate.
- OpenScholar official attributed [repository](https://github.com/allenai/OpenScholar),
  local Apache-2.0 snapshot, commit UNKNOWN. `rerank_paragraphs_bge` /
  `OpenScholar.reranking_passages_cross_encoder` rank available passages;
  `process_feedback`, `get_feedback`, `edit_with_feedback_retrieval`, `run`
  implement critique/question/extra-evidence/answer-edit control flow.
  WattBot does not run these rankers or feedback loops in production. A critic
  cannot recover a never-retrieved document through reranking alone. Learned
  BGE reranker requires separately checked weights/GPU; feedback adds calls and
  uncontrolled decoding variability if copied wholesale.

## IndexRAG decision

User-supplied [IndexRAG candidate](https://github.com/Continuum-AI-Corp/IndexRAG)
was **not fetched or cloned**: no verified bridge-fact/indexing need emerged.
Its source revision/license are NOT verified in this task and no algorithm claim
is made. Conditional review becomes justified only after several permitted cases
show required sources accessible individually but unreachable without cross-document
bridge indexing. q222 and a small single-table replay do not establish that.
