# Step 03 retrieval-interface audit

## Canonical path

The existing answer path remains `KohakuWattBot.answer` in [kohaku_production.py](../../../../wattbot/kohaku_production.py). It creates the normal Kohaku pipeline through `kohaku_live.pipeline`, obtains the initial result through `kohaku_live.answer`, converts the returned native snippets for Step 2 when the feature dependency is enabled, and invokes `recover_evidence_gaps` only when `evidence_gap_recovery_enabled` is true. Step 3 diagnostics do not replace `native`, do not change `refine_native` inputs, and do not change the source-bound verifier.

The normal `kohaku_live.answer` path calls upstream `RAGPipeline.run_qa`, which invokes retrieval and then model-backed query planning and answer generation. That entry point is **not** used for recovery. The read-only targeted adapter is `recover_gap_queries` in [kohaku_recovery.py](../../../../wattbot/kohaku_recovery.py); it replaces the pipeline planner with the already validated deterministic recovery query list and calls `RAGPipeline.retrieve` directly.

## Pinned upstream path

The reused source is the existing complete local KohakuRAG checkout at `references/upstream/kohakurag`, a symlink to the pre-existing `outputs/research/linux_migration_20261115/upstream/kohaku` checkout. Remote: `https://github.com/Kohaku-Lab/KohakuRAG.git`; commit `f3d27c8d24616b75508795766355632640979e5b`; `pyproject.toml` declares Apache-2.0. No upstream source was modified.

In that checkout:

1. `src/kohakurag/pipeline.py::RAGPipeline.retrieve` awaits the planner, embeds the planned queries, performs one `store.search` per query, applies configured deduplication and frequency reranking, then expands snippets via `matches_to_snippets`.
2. The canonical normal profile uses `top_k=16`, three LLM-planned queries, `parent_depth=1`, `child_depth=0`, `snippet_dedup="none"`, frequency reranking, and `bm25_top_k=0`.
3. Recovery substitutes at most two already-built queries, caps `top_k` at 6 per query, keeps the same frequency and hierarchy settings, disables BM25, counts each dense search and hierarchy node, and records query-to-node attribution.
4. Recovery never calls `RAGPipeline.run_qa`, `LLMQueryPlanner`, chat completion, or an answer/proof model. Embeddings are local through the already-loaded canonical embedder.
5. The adapter copies the pinned `native.db` to a temporary directory before opening a writable Kohaku store. It verifies the copy hash and rechecks the original index hash after retrieval. It refuses a non-empty SQLite WAL.

## Dependency and import blocker

The initial real adapter call failed before the native store opened because `kohakuvault` was missing; that historical failure remains in [pinned_index_blocker.json](./test_receipts/pinned_index_blocker.json). Following the user's narrow authorization, `kohakuvault==1.1.0` and missing historical pinned-source/runtime dependencies were added only to the dedicated WattBot environment. Required vault imports and `pip check` now pass; see [DEPENDENCY_RESOLUTION_AUDIT.md](./DEPENDENCY_RESOLUTION_AUDIT.md).

## Actual pinned-index execution

Subsequent calls used the actual pinned `RAGPipeline.retrieve` interface with local cached Jina embeddings, deterministic query lists, and a temporary copy of the native index. One-query calls executed one dense search each and returned 12 and 11 validated evidence packets in recorded probes. The targeted `U-net LIDC` result contains a native passage supporting that relation; source reassembly marks it explicitly supported, while a DRIVE-only passage does not support the LIDC relation. Details and exact source anchors are in [REAL_KOHAKURAG_RECOVERY_RECEIPT.md](./REAL_KOHAKURAG_RECOVERY_RECEIPT.md).

A two-query batch performed two dense operations but expanded to 24 nodes / 52,432 characters, exceeding the existing 48,000-character cap. The adapter failed closed before assessment or truncation; this is recorded in [real_kohaku_seed_retrieval.json](./test_receipts/real_kohaku_seed_retrieval.json). Successful retrieval receipts record zero provider calls, and the original index SHA-256 remained `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`.

**Status:** canonical retrieval against the pinned index is operational and verified. A genuine missing-bridge before/after recovery is still unproven: the successful targeted query already returned its bridge, so it cannot be reported as recovery progress. The feature remains experimental and STEP 03 remains **PARTIAL**.
