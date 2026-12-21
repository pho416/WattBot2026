# WattBot 2026 Phase 2: technical review and implementation plan

Reviewed **2026-11-13**. This is a research and planning deliverable; no implementation,
dependency installation, model download, baseline rebuild, or new experiment was performed.

**Recommendation:** extend the existing JSONL corpus and frozen bm25s index with
Sentence Transformers embeddings, exact FAISS search, chunk-level RRF, and a neural
reranker retaining several passages per paper. Adapt KohakuRAG's bounded context
expansion ideas rather than adopting its storage/orchestration stack. Start with small
CPU models; test Qwen3's 0.6B embedding and reranking models on a suitable GPU server.
The strongest configuration remains an experimental question, not an established result.

## 1. Verified starting point

The existing corpus contains **122 documents, 2,336 pages, 3,638 sections and 10,765
chunks**. `indexing.py` adds title/section context; `retrieval.py` scores all chunks,
then ranks documents by their best chunk. Its existing `deduplicate=False` interface
already exposes multiple chunks without changing the baseline. Section relationships
and raw layout blocks are available for expansion.

Authoritative saved results in [bm25_metrics.json](outputs/bm25_metrics.json):

- All 240 citation-bearing questions: Recall@1/5/10/20 =
  **0.74305556 / 0.91041667 / 0.96388889 / 0.98125000**; MRR **0.84092912**;
  all-references-covered@20 **0.97500000**. Five reference-free questions are excluded.
- Development: 196 questions, 191 citation-bearing; Recall@1 **0.75828970**,
  Recall@20 **0.98691099**, MRR **0.85615257**, any-reference@20 **0.99476440**.
- Existing 49-question validation: Recall@1 **0.68367347**, Recall@20 **0.95918367**,
  MRR **0.78158876**. These are previously exposed Phase 1 results.
- Current JSON latency: p50 **4.259 ms**, p95 **6.981 ms**. The Markdown report records
  an earlier timing run, **5.01/7.85 ms**; retain both, do not overwrite or conflate them.

[Failure inspection](outputs/baseline_report.md) identifies complementary-paper misses:
q150's second paper ranks 21, q156's ranks 25, and q221's ranks 44 despite its table
being extracted. All-data CrossPaper/ Reconcile all-reference coverage@20 is
**0.84210526 / 0.81818182**. Correct-paper hits can still select a bibliography,
contents list, or passage about water instead of energy. Prioritize ranking and
passage selection alongside coverage; document recall does not measure evidence recall.

## 2. Repository comparison and reuse decisions

All four requested repositories were accessible. References below identify reviewed
revisions; model snapshots must be pinned separately when implementation begins.

