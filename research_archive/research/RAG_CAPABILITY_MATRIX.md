# Source-level capability matrix

Read together with UPSTREAM_CODE_AUDIT.md. V = VERIFIED_IN_CODE, D =
DOCUMENTED_ONLY, E = REPORTED_EXPERIMENTALLY, U = UNVERIFIED, N =
NOT_IMPLEMENTED in the inspected execution path. V does not mean run locally;
E does not establish that the pinned code reproduces the paper. A slash indicates
separate aspects, not interchangeable confidence levels.

## Pinned sources

| Key | Repository | Inspected commit |
|---|---|---|
| K | Kohaku-Lab/KohakuRAG | `f3d27c8d24616b75508795766355632640979e5b` |
| ESheep | shizueyy/crag-new, GitLab AIcrowd | **U: no accessible SHA** |
| A | USTCAGI/CRAG-in-KDD-Cup2024 | `df3fea49e365520124453de85b70063a634c4b4d` |
| B | BensonAnalyst/wattbot-2026 | `78d552437c33b8ee351b2e1e5cc06a67e02849d4` |
| P | Future-House/paper-qa | `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` |
| O | AkariAsai/OpenScholar | `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1` |

Paths below are relative to the corresponding pinned repository. Licenses are
audited separately: B MIT, P root Apache with AGPL PyMuPDF plugin, O root Apache,
K declared Apache with missing root notice, A/ESheep reuse permission unverified.

## Side-by-side executable capabilities

| Mechanism | K | ESheep | A | B | P | O |
|---|---|---|---|---|---|---|
| PDF layout/table-cell preservation | V page/text/images; N cell schema | U code; D HTML table extraction | N PDF path; V flattened HTML | V page text; N cell schema | V configurable media/table/formula readers | N PDF layout path in generation |
| Parent/child semantic hierarchy | V four-level tree | U | N in returned evidence | N page windows only | V Doc/Text/Context links; N semantic section tree | N in ctx contract |
| Native image evidence to model | V optional image-index branch | U | N | N | V evidence summarization; N dense image embeddings | N in inspected path |
| Sparse/dense retrieval | V dense plus optional sparse append | U; D hybrid sources | V sparse→dense cascade | V optional weighted RRF | V Tantivy discovery plus dense MMR | V separate dense subsystem; external keyword APIs |
| Learned passage reranking | N; score/frequency aggregation instead | U | V BGE cross-encoder | N | V LLM relevance scoring, not the same as BGE | V FlagReranker |
| Query planning/decomposition | V application LLM planner; core default pass-through | U; D attribute/reasoning stages | V domain/temporal routing; N generic multi-hop planner | V refusal-driven rewrite | V tool agent + subquestion gather | V feedback/keyword branch; incomplete local follow-up |
| Table/operand recovery | V hierarchy/images; N operand coverage invariant | U; D table+calculator | N scientific operand contract | N explicit operand coverage | V model extraction; N exact operand proof | V feedback requests; N exact operand proof |
| Scope checking | D prompt; V some type normalization | U; D predictors | V trained domain/dynamism routing, not scientific scope proof | D prompt | V year search parameters; D semantic scope | D model feedback; V optional metadata filters |
| Decimal/unit-safe arithmetic | N | U; D Python calculator | N in traced generator | N; V float/string formatting | N in answer path | N in answer path |
| Citation ID integrity | V formatting; no source-entailment guard | U | N WattBot IDs in returned strings | V known-ID filter, unsafe fallback | V grounded context-key formatting | V positional numbering; model post-hoc attribution |
| Claim entailment verifier | N deterministic; prompt only | U; D reasoning | N | N; prompt only | V model relevance; N deterministic scientific verifier | V model feedback/attribution; N deterministic verifier |
| Abstention/retry | V blank→larger context | U; D attribute guards | V hardcoded refusal policies | V refusal retry and requery | V tool retry/insufficient-context handling | V model-driven feedback, not calibrated WattBot NA |
| Voting/ensemble | V aggregator | U | N in traced path | V optional same-model votes | N in inspected basic answer flow | N in inspected inference flow |
| Mechanism-level experimental support | U measured ablations here | E sequential additions; code U | E retriever ablations, different metric | U measured gains; V fake tests | E agent/RCS studies; current-version mismatch | E reranker/retrieval/feedback studies; source mismatch |

