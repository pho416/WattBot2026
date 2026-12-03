# Real KohakuRAG recovery receipt

## Subsequent controller accounting correction

The historical 12 hierarchy reads versus 0 controller aggregate discrepancy in the final experiment is now corrected in `EvidenceGapRecoveryController.run`. The typed index batch count joins the shared hierarchy counter, and cumulative excess rejects the returned batch before merge and stops recovery. Six new offline regression cases pass; no retrieval was repeated and no original receipt was rewritten. See [HIERARCHY_ACCOUNTING_CORRECTION.md](./HIERARCHY_ACCOUNTING_CORRECTION.md). The missing supported before/after recovery gate remains unmet; STEP 03 stays PARTIAL.

## Dependency blocker status

The initial pinned-index import blocker was `ModuleNotFoundError: kohakuvault`. The user authorized the historical `kohakuvault==1.1.0` pin in the dedicated WattBot environment. It and only the missing pinned-source/runtime dependencies were added without replacing critical packages. The historical checkpoint `pinned_index_blocker.json` is retained as the before-install failure receipt. Package versions, imports and dependency health are recorded in [DEPENDENCY_RESOLUTION_AUDIT.md](./DEPENDENCY_RESOLUTION_AUDIT.md).

## Actual pinned-index retrieval

The existing `recover_gap_queries` adapter now completed actual calls through the pinned `RAGPipeline.retrieve` implementation, on a temporary copy of the immutable native index, using the already-cached local Jina embedder in offline mode. `run_qa`, the model-backed planner, chat completion and provider calls were not used.

- The first two-query probe executed two dense operations but expanded to 24 nodes / 52,432 characters, beyond the existing 48,000-character batch bound. It failed closed without truncation or assessment; see [real_kohaku_seed_retrieval.json](./test_receipts/real_kohaku_seed_retrieval.json).
- A one-query probe completed with one dense operation, zero provider calls, and 12 validated native packets (10,318 characters); see [real_kohaku_single_query_probe.json](./test_receipts/real_kohaku_single_query_probe.json).
- The targeted `U-net LIDC` invocation completed with one dense operation, zero provider calls, and 11 native packets (23,883 characters). The receipt records exact native node IDs/text, document hashes and pages; see [real_kohaku_relation_queries.json](./test_receipts/real_kohaku_relation_queries.json).
- Reassembly of the exact saved native results marks the LIDC training statement `SUPPORTED` with the exact source anchor `In perspective, our U-net model trained on the LIDC`, and leaves the matched DRIVE-only passage `UNRESOLVED` for the LIDC relation. Its PDF hash matches both the corpus manifest and packet provenance; see [real_kohaku_saved_node_assembly.json](./test_receipts/real_kohaku_saved_node_assembly.json).

The pinned native index SHA-256 remained `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14` in all recorded retrievals. No index file, PDF, checkpoint, or label was modified.

## Remaining acceptance gap

### Final controlled experiment update

The subsequent [final one-case experiment](./FINAL_MISSING_SOURCE_EXPERIMENT.md) retained and source-validated all 12 nodes in the authentic saved seed batch for “Which dataset was used to train U-net?”. The initial batch has no U-net mention. A question-only requirement (no proposed dataset identity) produced the controller query `U-net training dataset`. One real native index search added 9 validated nodes / 11,784 characters; the complete final set has 21 packets / 22,102 characters. Index and PDF hashes remained unchanged, provider calls were zero, and execution succeeded.

Reassessment remained `UNRESOLVED → UNRESOLVED`, with zero supported source-coverage progress and zero semantic progress. The controller stopped at `NO_COVERAGE_PROGRESS`. Retrieved trained-on wording does not bind through the current generic non-numeric fact matcher. A wrong-model counterfactual over unchanged final evidence is unsupported. This demonstrates a real source-retrieval transition, **not** a supported missing-role transition. The adapter's 12 hierarchy reads are also absent from the controller's aggregate hierarchy count (0); that discrepancy is recorded without claiming complete accounting. No additional searches were attempted.

Persisted before/after states, exact requirements, generated query, provenance and budgets are in [before.json](./test_receipts/final_missing_source_experiment/before.json), [after.json](./test_receipts/final_missing_source_experiment/after.json), and [summary.json](./test_receipts/final_missing_source_experiment/summary.json).

**A supported before/after missing-bridge recovery has not been demonstrated.** Earlier targeted retrieval already contained its bridge; the final experiment above has a valid initial source gap but does not improve typed requirement support. We cannot report that the controller completed the missing role or improved supported before/after chain coverage. The real index and source-grounding path work, but Stage 03 remains **PARTIAL**.

The semantic model is still unavailable/pending. The deterministic direct source frame above is explicit textual support; it does not prove general paraphrase or multi-hop semantic reasoning. Fixture-based controller bridge tests remain distinct from the real-index receipts.