**KohakuRAG — adapt concepts, avoid a framework migration.** At
[`f3d27c8`](https://github.com/Kohaku-Lab/KohakuRAG/tree/f3d27c8d24616b75508795766355632640979e5b),
the indexer builds document → section → paragraph → sentence nodes, with direct leaf
embeddings and averaged parent vectors. The default retrieval path searches sentences
and paragraphs, then expands through parent/child links; constructing parent embeddings
does not mean it performs mandatory document-first hierarchical search. Our hierarchy
already supports analogous expansion without resegmentation or SQLite/KohakuVault.
[Indexer](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/indexer.py),
[datastore](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/datastore.py).

Its hybrid implementation appends deduplicated SQLite FTS5 BM25 hits after dense
retrieval; **it is not RRF**. Its frequency/score/combined reranking aggregates
multi-query hits; **it is not a neural cross-encoder**. Preserve these distinctions.
Its prefix-based ancestor deduplication cannot be copied onto our hashed IDs: use
`section_id` and `parent_section_id` explicitly. Do not introduce its LLM query planner,
answering, voting, new parser, or database dependencies.
[Hybrid documentation](https://github.com/Kohaku-Lab/KohakuRAG/blob/main/docs/bm25_hybrid_search.md),
[pipeline source](https://github.com/Kohaku-Lab/KohakuRAG/blob/f3d27c8d24616b75508795766355632640979e5b/src/kohakurag/pipeline.py).

**Qwen3-Embedding — reuse models through supported dependencies.** The reviewed
[`44548aa`](https://github.com/QwenLM/Qwen3-Embedding/tree/44548aa5f0a0aed1c76d64e19afe47727a325b8f)
repository supplies embedding/reranking recipes, not a hierarchical retrieval engine.
Qwen3-Embedding-0.6B produces 1,024-dimensional vectors and supports instruction-aware
queries. Its saved query prompt is `Instruct: {task}\nQuery:{question}`; document prompt
is empty. Use separate query/document encoding, apply the query instruction exactly
once, and normalize both vectors. Raw Transformers inference requires correct
last-token pooling, not BERT-style CLS pooling.
[Model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B),
[saved prompts](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/main/config_sentence_transformers.json).

Qwen3-Reranker uses a chat-formatted relevance task and yes/no token logits. Current
Sentence Transformers supports this through `CrossEncoder`; use that supported path,
with a parity smoke test, rather than copying the repository example's hard-coded
CUDA/FlashAttention wrapper. Raw logit differences and sigmoid probabilities induce
the same ranking; neither should be added directly to BM25 scores.
[Current reranker usage](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B#using-sentence-transformers),
[CrossEncoder implementation](https://github.com/huggingface/sentence-transformers/blob/v6.3.0/sentence_transformers/cross_encoder/model.py).

**Sentence Transformers — primary neural inference dependency.** The supplied UKPLab
URL redirects to `huggingface/sentence-transformers`. Reviewed stable release
**v6.3.0**, released November 11; `main` identifies itself as **6.4.0.dev0**.
Reuse `SentenceTransformer.encode_query` / `encode_document`, batched inference,
normalization, revision/local-cache controls, and `CrossEncoder.predict` / `rank`.
Its retrieve–rerank examples fit our modular pipeline. Its RRF evaluator is a useful
reference, but our runtime fusion and document-set metrics should remain small local
modules rather than adopting a training/evaluation framework.
[Release](https://github.com/huggingface/sentence-transformers/releases/tag/v6.3.0),
[encoding API](https://sbert.net/docs/package_reference/sentence_transformer/model.html),
[RRF evaluator](https://github.com/huggingface/sentence-transformers/blob/v6.3.0/sentence_transformers/sparse_encoder/evaluation/reciprocal_rank_fusion.py).

**bm25s — retain the installed dependency and existing index.** Reviewed upstream
[`ca2b051`](https://github.com/xhluca/bm25s/commit/ca2b0511887e6953b1a1747ed637ed5e8f9e1e40).
Its eager sparse scoring, persistence and memory mapping already match Phase 1.
Keep installed **0.3.16**, Lucene BM25, k1=1.5, b=0.75 and current tokenization unchanged.
It supplies lexical ranking, not parent expansion or neural reranking. Add an adapter
around the existing retriever; do not replace it with Kohaku's FTS5 scoring.
[Upstream usage](https://github.com/xhluca/bm25s#quickstart).

## 3. Compatibility, licensing and compute

- **Environment:** Python 3.11.9; 12 logical CPUs; approximately 16.5 GB physical RAM,
  with 4.4 GB available at inspection. PyTorch, Sentence Transformers, Transformers and
  FAISS are absent from the existing environment. GPU/VRAM is **unverified**:
  `nvidia-smi` is unavailable and the Windows video-controller query was denied.
- **Dependency isolation:** use a separate Phase 2 environment. ST v6.3.0 declares
  Python >=3.10, Torch >=2.2 and Transformers >=5,<6; older Qwen README minimum-version
  recipes are not a compatible full lockfile. Resolve and smoke-test a pinned stack,
  including NumPy/FAISS/SciPy/scikit-learn binary compatibility. FAISS supports CPU
  installation on Windows, but verify the chosen distribution; GPU work is best
  provisioned separately on Linux. No FlashAttention requirement for the first path.
  [ST dependency declarations](https://github.com/huggingface/sentence-transformers/blob/v6.3.0/pyproject.toml),
  [FAISS installation](https://github.com/facebookresearch/faiss/wiki/Installing-Faiss).
- **Licenses:** bm25s and FAISS are MIT; Sentence Transformers, the selected MiniLM/
  TinyBERT rerankers and Qwen3 model cards declare Apache-2.0; BGE-small declares MIT.
  Kohaku's README/metadata declare Apache-2.0, but its root `LICENSE` fetch returned
  **404**. Qwen's example repository also had no root LICENSE file in the inspected
  tree (404); distinguish that from explicitly licensed model weights. Verify notices
  before copying source; prefer dependencies and independently implemented adapters.
  [bm25s license](https://github.com/xhluca/bm25s/blob/main/LICENSE),
  [FAISS license](https://github.com/facebookresearch/faiss/blob/main/LICENSE),
  [ST license](https://github.com/huggingface/sentence-transformers/blob/v6.3.0/LICENSE),
  [MiniLM card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2),
  [TinyBERT card](https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2),
  [Kohaku metadata](https://github.com/Kohaku-Lab/KohakuRAG/blob/main/pyproject.toml).
- **Do not inherit Jina defaults casually:** Jina v3 is CC-BY-NC-4.0; v4's current card
  specifies the **Qwen Research License**, correcting an earlier CC-BY-NC declaration.
  These are separate from Kohaku's declared code license. Its remote-code/model
  dependencies and database stack add unnecessary initial integration work.
  [Jina v3](https://huggingface.co/jinaai/jina-embeddings-v3),
  [Jina v4 license](https://huggingface.co/jinaai/jina-embeddings-v4#license).

**Practical model tiers; memory figures are parameter-storage estimates, not measured
peak RAM/VRAM or runtime guarantees:**

- Local first: **BAAI/bge-small-en-v1.5**, 384 dimensions, 512 model tokens, roughly
  134 MB FP32 parameters. Use its recommended query-only retrieval instruction;
  passages remain unprefixed. Pair with **cross-encoder/ms-marco-MiniLM-L6-v2**
  (roughly 91 MB FP32); use **ms-marco-TinyBERT-L2-v2** (roughly 18 MB) if the CPU
  throughput pilot is too slow. These are inexpensive starting points, not claimed SOTA.
  [BGE card](https://huggingface.co/BAAI/bge-small-en-v1.5),
  [MiniLM configuration](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/blob/main/config.json),
  [TinyBERT configuration](https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2/blob/main/config.json).
- GPU accuracy candidate: **Qwen/Qwen3-Embedding-0.6B + Qwen/Qwen3-Reranker-0.6B**.
  Each nominal 0.6B model needs about **1.2 GB FP16/BF16 or 2.4 GB FP32** just for
  parameters. Activations, framework buffers and temporary loading allocations add
  memory. An **8 GB GPU is a proposed pilot target, not a verified minimum**; load
  stages sequentially and start with small batches and 1,024–2,048-token limits.
  Avoid automatic 4B/8B downloads or full 32K sequences.
- At 10,765 vectors, a float32 matrix needs **15.8 MiB at 384 dimensions / 42.1 MiB at
  1,024 dimensions**, calculated as N × dimensions × 4 bytes. Keeping both a matrix
  cache and FAISS copy roughly doubles that portion. Metadata, model memory and extra
  table windows are additional. Exact search is sufficient at this corpus size.

## 4. Proposed architecture: additions alongside Phase 1

1. **Dense adapter:** reuse `chunks.jsonl`, title and section paths. Batch embeddings
   into resumable shards; persist a float32 matrix, FAISS `IndexFlatIP` and an explicit
   row → chunk/window ID mapping. Normalize database and query vectors for cosine
   search. Fingerprint corpus/context text, model/tokenizer commit, prompt strings,
   pooling, dimensions, normalization, dtype and token limits. Refuse mismatched cache
   reuse. No vector database service or approximate index is needed.
   [FAISS cosine guidance](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances).
2. **Hybrid adapter:** initially retrieve 200 chunks from each branch, configurable.
   Compute `RRF(c) = Σ weight_i / (60 + rank_i(c))`, using 1-based ranks, zero
   contribution for absent hits, and stable ID tie-breaking. Deduplicate identical
   chunk IDs, not documents; never add raw cosine and BM25 scores. Implement this
   small runtime function ourselves, with tests against the ST reference.
3. **Candidate and evidence selection for hybrid reranking:** anchor the BM25 top-20 documents, add up to
   20 distinct hybrid documents, and retain three unique candidate passages per paper
   from either branch. Fill anchors from their per-document scores when global chunk
   depth excludes them. Rerank approximately 120 query/passage pairs. These are pilot
   budgets, not tuned optima; measure candidate coverage before final ranking.
4. **Neural reranker:** score chunks jointly with the query and contextual metadata.
   Initially rank each document by its maximum reranker score while returning its
   best three passages, with page/section/chunk provenance. Test a second-supporting-
   passage aggregation only on development. Preserve a labeled retrieval tail for
   documents outside the rerank budget; do not silently mix RRF and reranker scores
   or mislabel candidate-truncated MRR as full-ranking MRR.
5. **Bounded hierarchy:** use actual parent links and same-section neighboring chunks
   for context expansion; retain seed IDs separately from added context. Avoid whole-
   paper expansion or a section-first hard filter. Model tokens differ from Phase 1's
   lexical tokens: record truncation, and window oversized tables by rows with repeated
   headers/captions and reversible parent IDs. Keep the original chunks unchanged.
6. **Multiple papers:** return a ranked document list with independent passage bundles;
   preserve document diversity rather than spending the entire budget on one paper.
   Initially disable query decomposition. Add at most two generic clause-based
   subqueries only if a development ablation improves CrossPaper/Reconcile coverage
   under a comparable candidate budget. Keep the original query. Neither gold IDs
   nor training evidence-type flags enter inference; no LLM planning or answering.

Suggested new modules: `dense.py`, `fusion.py`, `reranking.py`, `context.py`, and a
Phase 2 experiment driver. Reuse common serialization and metric definitions. Preserve
`indexing.py`, `retrieval.py`, Phase 1 artifacts, original split and `Score.py`.

## 5. Prioritized implementation and evaluation gates

1. **Freeze inputs and smoke-test dependencies.** Record hashes, model revisions,
   licenses and hardware. Test prompt application once, padding/pooling, vector norms,
   index save/load and mapping, stale-cache rejection, and reranker score direction.
   Pilot 100 chunks and 10 development queries before embedding the full corpus.
2. **Measure ranking first:** add BM25 + MiniLM reranking as a diagnostic alongside
   unchanged BM25. This isolates reranking benefit from dense retrieval cost.
3. **Run the four required development ablations:** A BM25, B dense, C BM25+dense RRF,
   D hybrid+reranker. Reuse cached embeddings/candidates. Start with RRF constant 60,
   equal weights and the budgets above; only investigate a small predefined change
   when diagnostics justify it. Add context expansion as a separate ablation.
   Dense-only B uses dense candidates alone, without BM25 anchors.
4. **GPU escalation:** compare Qwen 0.6B against the small-model path using development
   only, after confirming device memory and actual batch throughput. Adopt greater
   complexity only for measured gains. Bibliography/contents handling and unit aliases
   are separate development ablations, not automatic deletions or case-specific fixes.
5. **Freeze a shortlist, then validate once.** Keep the original 196/49 IDs and existing
   Phase 1 validation lock intact. The new driver needs a separate Phase 2 lock binding
   the entire shortlist and code/config/model hashes before any validation scores are
   examined. Choose the development MRR/coverage/latency tradeoff first; reject material
   Recall@20 or multi-paper coverage regressions. Run the frozen shortlist in one
   validation batch with no subsequent validation-guided adjustment. The reused
   holdout was exposed in Phase 1, so it is not a pristine new independent test set.
6. **Export under `outputs/phase2/`:** an ablation CSV/Markdown report, per-question
   predictions and misses, passage examples, model/config manifests, runtimes,
   embedding/index bytes, process peak RSS and CUDA allocated/reserved peaks.
   Report Recall@1/5/10/20, MRR, all-reference coverage@k, CrossPaper/Reconcile and
   cohort breakdowns; latency p50/p95 must include online query encoding, retrieval,
   fusion and reranking, with context cost identified. Report offline indexing cost
   separately. Cold/warm and cached/live timings must not be conflated.

For paired comparisons, export per-question wins/losses/ties for MRR and recall,
plus seeded paired-bootstrap 95% intervals for metric differences. The 49-question
validation set and small multi-paper subsets warrant cautious interpretation. Inspect
passages qualitatively, including q057/q150/q156/q221; no exhaustive passage labels
exist, so do not claim evidence Recall@k. Keep no-reference questions separate and
make no answer-quality or leaderboard-improvement claim from retrieval alone.
