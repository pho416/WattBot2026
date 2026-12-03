# Upstream code audit — 13 November 2026

## Scope and evidence rules

This is a static audit, not a reproduction or a leaderboard submission. No upstream
inference, model download, indexing, or paid API call ran. Existing local clones
were reused read-only. Selected Apache-licensed PaperQA/OpenScholar source files
were fetched at immutable commits into `source_snapshots/` for inspection, with
their licenses. No upstream implementation was installed in WattBot. APEX source
was read through the GitHub connector, not vendored. ElectricSheep source could
not be accessed. No validation answers or test labels were inspected.

`SOURCE_MANIFEST.json` pins upstream revisions. `LOCAL_SOURCE_MAP.json` pins the
working-tree WattBot files individually because several are untracked; git HEAD
alone does not describe the running experiment. Evidence labels used throughout:

- **VERIFIED_IN_CODE**: traced in the inspected executable path; not a runtime test.
- **DOCUMENTED_ONLY**: README/paper statement not established in that code path.
- **REPORTED_EXPERIMENTALLY**: author/organizer results, not reproduced here and
  not evidence of the same improvement on WattBot.
- **UNVERIFIED**: inaccessible, unavailable artifact, or dependency not inspected.
- **NOT_IMPLEMENTED**: absent from the inspected shipped path/registry; this is
  not an assertion that no private implementation exists.

Function ranges and data contracts appear in RAG_CAPABILITY_MATRIX.md. Links below
are pinned; line ranges refer to those revisions, not latest branches.

## 1. KohakuRAG

**Canonical:** https://github.com/Kohaku-Lab/KohakuRAG

**Commit:** `f3d27c8d24616b75508795766355632640979e5b`; local checkout
`E:/ref_repos/KohakuRAG`, clean when inspected. Pyproject's older Homepage owner
differs, but the clone remote and GitHub canonical metadata identify Kohaku-Lab.