## Mechanism records: contracts, dependencies, tests, transfer risks

Each record explicitly identifies where a mechanism participates. “Reuse” is a
proposed engineering choice, not an action taken during this audit.

### K1 — Hierarchical indexing and expansion — VERIFIED_IN_CODE

- **Source/function:** `src/kohakurag/indexer.py:76–261`,
  `DocumentIndexer._build_tree/_embed_tree/_propagate_embeddings`;
  `datastore.py:702–755`, `KVaultNodeStore.get_context`.
- **I/O/role:** DocumentPayload → embedded StoredNodes; matched node plus parent/
  child depth → expanded nodes before prompt construction.
- **Artifacts/dependencies:** node graph, embedding model, VectorKVault/node store;
  paragraph averaged/full/both mode must match search plan.
- **Tests/evidence:** integration scripts exist; static call path confirmed. No
  held-out benefit demonstrated by this audit.
- **WattBot/reuse/risk:** adapter or independently rebuild graph/expansion for
  omitted neighboring evidence. Preserve our content hashes/page boxes. Ordinal
  IDs drift; parent expansion can swamp context. Code copying license-gated.

### K2 — Dense plus BM25 context assembly — VERIFIED_IN_CODE

- **Source/function:** `pipeline.py:414–627`, `_rerank_matches/retrieve`;
  `datastore.py:632–700`, `search_bm25`.
- **I/O/role:** planner queries → vectors/sparse queries → nodes → expanded snippets.
  Sparse hits are appended after dense truncation. Ranking is score/frequency
  aggregation, not RRF or a trained relevance network.
- **Artifacts/tests:** Jina/store/BM25 table; advertised integration scripts, no
  local execution or numeric ablation verified.
- **Transfer/reuse:** reproduce parent-context idea; replace rank aggregation with
  a measured fusion/reranker candidate. Risks: incomparable score scales, lost
  frequency after early dedup, query-order sparse selection.

### K3 — Visual evidence indexing/inference — VERIFIED_IN_CODE

- **Source/function:** `pdf_utils.py:83–163`; application
  `scripts/wattbot_add_image_captions.py:76–155,329–442`;
  `scripts/wattbot_build_image_index.py:114–206`;
  `pipeline.py:675–870`, `retrieve_with_images/structured_answer`.
- **I/O:** embedded images → caption/storage-key paragraphs + image bytes →
  optional image vectors → captions or multimodal chat content.
- **Dependencies/tests:** image store, caption/VLM access, optional Jina-v4;
  `tests/test_jinav4.py`, `test_integration.py` require models/API, not run.
- **Transfer/reuse:** figure/equation hypothesis; adapter after permissions, or
  independent page-render/crop implementation. Raster extraction can miss vector
  figures; generated captions are derived evidence, never an unquestioned source.

### K4 — Planning, retry and ensemble — VERIFIED_IN_CODE

- **Source/function:** `scripts/wattbot_answer.py:410–468,580–751`,
  `LLMQueryPlanner.plan/_answer_single_row`; `wattbot_aggregate.py:110–228`.
- **I/O:** question → original+LLM queries; blank → increasing top-k attempts;
  candidate rows → voted answers/refs.
- **Dependencies/tests:** chat access, matching run CSVs and source metadata;
  workflow scripts exist, no isolated benefit verified.
- **Transfer/reuse:** reproduce bounded missing-slot recovery, not blind retries
  or citation union. Agreement is correlated, blank suppression can harm NA.

