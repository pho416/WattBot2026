# Minimal hierarchy accounting correction

## Confirmed cause

The native `recover_gap_queries` adapter already returns its counted reads in `RecoveryBatch.hierarchy_node_lookups`. In the authentic final experiment this was 12, also recorded under `receipt.hierarchy_nodes_read`. The controller's local-context branch added this field to `round_hierarchy`, but its index branch accumulated only physical requests, returned nodes and dense retrieval operations. Consequently the final report and round trace omitted index-triggered hierarchy expansion and the shared hierarchy budget did not consider it.

## Exact change

In [EvidenceGapRecoveryController.run](../../../../wattbot/evidence_gap_recovery.py):

- Add the validated index batch's `hierarchy_node_lookups` to the round counter before status handling. Completed reads therefore remain counted even if extraction or retrieval later fails.
- Before merging an otherwise successful batch, compare `total_hierarchy + round_hierarchy` with the existing `max_hierarchy_node_lookups` limit. An excess produces `BUDGET_EXHAUSTED` / `HIERARCHY_NODE_LOOKUP_BUDGET_EXHAUSTED`, preserves the actual count, rejects the batch before reassessment and prevents further recovery.
- The existing local branch and shared round/total serialization are unchanged. The typed batch field remains authoritative; arbitrary receipt metadata is not parsed as operation accounting.

No adapter, source-evaluator, query generator, verifier, feature default or proof-prompt change was made. No new live retrieval was executed. Historical receipts retain the observed 12-versus-0 discrepancy; they have not been retroactively rewritten as corrected executions.

## Enforcement boundary

The controller enforces acceptance and continuation at the returned-batch boundary. It cannot preempt hierarchy reads already performed inside the awaited adapter call; an over-budget batch honestly reports its observed work, even above the limit, but contributes no evidence and triggers no further call. This correction does not claim a strict physical read ceiling inside an in-flight call or add a new remaining-budget adapter protocol. Index-triggered hierarchy reads now share the same cumulative counter as local reads.

## Executable tests

Six added collected cases in [test_evidence_gap_recovery.py](../../../../tests/test_evidence_gap_recovery.py):

- `test_index_hierarchy_reads_are_counted_with_real_adapter_receipt_shape`: 12 reads from the saved real adapter receipt shape, and acceptance at the exact default limit of 24. The unchanged explicit synthetic bridge remains supported. This is a deterministic accounting fixture, not another real retrieval run.
- `test_index_hierarchy_budget_exceed_counts_work_but_rejects_batch`: 25 reads versus limit 24, 12 versus a configured 11, and 1 versus zero. Actual counts are retained, returned bridge evidence is not merged, source support is not promoted, the original evidence survives and technical routing blocks further recovery.
- `test_failed_index_batch_still_counts_completed_hierarchy_reads`: 12 completed reads remain visible when retrieval reports a technical failure.

## Observed regression

Dedicated interpreter: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python`.

```text
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -q tests/test_evidence_gap_recovery.py tests/test_evidence_chains.py tests/test_question_requirements.py tests/test_kohaku_production.py tests/test_table_geometry.py tests/test_table_structure_gate.py
157 passed in 22.33s

/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -rs
665 collected; 659 passed, 6 skipped, 3 warnings in 25.94s
```

No failures. The six optional PaperQA/litellm skips and three existing Score.py pandas warnings are unchanged. Collection and passes each increased by six from 659/653/6/0. New tests read the saved JSON receipt or use injected offline adapters; they do not call providers, download assets or write protected artifacts.

STEP 03 remains **PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING**. The authentic recovery experiment still has an unresolved categorical fact; accounting correctness does not supply semantic support.