**License:** `pyproject.toml:12` declares Apache-2.0; README advertises it, but the
root LICENSE target is absent and GitHub reports no detected license. Treat this
as a declared license with incomplete notice packaging, not a verified full
license bundle. Obtain/retain the applicable notice before copying code. No
Kohaku code was copied. Weights are separate: Jina v3's current official model
card states CC BY-NC 4.0; Jina v4's model card corrects its earlier label to the
Qwen Research License, with non-commercial restrictions. Prize-competition use
must be checked rather than assumed permitted by the Python package declaration.
[v3 model card](https://huggingface.co/jinaai/jina-embeddings-v3),
[v4 model card/license](https://huggingface.co/jinaai/jina-embeddings-v4).

### Actual execution

The application is more capable than the core default pipeline. The path is
`scripts/wattbot_fetch_docs.py:79–150` → `pdf_to_document_payload` → optional
`wattbot_add_image_captions.py:213–477` → `wattbot_build_index.py:119–169` →
`wattbot_answer.py:create_pipeline:518–572` → `_answer_single_row:580–751` →
`RAGPipeline.run_qa`/`structured_answer`. Workflows orchestrate these stages;
`kogine` is an application orchestration dependency, not a requirement of every
core class. Direct class usage is possible.

**Representation, VERIFIED_IN_CODE:** document → section → paragraph → sentence
with parent/child IDs and metadata. Sections are optional; the indexer can derive
them from text. Leaf embeddings propagate by averaging; full-paragraph and dual
embedding modes also exist. IDs use positional counters, so they are not immutable
across changed extraction order. A sentence's parent can restore a paragraph;
retrieving a section node/title does not by itself mean all its body text is used.
[types.py:8–88](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/types.py#L8-L88),
[indexer.py:76–261](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/indexer.py#L76-L261).

The default PDF parser uses pypdf text extraction, page-as-section structure and
embedded-image extraction. Images initially get dimension/name placeholders;
their bytes are not stored in that initial payload. The captioning stage reopens
the PDF, generates captions, stores compressed image bytes and adds storage keys.
The optional image index can embed captions or Jina-v4 image bytes. This is real
multimodal plumbing, but embedded raster-image extraction does not guarantee
capture of vector-drawn charts, equations, table grids or whole-page visual layout.
There is no first-class row/cell table model in `types.py`.
[pdf_utils.py:83–163](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pdf_utils.py#L83-L163).

**Retrieval, VERIFIED_IN_CODE:** default `SimpleQueryPlanner` returns one query;
the WattBot script instead instantiates `LLMQueryPlanner`, which proposes short
queries and keeps the original. Dense search covers sentences and paragraphs.
Optional BM25 results are appended, explicitly **not score-fused**. Parent/child
expansion follows matches. Deduplication is configurable. “Rerank” means occurrence
frequency/summed-score aggregation, not a neural cross-encoder. Deduplicating
before frequency aggregation can remove the frequency signal. A replacement
planner/embedder/store can be injected; the package does not enforce Jina-only
semantics at every interface.
[pipeline.py:283–627](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L283-L627).

**Generation/verification:** the application retries blank answers with growing
top-k and reduces context after certain failures. It normalizes simple Boolean
and range strings. Structured parsing accepts ref strings without validating
whether a ref proves the answer; malformed JSON becomes an empty answer object.
The ensemble aggregator implements independent, answer-first/ref-first and
union/intersection voting. None is a deterministic scientific verifier or unit
calculator. Image retrieval can send actual image bytes, but `structured_answer`
only sends the `images_from_vision` branch when configured; section-associated
images otherwise supply captions. This distinction matters when reproducing it.
[pipeline.py:675–870](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py#L675-L870),
[answer script](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/scripts/wattbot_answer.py#L580-L751).

**Tests/evaluation:** the three advertised tests are integration scripts requiring
OpenRouter and/or Jina downloads; they were inspected, not run. Sweep scripts
exist, but their existence is not an ablation result. No independently verified
held-out score/latency distribution at this commit was found in the inspected
README/docs/tests. **DOCUMENTED_ONLY** competition example: WattBot 2025, not 2026.

**Reproduction/reuse judgment:** credible hierarchical/multimodal candidate with
a new evidence/index adapter, license cleanup and separate model-weight review.
The earlier statement that adapting our corpus is “impossible” was wrong:
`DocumentPayload.sections` is optional and our parsed corpus already retains
sections/pages. Adaptation is feasible; rebuilding embeddings/parent links and
preserving exact provenance still costs work. CPU feasibility is a resource
tradeoff, not evidence against accuracy. Do not adopt its default parser,
frequency reranking or blank-retry policy without ablation.

## 2. Hybrid RAG / ElectricSheep

**Claimed canonical source:** https://gitlab.aicrowd.com/shizueyy/crag-new

**Commit/license/inference source:** **UNVERIFIED**. No local clone exists.
Project root, raw README, GitLab project API and commit-history URLs were attempted
through the web tool and were inaccessible. No SHA, file/function locations,
tests, dependency lock or reuse permission could be established. Do not substitute
an unrelated similarly named repository or infer that its unavailable code lacks
a feature.

**DOCUMENTED_ONLY algorithm:** the authors describe HTML chunk/table extraction,
attribute prediction, parametric-LM and KG knowledge extraction, a Python numerical
calculator, reasoning and false-premise/abstention guards. Their paper says a
trained SVM attribute predictor was **not merged into the submitted version**;
the submitted classifier used few-shot LLM prompting. This is not a source-verified
implementation or a safe-to-import calculator.

**REPORTED_EXPERIMENTALLY:** [paper v1, Sections 5/Tables 1–3](https://arxiv.org/html/2408.05141v1)
reports private Task-1 score 21.8 and sequential local additions: table extraction
6.1 → calculator 7.2 → reasoning 9.1 → final 15.8. These are cumulative additions,
not isolated leave-one-out effects. The paper's baseline rows differ between
tables, and one calculator-row percentage total is inconsistent; do not silently
repair or overinterpret it. CRAG scores reward correct answers and penalize wrong
ones differently from WattBot's field-weighted metric. No current-source runtime
or numerical-tool safety was reproduced. Reuse: concepts/experiment hypotheses
only until source and permissions are recovered.

## 3. APEX — CRAG 2024

**Canonical:** https://github.com/USTCAGI/CRAG-in-KDD-Cup2024

**Commit:** `df3fea49e365520124453de85b70063a634c4b4d`, default branch `master`.

**License:** GitHub metadata reports null; the inspected recursive tree contains
no LICENSE/COPYING/NOTICE file. Public visibility is not code reuse permission.
No code was copied. Architecture ideas may be independently reproduced after
appropriate review; direct imports/ports remain permission-gated. Router/model
weights referenced in README are external artifacts, not supplied source tests.

**VERIFIED_IN_CODE execution:** `main.py:100–142` creates a chat model, BGE-M3
retriever, BGE reranker and trained domain/dynamism classifiers, then invokes
`RAGModel.batch_generate_answer`. HTML pages/snippets are parsed by newspaper3k
with BeautifulSoup fallback and URL deduplication. With >5 search pages, 1024-token
chunks enter BM25 top-50 prefiltering; these are split into 256-token chunks,
densely retrieved top-10 and cross-encoder reranked to five. This is a staged
sparse→dense cascade, not parallel sparse/dense RRF. The optional Milvus path has
different top-k/top-n use; compare its source rather than assuming parity.
[retriever.py:16–185](https://github.com/USTCAGI/CRAG-in-KDD-Cup2024/blob/df3fea49e365520124453de85b70063a634c4b4d/models/retrieve/retriever.py#L16-L185).

The retriever returns text strings. It reconstructs `Document(text=...)` objects
without keeping the original page URL in the returned evidence contract. HTML
flattening does not preserve table/cell relationships, visual pages or a PDF
hierarchy. That is a substantial citation-F1 migration cost for WattBot.

The domain router selects prompt/data sources; sports/finance use mock KG data,
movie/music combine KG and pages, open uses pages. Temporal classifiers can force
“I don't know”. Further hardcoded abstentions include “average”, several query
substrings and an answer substring. These are actual executable policies, not a
general evidence sufficiency test. No deterministic scientific calculator or
closed-corpus citation verifier is present in this traced generation path.
[model.py:102–194](https://github.com/USTCAGI/CRAG-in-KDD-Cup2024/blob/df3fea49e365520124453de85b70063a634c4b4d/models/model.py#L102-L194).

**Tests/artifacts:** no test suite is present in the inspected tree; `evaluation.py`
is a rule/LLM grader, not proof the deployment works. Several trained model paths
in `main.py` are absent from the source tree; the README points to external
downloads. Dependencies are largely unpinned; CUDA, LangChain, LlamaIndex, Ray,
embedding/reranker weights and mock-KG service/assets are needed. No model files
were downloaded or their availability validated here.

**REPORTED_EXPERIMENTALLY:** [paper Tables 1–2](https://arxiv.org/html/2409.15337v1#S3)
reports Task-2 score 31.22 versus 29.17 without reranking; Task-3 31.66 versus
29.53 without preranking, with reported time 5.96 versus 68.17 seconds. It used
1,371 public cases and Llama3-70B. Its CRAG correct/missing/wrong scoring is not
WattBot scoring. Removing CoT raises raw accuracy while worsening the CRAG score,
illustrating why its conservative postprocessing cannot be transferred blindly.
Reported Task-2/3 second place is system-level evidence, not a calculator ablation.

**Reuse:** independently evaluate sparse/dense candidate cascades and a learned
reranker; do not port its domain taxonomy, blacklist abstentions or provenance-
discarding text interface.

## 4. BensonAnalyst WattBot 2026

**Canonical:** https://github.com/BensonAnalyst/wattbot-2026

**Commit:** `78d552437c33b8ee351b2e1e5cc06a67e02849d4`; reused clean local clone.
**License:** root MIT, copyright 2026 Benson Pang; permission notice must accompany
substantial copies. Existing local adapted subset retains that notice.

**VERIFIED_IN_CODE execution:** notebooks/callers invoke `run.answer_all:44–86` →
`Retriever.search:86–109` → `answer_question:284–305` → `ask` → `to_row`.
`docs.extract_pages:90–99` uses pdfplumber; `chunk_pages:108–128` makes overlapping
word windows within pages, preserving doc/page IDs. It does not preserve table
cells or native visual regions; flattening can break rows/headers.

Retrieval uses custom BM25, optional normalized BGE-small vectors and weighted RRF;
paper caps are optional. Explicit author-name hints **restrict** the candidate
documents rather than softly boosting them. This can suppress the other paper of
a cross-paper question. The run precomputes a wider pool, tries eight excerpts,
widens on refusal and optionally generates up to three new queries, merging to
20 excerpts. This is executable retry logic, not proof of operand coverage.
[retrieve.py:46–109](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/retrieve.py#L46-L109),
[run.py:44–86](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/run.py#L44-L86).

Question typing and Boolean/range/pair formatting are deterministic. Scale words
are parsed from answer strings using **float**, not source-verified Decimal
arithmetic. Scope, conflicting sources, arithmetic and citation faithfulness are
prompt rules. `to_row` may substitute a top retrieved ref when the model's ref is
invalid; `answer_all` converts exceptions into blank rows. Both are inappropriate
for our audit-grade evidence/error contract. Votes group numbers to three
significant figures and retain majority citations: an ensemble can agree on the
wrong operand or conflate distinct close values.
[answer.py:113–305](https://github.com/BensonAnalyst/wattbot-2026/blob/78d552437c33b8ee351b2e1e5cc06a67e02849d4/src/wattbot/answer.py#L113-L305).

**Tests/evaluation:** `tests/test_pipeline.py` exercises parsing, fake-embedding
fusion, cached fake LLMs, retries, type handling, citation fallback and voting.
These establish intended behavior, not competition accuracy. WRITEUP is a draft
with leaderboard/cost/runtime placeholders; no verified leaderboard score or
measured gain for the component bundle is supplied. Its tuning helper evaluates
document recall, not whether passages contain all answer evidence.

**Reuse:** selected MIT utilities and interface ideas; replace source-grounding,
arithmetic, exception semantics and fallback citations. It is not a complete
competition-grade solution merely because it is WattBot-specific.

## 5. PaperQA / PaperQA2

**Canonical:** https://github.com/Future-House/paper-qa

**Commit:** `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` on `main`. This 2026 source
is not the exact 2024 paper implementation. **License:** root Apache-2.0; Docling,
Nemotron and pypdf reader packages are Apache-2.0; the separate
`packages/paper-qa-pymupdf/LICENSE` is **AGPL-3.0**. Reader selection is therefore
a real dependency/license decision, not covered by the root badge alone.

**VERIFIED_IN_CODE execution:** `agents.main.agent_query:54–85` → `run_agent` →
tool-selection environment → `PaperSearch`/`GatherEvidence`/`GenerateAnswer`.
Local paper discovery uses a Tantivy index; evidence discovery uses vector MMR
through the `lmi` dependency. `Docs.aget_evidence` summarizes/scores each retrieved
Text with an LLM and retains the original Text/Doc link. `Docs.aquery` serializes
selected contexts, generates an answer and formats grounded bibliography keys.
[docs.py:456–721](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/docs.py#L456-L721).

The agent can gather evidence for a more specific subquestion and retry tools;
this is operational multi-step planning. Prompt suggestions such as “five pieces
of evidence” are not exact operand-coverage proofs. Evidence relevance is an LLM
score; invalid JSON/errors have explicit context-creation failure types. Tool
limits/timeouts exist, but a timeout handler can make an additional answer call
after the timed rollout, so it is not a strict whole-run budget by itself.

Docling/Nemotron readers preserve media alongside page text, including table
representations, image crops and equation/formula imagery. Media can be enriched
by an LLM and sent during evidence summarization. This is real multimodal input;
it is not proof of dense visual retrieval. The test suite explicitly notes lack
of image embeddings. Page-associated media can be attached to multiple text
chunks. Default reader selection prefers the installed PyMuPDF plugin, then
pypdf; installing a package can change behavior unless parser/config is pinned.
[Docling reader:38–281](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/packages/paper-qa-docling/src/paperqa_docling/reader.py#L38-L281),
[core.py:178–380](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/core.py#L178-L380).

Citation formatting strips unknown context IDs, but it does not deterministically
prove that each numeric claim is entailed. There is no WattBot Decimal/unit
contract in this answer path. Crucially, the public tool registry has no citation-
traversal tool; README FAQ explicitly says internal/private tools differ. Do not
claim the published citation-traversal experiment was reproduced by installing
this commit. [registry](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/agents/tools.py#L690-L713),
[FAQ](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/README.md#L1121-L1133).

**Tests:** extensive unit/integration and recorded-cassette tests exist: agents,
timeouts, duplicate evidence, querying tables with text removed, images and
equations. Not executed here: dependencies/models/APIs were deliberately not
installed. These tests are stronger evidence of media plumbing than a README.

**REPORTED_EXPERIMENTALLY:** [2024 paper, Sections 2–3/8](https://arxiv.org/html/2409.13740v2)
reports LitQA2 accuracy 66.0% ±1.2 and precision 85.2% ±1.1 over three runs; prior
PaperQA accuracy was 36.7%. A fixed non-agentic sequence was significantly worse.
Weaker RCS summarizers sometimes reduced accuracy; deeper evidence ranking helped,
while larger chunks/Grobid did not significantly help LitQA2. The paper separately
reports WikiCrow article latency 491.5 seconds and cost $4.48 on average—not QA
costs or current prices. It tested a later 101-question set after tuning. This is
scientific-search evidence with different tasks, metrics and tools, not a WattBot
score forecast or an ablation of every current plugin.

**Reuse:** strongest open implementation reference for evidence objects, model-
based relevance/extraction and bounded agent tools. Prefer an adapter restricted
to the 122-paper corpus; preserve exact source spans beside any summary. Full
adoption requires replacing long-form output with WattBot's numeric/categorical
schema and supplying missing deterministic verification.

## 6. OpenScholar

**Canonical:** https://github.com/AkariAsai/OpenScholar

**Commit:** `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1`; root Apache-2.0.
Training/Contriever subtrees and generator/retriever weights have separate license
and artifact requirements; the Apache root is not a grant for all weights/data.
No model weights were copied. The 2026 published evaluation is later than the
inspected repository's latest source commit; do not assume exact reproducibility.

**VERIFIED_IN_CODE execution:** `run.py:100–258` loads cached `ctxs`, optionally a
FlagReranker and vLLM/API model, then `OpenScholar.run:606–715` reranks, caps source
passages, generates, optionally obtains feedback, edits and optionally inserts
post-hoc citations. The dense retriever is a separate offline/API subsystem using
peS2o shards; main generation does not itself build or search a PDF index.

Cross-encoder passage ranking is implemented and can optionally add citation-
count popularity scores. Context indices are positional; input dedup uses first
100 text characters plus title, risking collisions. Per-paper capping uses `>`
rather than `>=`, so it admits one more than the nominal cap. The passed
`use_abstract` option is overridden to False in the main reranking call. These are
source observations, not executed bug demonstrations.
[open_scholar.py:40–65,606–630](https://github.com/AkariAsai/OpenScholar/blob/0e9b8fb912273d3dae39e593da86e4f6d3bf8de1/src/open_scholar.py#L606-L630).

**Feedback discrepancy:** the loop processes at most three parsed feedback items.
Its peS2o follow-up retrieval line is commented out. New retrieval only occurs
through the optional Semantic Scholar branch in that path, otherwise retrieval-
requiring feedback can produce no new evidence. The length-ratio acceptance
heuristic is not a scientific correctness verifier. Post-hoc attribution is
another generator call, not deterministic entailment; it prefers `final_passages`
from initial generation, which may omit newly appended feedback contexts.
[feedback path:639–707](https://github.com/AkariAsai/OpenScholar/blob/0e9b8fb912273d3dae39e593da86e4f6d3bf8de1/src/open_scholar.py#L639-L707).

The README full-pipeline example has flag misspellings (`--feedack`, `--posthoc`)
relative to argparse (`--feedback`, `--posthoc_at`). API/local paths still import
vLLM/torch. Supplied retriever server examples include environment-specific paths;
local paper-corpus use needs an adapter. Code estimates API costs from word counts
and fixed prices, not provider-reported billing. No focused inference regression
suite was found; the large training subtree's tests test the training framework,
not this retrieval-feedback-attribution loop.

**Ingestion/verification limits:** this inference path consumes scientific text
passages/abstracts from external retrieval and ar5iv parsing. No native PDF table
cell reconstruction, image evidence path or unit-aware deterministic calculator
was found in that path. It is a long-form synthesis architecture, not a WattBot
submission formatter.

**REPORTED_EXPERIMENTALLY:** [Nature 2026, inference/retrieval ablations](https://www.nature.com/articles/s41586-025-10072-4)
reports OpenScholar-8B correctness advantages over GPT-4o/PaperQA2 of 6.1/5.5 points
on its scientific synthesis evaluation. Removing reranking caused the largest
inference losses. On Scholar-CS, combined retrieval scored 49.6 correctness/47.6
citation F1 versus web-only 45.9/12.6 in a controlled retrieval comparison. Longer
context sometimes hurt an untrained base model. These are reported research
metrics, not WattBot answer-unit accuracy or the same pinned source execution.

**Reuse:** adapt cross-encoder ranking, feedback-driven missing-evidence requests
and citation revision interfaces; replace external-corpus discovery, ID mapping,
cost estimates and acceptance heuristics. Do not download the 45-million-paper
store for a closed 122-paper task. GPU/strong API models remain legitimate options
for the much smaller local corpus.