### A1 — Sparse/dense cascade and neural rerank — VERIFIED_IN_CODE + reported evaluation

- **Source/function:** `models/retrieve/retriever.py:16–149`,
  `html2txt/_extract_html/Retriever.retrieve`.
- **I/O:** cached web pages → flattened text/snippets → coarse BM25 → fine dense
  candidates → cross-encoder-ranked text strings.
- **Dependencies/artifacts:** newspaper3k/bs4, Ray, LlamaIndex, BGE-M3 and reranker
  weights; GPU default. No test suite in tree. Paper ablations are recorded in
  UPSTREAM_CODE_AUDIT.md, not reproduced at this SHA.
- **WattBot/reuse/risk:** independently reproduce candidate cascades/reranking;
  direct copy not recommended without permission. Coarse cutoff can lose rare
  operand documents; output strings discard provenance.

### A2 — Domain/time routing and refusal policy — VERIFIED_IN_CODE

- **Source/function:** `models/router/router.py:9–49`,
  `SequenceClassificationRouter`; `models/model.py:102–169`,
  `batch_generate_answer/format_messages_with_kg`.
- **I/O/role:** query → five-domain/four-dynamism class → source/prompt selection
  and post-generation refusal overrides.
- **Dependencies/tests:** trained classifier weights referenced in `main.py`,
  not present in source; no focused tests found.
- **WattBot/reuse:** not recommended as-is. Static scientific population/year/
  geography reasoning differs from real-time sports/finance routing. “average”
  blacklist would deliberately sacrifice answerable high-weight numeric cases.

### A3 — Structured knowledge extraction — VERIFIED_IN_CODE, transfer unverified

- **Source/function:** `models/mock_api/api.py`, `MockAPI/get_kg_info` and domain
  extraction; `model.py:108–169` consumes results. The entry is traced; the full
  domain-specific tool family was not exhaustively verified.
- **I/O:** query/time/domain → extracted entities → mock API data → references.
- **Dependencies/tests:** CRAG mock KG/server/tool assets and chat; no unit suite.
- **Reuse/risk:** use as an interface hypothesis for querying verified local table
  records, not the mock sports/finance APIs or parametric facts. License gated.

### B1 — BM25+dense fusion and source caps — VERIFIED_IN_CODE

- **Source/function:** `src/wattbot/retrieve.py:46–109`,
  `author_hints/rrf/Retriever.search`.
- **I/O:** page chunks/authors/optional embedding callable → ranked excerpts.
- **Dependencies/tests:** NumPy and optional SentenceTransformer weights;
  tests `test_bm25_finds_the_right_document`,
  `test_author_named_in_question_restricts_search`,
  `test_dense_fusion_runs_with_fake_embeddings`.
- **Evidence/reuse:** tests establish synthetic behavior, no measured competition
  delta. MIT import/port possible in a non-colliding namespace. Convert hard
  author restriction into a tested soft prior for multi-source questions.

### B2 — Question typing, units and citations — VERIFIED_IN_CODE; semantic scope DOCUMENTED_ONLY

- **Source/function:** `answer.py:72–86,113–206`,
  `question_type/normalise_value/typed_value/clean_refs/to_row`.
- **I/O:** reply/question/expected unit/valid IDs → submission row. Prompt Rules
  3–6 carry scope and arithmetic instructions; there is no proof object for them.
- **Tests:** `test_question_type_guards_the_value`,
  `test_citation_cleanup_and_fallback`, normalization tests.
- **Reuse:** selected MIT type/format utilities; replace float conversion and
  fallback refs. Correct ID syntax is not evidence selection or entailment.

### B3 — Recovery, cache and votes — VERIFIED_IN_CODE

- **Source/function:** `answer.py:209–305`, `ask/vote_rows/search_queries/answer_question`;
  `run.py:44–86`, `answer_all/requery_fn`.
