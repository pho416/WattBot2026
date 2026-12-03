# Concrete A/B/C alternatives

**Existing repositories suffice for the first controlled experiment.** No clone,
install or weight download. Source review is not integration of a trained model.
The full pinned source mapping remains in
[SOURCE_FUNCTION_MAPPING.csv](../round2_repository_gap_check/SOURCE_FUNCTION_MAPPING.csv).

| Criterion | A — native page complement (selected experiment) | B — local source-backed selection alternatives | C — external late interaction / visual RAG |
|---|---|---|---|
| Verified failure addressed | q243 missing indexed paragraph in an eligible document; complements missing operands before second proof | OpenScholar can improve ordering of **available** candidates; PaperQA MMR can diversify available passages; FinQA can pack table/text candidates | ColBERT token-level relevance could retain rare entity/metric matches; visual methods could recover genuinely missing pixels, not diagnosed in q243 |
| Exact algorithms | WattBot `recover_question_pages` reuses `recover_source_hierarchy` traversal and native `get_node/get_context` | OpenScholar `rerank_paragraphs_bge` + `reranking_passages_cross_encoder`: title/body cross-encoder scores and index mapping. PaperQA `VectorStore.max_marginal_relevance_search`: relevance minus maximum selected similarity. FinQA `Convert.convert_test`: score-order selection under top-n/length bounds, restore document order | Official ColBERT family MaxSim token interaction is a materially different candidate; exact scorer source/asset review remains incomplete in this task. No invented source function or repository identity claimed |
| Completeness | Can add original unseen pages within eight eligible docs; cannot assure missing-document recall or all operands | Reranking cannot invent absent candidates; MMR diversity is not completeness; FinQA needs upstream retrieved indices/scores | Same candidate limitation if shortlist only; full multi-vector retrieval requires a separate index |
| Entity/scenario/header | Only lexical navigation plus unchanged proof checks; new scope-saturation counterexample exists | Learned relevance may help but is not entailment. TAGOP trained tags/operator/scale outputs are not present merely because helper grouping is reused | Token relevance and visual transcription likewise do not certify measurement scope |
| Citations | Original node/page/PDF retained; only used facts become refs | Preserve original index mapping/Text; generated PaperQA Context must not become quotation; reject OpenScholar popularity bias/logging | Requires explicit mapping back to frozen native pages/PDFs; no current verified deployment |
| Context | At most six additions/32768 rendered bytes plus full request gate; existing base context retained | Can hold final context fixed when reranking; summary variants add another generative variable | Shortlist rerank could keep context fixed; visual prompts introduce media billing/context contracts |
| Frozen index | Directly compatible, no reindex | Local scorer on original packets possible; do not adopt PaperQA ingestion/index as new backbone | Shortlist only can preserve native index; full ColBERT/ColPali retrieval cannot be a drop-in replacement |
| Complexity/dependencies | Existing CPU/native APIs, no new models or libraries | OpenScholar needs verified FlagEmbedding/Torch model assets; MMR needs comparable embeddings/similarity; trained FinQA/TAGOP need incompatible training contracts/weights | New checkpoint, licensing, dependency and reproducibility checks; GPU feasibility unmeasured |
| Inference cost | Zero extra LLM calls, potentially more input tokens; two proof calls unchanged | Cross-encoder adds compute; MMR CPU matrix; PaperQA summarization adds paid subcalls if adopted (not selected) | More model compute/storage; visual remote calls may add billing; no price/accuracy gain invented |
| Regression risk | Distractor saturation, duplicated parent text, source-doc cap, larger prompt and fallback behavior | Relevance can suppress cross-paper operands; diversity can admit irrelevant papers; truncation/tokenizer changes | Greater stack/asset maintenance; modality errors, provenance drift and memory pressure |
| Measurable benefit hypothesis | Restore answer-bearing passage/required operands without changing backbone; q243 coverage supports mechanism only | Better selected recall at fixed candidate pool/token budget, then genuine paired correctness/F1 | Must first show local alternatives cannot address a measured failure; no such prerequisite established here |

## Verified local source identity and reuse limits

- Active Kohaku HEAD `f3d27c8d24616b75508795766355632640979e5b`.
  `src/kohakurag/pipeline.py::{retrieve,_deduplicate_matches,_rerank_matches}` and
  `datastore.py::KVaultNodeStore.get_context` inspected. Apache-2.0 declared in
  pyproject; root license absent in the local checkout. Existing API calls reused,
  no new copied source body or claim of unconditional license clearance.
- Active PaperQA HEAD `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`, Apache-2.0
  root license. `src/paperqa/llms.py::VectorStore.max_marginal_relevance_search`;
  `src/paperqa/docs.py::Docs.aget_evidence`. Not added to Kohaku production.
- TAT-QA `870accc41953dcde885aabeb963d94aabdc0fbc3`, MIT;
  `tag_op/tagop/modeling_tagop.py::get_continuous_tag_slots` already executed
  through the hash-pinned pure-helper loader. It groups a prelocated source quote
  mask, **not learned semantic evidence tags**.
- FinQA `0f16e2867befa6840783e58be38c9efb9229d742`, MIT;
  `code/utils/general_utils.py::{remove_space,table_row_to_text}` already used as
  navigation-only row/header rendering. `code/generator/Convert.py::convert_test`
  reviewed as selection comparator, not copied/imported; no training-gold insertion.
- OpenScholar `../ref_repos/OpenScholar/src/open_scholar.py` is a local Apache-2.0
  snapshot without Git history; its attributed revision is not a verified HEAD.
  Actual pair scorer reviewed; neither trained scorer weights nor citation-count
  normalization is integrated.

Docling `TableStructureModel.predict_tables`, MinerU, DePlot/UniMERNet and ColPali
remain later modality-specific candidates from ROUND 1.5. Existing PDF table
recovery must first be shown to miss necessary geometry. Program-of-Thoughts'
unrestricted executor is not a safe replacement for the existing Decimal engine.

## Selection after new offline evidence

A is still the smallest direct experiment on missing passages; B/C would confound
that test. However, **A is not accepted for production**: source-only recovery of
q243 plus passing integrity tests does not establish an answer gain, and the new
wrong-entity saturation fixture demonstrates a concrete residual packing failure.
Do not silently expand this task into a second scope-aware reranker. The next
isolated experiment, if approved, should compare that selection boundary using
local source before considering any external framework.
