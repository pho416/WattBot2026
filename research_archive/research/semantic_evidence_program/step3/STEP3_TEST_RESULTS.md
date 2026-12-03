# STEP 03 test and validation results

## Latest result — minimal hierarchy accounting correction

The controller's index branch now accumulates typed hierarchy reads before status handling and rejects a cumulative hierarchy-budget excess before merge. The adapter and semantic evaluator are unchanged. Six new deterministic cases cover the actual saved adapter receipt shape (12 reads), exact-limit acceptance (24), excessive reads (25/24, 12/11, 1/0), and accounting on a failed batch. New tests have no network or protected-file writes. See [HIERARCHY_ACCOUNTING_CORRECTION.md](./HIERARCHY_ACCOUNTING_CORRECTION.md).

The same dedicated-interpreter focused command shown below was rerun: **157 passed, 0 failed, 0 skipped in 22.33s**. The same full safe-suite command was rerun: **665 collected / 659 passed / 0 failed / 6 skipped in 25.94s**, with the same three pandas warnings. This supersedes the earlier results below as the latest regression. The count increased by six from the previous 659/653/6/0 baseline; no tests were removed or weakened. Machine receipt: [hierarchy_accounting_correction.json](./test_receipts/hierarchy_accounting_correction.json).

No real retrieval or inference was rerun for this correction. The earlier authentic recovery result remains UNRESOLVED → UNRESOLVED, and STEP 03 remains PARTIAL. Earlier sections below are historical observations from their named runs.

## Environment

All pytest commands used `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python` (Python 3.11.18, pytest 9.2.0). KohakuVault 1.1.0 and its missing pinned source dependencies are now available; see [DEPENDENCY_RESOLUTION_AUDIT.md](./DEPENDENCY_RESOLUTION_AUDIT.md). CPU-only Torch was sufficient for this offline suite and cached CPU Jina retrieval.

## Focused regression

Command:

```text
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -q tests/test_evidence_gap_recovery.py tests/test_evidence_chains.py tests/test_question_requirements.py tests/test_kohaku_production.py tests/test_table_geometry.py tests/test_table_structure_gate.py
```

Observed result: **151 passed, 0 failed, 0 skipped** in 21.84 seconds.

This run includes the recovery `_progress` regression controls: a new wrong-benchmark or wrong-model candidate anchor is recorded as candidate context but does not count as source-coverage progress, does not count as semantic resolution, and stops with `NO_COVERAGE_PROGRESS`. The matched explicit bridge case counts source and semantic progress. A mixed case with one independently missing relation and another `MODEL_UNAVAILABLE` relation queries only the independently missing relation. When relation passages are already present but semantically pending, retrieval remains at zero.

## Complete safe offline suite

Before running pytest, test code was inspected for external transport and writes. Provider-facing modules are tested with synthetic credentials, injected/stubbed transports and temporary directories; optional PaperQA tests skip at import. No paid/provider request, model download, index rebuild or protected-label access was made by pytest.

Command:

```text
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -rs
```

Observed result: **659 collected / 653 passed / 0 failed / 6 skipped** in 26.44 seconds. There were 3 existing `Pandas4Warning` notices from `Score.py:501` about `DataFrame.join` suffix arguments. Skips: 2 optional `litellm` integrations in `test_paperqa_agent.py`; 4 optional `paperqa` integrations in `test_paperqa_sources.py`.

Against the reported Step 02 baseline (628 collected / 622 passed / 6 skipped / 0 failed), collection increased by 31, passes increased by 31, skips were unchanged, and failures remained zero. The new STEP 03 test module contains parameterized cases, so its number of collected cases is not its number of test functions.

Machine-readable final test result: [offline_test_results_dependency_resolved.json](./test_receipts/offline_test_results_dependency_resolved.json). Earlier receipts are retained and are not represented as this run.

## Real pinned-index evidence

The actual retrieval-only adapter completed one-query batches with 1 dense operation each, 0 provider calls and bounded outputs. A two-query batch ran two dense searches but was rejected because parent expansion returned 24 nodes / 52,432 characters, above the 48,000-character new-evidence cap; no text was truncated or assessed. The index hash remained unchanged.

The real `U-net LIDC` result contained a source passage that supports the typed `U-net uses_dataset LIDC` relation and a separate DRIVE passage. Reassembly of the exact retrieved native nodes supported the LIDC relation with a source anchor; the DRIVE-only counterfactual remained `UNRESOLVED`. This checks native retrieval, source provenance, deterministic explicit support and a wrong-dataset control. It does **not** constitute a recovery before/after experiment because retrieval itself returned the supporting bridge.

Receipts: [real_kohaku_relation_queries.json](./test_receipts/real_kohaku_relation_queries.json), [real_kohaku_saved_node_assembly.json](./test_receipts/real_kohaku_saved_node_assembly.json), and [real_kohaku_seed_retrieval.json](./test_receipts/real_kohaku_seed_retrieval.json). The prior missing-package failure remains available as historical [pinned_index_blocker.json](./test_receipts/pinned_index_blocker.json).

## Limits

### Final one-case real recovery experiment

After the recorded regression, the [final experiment](./FINAL_MISSING_SOURCE_EXPERIMENT.md) used one authentic complete saved initial batch and the real controller. One generated query ran one native dense search, added 9 validated nodes without dropping the original 12, and stopped at NO_COVERAGE_PROGRESS. The typed categorical fact stayed UNRESOLVED; no source/semantic support improvement was claimed. The wrong-model counterfactual remained unsupported. A hierarchy accounting discrepancy (adapter 12 reads, controller aggregate 0) is explicitly recorded. No production code or test changes were made, and the experiment failed the positive recovery gate, so the conditional success-triggered regression rerun was not performed. The 659 / 653 / 6 / 0 result and 151 focused passes above remain the latest actual results, not newly executed tests.

The suite establishes bounded controller behavior, source hash/provenance validation, deterministic explicit relation support, feature isolation and backward compatibility. It does not establish a real index-retrieved missing-bridge improvement, general semantic inference, q243 repair, or fresh answer accuracy. No live model was invoked.