- **I/O:** initial/wide excerpts + chat → possible query rewrite/retry/votes → row.
- **Dependencies/tests:** cache JSON, chat callback; fake-LLM retry/cache and
  `test_majority_vote` tests. Published measured gain unverified.
- **Reuse/risk:** adapter for scoped recovery; reject exception→blank rows,
  reference fallback and three-significant-figure vote grouping. Cache key omits
  provider/generation settings outside messages/model/vote.

### P1 — Local discovery and tool-agent loop — VERIFIED_IN_CODE

- **Source/function:** `src/paperqa/agents/main.py:54–183,263–327`;
  `agents/search.py:113–434`, `SearchIndex`; `agents/tools.py:109–210`, PaperSearch.
- **I/O:** query/settings/local directory → tool actions → discovered Docs/session.
- **Dependencies/artifacts:** Tantivy index, local serialized Docs, aviary, lmi/
  LiteLLM, selected models. `tests/test_agents.py` covers index crash recovery,
  agent types, timeouts and search pagination. Tests not executed here.
- **Reuse/risk:** adapter to the closed corpus; useful adaptive search, but tool
  history is not an operand-coverage invariant; global deadline needs a hard cap.

### P2 — Evidence MMR, extraction and relevance — VERIFIED_IN_CODE + reported evaluation

- **Source/function:** `docs.py:456–586`, `retrieve_texts/aget_evidence`;
  `core.py:178–380`, `_map_fxn_summary`; `agents/tools.py:225–311`, GatherEvidence.
- **I/O:** subquestion → vector/MMR Texts → LLM scored Context summaries linked
  to original Text/Doc; session accumulates nonduplicate relevant contexts.
- **Dependencies/tests:** vector retrieval delegated to lmi (its internals not
  audited); summary model; `test_nonduplicate_contexts` and evidence tests.
- **Reuse:** Apache adapter/port into EvidencePacket extraction. Preserve numbers,
  exact spans and media independently of summaries. A weaker extractor may lose
  decisive units or negate the retrieval gain; measure slot coverage.

### P3 — Table/figure/equation media — VERIFIED_IN_CODE

- **Source/function:** `readers.py:92–143,426–557`; Docling
  `reader.py:38–281`; Nemotron `reader.py:136–498`; `core.py:230–287`.
- **I/O:** PDF → page text + ParsedMedia (tables/pictures/formulae) → Text chunks
  with media → multimodal evidence call. No native image embedding path established.
- **Dependencies/tests:** parser/plugin assets, Pillow, optional vision/API models;
  `tests/test_paperqa.py:test_querying_tables` (2357–2396), `test_images`,
  `test_equations` (2551 onward), plugin reader tests.
- **Reuse/risk:** prefer explicit Docling configuration, adapter preserving our
  IDs/bboxes. Do not enable a parser implicitly by installed-package order; do not
  assume root Apache covers the AGPL PyMuPDF plugin or third-party models.

### P4 — Generation and bibliography integrity — VERIFIED_IN_CODE

- **Source/function:** `docs.py:588–721`, `aquery`; `types.py:474–526`,
  `PQASession.populate_formatted_answers_and_bib_from_raw_answer`.
- **I/O:** scored contexts → answer → known-context citation IDs/bibliography;
  unknown keys are stripped from formatted output.
- **Dependencies/tests:** generation model, citation metadata, answer tests.
- **Reuse:** Apache citation mapping adapter; replace long-form answer formatting
  with exact WattBot schema. ID validation is deterministic, factual attribution
  remains model-driven. Stripping a bad key must not silently validate its claim.

### P5 — Citation traversal — NOT_IMPLEMENTED in public tool registry

- **Source:** `agents/tools.py:690–713` registry/default tools;
  `README.md:1121–1133` FAQ acknowledges private/internal differences.
- **I/O/dependencies/tests:** no public traversal tool contract or focused
  executable test established here. Published experiment is separate evidence.
- **Reuse:** independently construct within-corpus bibliography edges if justified;
  do not promise this capability by importing current PaperQA.

### O1 — Cross-encoder passage ranking — VERIFIED_IN_CODE + reported evaluation

- **Source/function:** `src/open_scholar.py:40–65,120–140`,
  `rerank_paragraphs_bge/reranking_passages_cross_encoder`.
- **I/O:** question + text/title passages → scores, reordered passages, positional
  mapping; optional citation-count popularity addition.
- **Dependencies/tests:** FlagEmbedding/reranker weights; no focused inference
  tests found. Published ablations are separate from this commit.
- **Reuse:** Apache adapter to our stable IDs; omit popularity boost unless tested.
  Reranker score does not prove answer sufficiency; support empty-input handling.

### O2 — Self-feedback and follow-up evidence — VERIFIED_IN_CODE, partially disabled

- **Source/function:** `open_scholar.py:257–364,639–700`,
  `get_feedback/process_feedback/edit_with_feedback[_retrieval]/run`.
- **I/O:** current answer/context → parsed feedback/query → optional additional
  Semantic Scholar abstracts → edit.
- **Dependencies/tests:** generator, S2 API and optionally reranker; peS2o follow-up
  line is commented. No focused tests; README command flags do not all match CLI.
- **Reuse/risk:** port a bounded *local* missing-slot recovery contract. Replace
  output-length acceptance with source/operand checks; do not rely on default
  path to retrieve new local documents or fulfill all feedback requests.

### O3 — Post-hoc citation insertion — VERIFIED_IN_CODE

- **Source/function:** `open_scholar.py:527–604`,
  `insert_attributions_posthoc_paragraph_all`, called at 702–707.
- **I/O:** answer paragraphs + reference text → LM rewritten/cited paragraphs.
- **Dependencies/tests:** generator and response delimiters; no focused tests found.
- **Reuse:** Apache adaptation as one verifier signal only. Claims and positional
  citation numbers can change. Initial final_passages may exclude new retrieval.
  No deterministic claim-source entailment or Decimal validation is supplied.

### O4 — Separate dense retrieval service — VERIFIED_IN_CODE at interfaces

- **Source/function:** `retriever/src/search.py`; `retriever/api/pes2o_ds.py`;
  `src/use_search_apis.py:386–413`, `retrieve_pes2o_passages`.
- **I/O:** query → sharded dense search → text passages/peS2o IDs → metadata.
- **Dependencies/tests:** corpus shards/indices, encoders, FAISS/search configuration,
  external metadata APIs; example server contains site-specific paths. Full
  datastore runtime and dependency internals not reproduced.
- **Reuse/risk:** local adapter/independent reproduction on 122 papers; full web
  datastore not recommended. Distinguish metadata hydration from passage recall.

### ESheep1 — Table/numerical/reasoning pipeline — UNVERIFIED in code

- **Source/function/commit/tests:** unavailable; do not invent a source symbol or SHA.
- **DOCUMENTED_ONLY:** paper Sections 4.1–4.7 describe HTML table extraction,
  predictors, external Python computation and reasoning. I/O descriptions are
  publication-level, not API contracts.
- **REPORTED_EXPERIMENTALLY:** sequential additions and competition results are
  summarized once in UPSTREAM_CODE_AUDIT.md. No isolated causal calculator effect
  or implementation safety verified here.
- **Reuse/risk:** independently test the evidence-extraction/calculator concept;
  no code port until license, source and actual tool boundary can be verified.

## What none of these records establishes

No audited upstream supplies a demonstrated, end-to-end WattBot-2026 combination
of exact source-quantity extraction, compatible population/year/geography slots,
dimensionally checked deterministic arithmetic, minimal sufficient paper citations,
and calibrated clean abstention under the official scorer. That gap is the
engineering target, not a claim that combining all upstream modules will win.
