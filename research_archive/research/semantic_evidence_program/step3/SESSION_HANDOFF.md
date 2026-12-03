# STEP 03 session handoff — final state (2026-11-17)

## Latest correction — hierarchy operation accounting

The confirmed controller defect is corrected: its index branch now adds `RecoveryBatch.hierarchy_node_lookups` to the shared round counter before status handling, including on failures. A cumulative excess is rejected before evidence merge with `BUDGET_EXHAUSTED` / `HIERARCHY_NODE_LOOKUP_BUDGET_EXHAUSTED`; no subsequent recovery runs. Already-completed reads are recorded, not hidden or undone. The correction enforces a returned-batch acceptance/continuation limit, not a preemptive read cap within the adapter call.

Changed implementation: [evidence_gap_recovery.py](../../../../wattbot/evidence_gap_recovery.py), `EvidenceGapRecoveryController.run`. Six added collected tests in [test_evidence_gap_recovery.py](../../../../tests/test_evidence_gap_recovery.py) exercise the saved real adapter receipt shape, exact limit, three excessive-budget cases, and counting completed reads on a failed batch. No semantic evaluator, adapter, verifier or feature defaults changed. No real index retrieval, paid calls, downloads, installs or source/index edits were performed for this correction.

Latest observed regression supersedes the earlier entries below: **157 focused passes; 665 collected / 659 passed / 6 skipped / 0 failed**, with three existing pandas warnings. Commands and machine result are in [HIERARCHY_ACCOUNTING_CORRECTION.md](./HIERARCHY_ACCOUNTING_CORRECTION.md) and [hierarchy_accounting_correction.json](./test_receipts/hierarchy_accounting_correction.json). Historical experiment receipts retain the original observed 12-versus-0 discrepancy unchanged.

STEP 03 remains **PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING**. No new supported before/after transition was demonstrated, and none is inferred from this accounting fix. No further retrieval or STEP 04 work was performed.

## Latest bounded recovery experiment — supersedes earlier missing-baseline description

One genuine saved-initial-evidence experiment was executed after this handoff's original regression. All 12 saved nodes were validated against the native index and PDFs, with none deleted. The original synthetic question asks which dataset was used to train U-net; no dataset identity was supplied in the manual question-only contract. The complete initial batch contains no U-net mention. The existing controller generated `U-net training dataset`, executed one real native search, and retained 9 new source-validated nodes / 11,784 characters. Final set: 21 nodes / 22,102 characters. No further candidate/search was attempted.

Reassessment stayed UNRESOLVED → UNRESOLVED; progress counts are zero, and the controller stopped at NO_COVERAGE_PROGRESS. The retrieved training descriptions do not bind through the current literal generic fact-attribute matcher. The question also does not resolve the U-net study/instance. Do not call source retrieval a supported semantic transition. The wrong-model counterfactual is unsupported. The adapter reports 6 hierarchy calls / 12 nodes read, but controller aggregate reports 0; preserve this accounting limitation for a narrowly scoped future fix.

Status remains **PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING**. No production implementation, tests or flags were changed in this experiment. No successful tests were rerun; latest remains 659 collected / 653 passed / 6 skipped / 0 failed, with 151 focused passes. Full report: [FINAL_MISSING_SOURCE_EXPERIMENT.md](./FINAL_MISSING_SOURCE_EXPERIMENT.md). Executable script, before/after state, negative control and summary are saved in [final_missing_source_experiment/](./test_receipts/final_missing_source_experiment/). No paid calls, downloads, reindex, original PDF/index changes, protected-label access, commits or STEP 04 work occurred. Stop after STEP 03.

## Workspace and state

- Workspace: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026`
- Interpreter: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python`
- Branch: `main`
- The checkout contains extensive preexisting modifications, deletions, and untracked files from prior work. They were preserved. No reset, cleanup, commit, or push was performed.
- No pytest or retrieval process remained running at handoff.

## Dependency resolution

The user authorized `kohakuvault==1.1.0` only in the dedicated WattBot environment, after confirming the historical pin and API. Imports for `KVault`, `TextVault`, and `VectorKVault` pass. The environment was missing pinned-source runtime dependencies `openai` and `einops`; the historical runtime pins `openai==2.29.0`, its missing dependency closure, and `einops==0.8.2` were added after verifying they did not require replacing critical packages. `pip check` passes. See [DEPENDENCY_RESOLUTION_AUDIT.md](./DEPENDENCY_RESOLUTION_AUDIT.md).

Critical existing package versions checked after installation: NumPy 2.4.6, faiss-cpu 1.13.2, sentence-transformers 5.1.2, Transformers 4.57.6, Torch 2.9.1+cpu, and PyMuPDF 2.1. No model weights were downloaded.

## Retrieval and source validation

The pinned KohakuRAG retrieval-only adapter runs through `RAGPipeline.retrieve`, uses cached local Jina in offline mode, replaces the model-backed planner with validated typed queries, and writes only to a temporary copy of the read-only native index. No `run_qa`, model planner, proof call, or provider request occurs.

Actual retrieval receipts:

- [real_kohaku_single_query_probe.json](./test_receipts/real_kohaku_single_query_probe.json): one dense search; 12 nodes / 10,318 characters.
- [real_kohaku_relation_queries.json](./test_receipts/real_kohaku_relation_queries.json): targeted `U-net LIDC` search produced 11 source-validated nodes; query runs and returned nodes include both LIDC and DRIVE statements.
- [real_kohaku_saved_node_assembly.json](./test_receipts/real_kohaku_saved_node_assembly.json): reassembly from the real returned native nodes supports the LIDC relation with an exact source anchor; the DRIVE-only counterfactual remains unresolved for LIDC. Source SHA matches the corpus manifest and PDF.
- [real_kohaku_seed_retrieval.json](./test_receipts/real_kohaku_seed_retrieval.json): two queries ran two dense operations but returned 24 expanded nodes / 52,432 characters, exceeding the 48,000-character limit; the adapter rejected the batch without truncating or assessing it.

The native index SHA stayed `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`. The real source retrieval shows that the index and explicit source assembler work. It does **not** establish a missing-before / retrieved-after bridge transition because the successful targeted result already contained the bridge.

## `_progress` correction

Candidate anchors are now counted separately as candidate context; they do not count as source-coverage progress or semantic progress. Wrong benchmark/model candidate controls stop at `NO_COVERAGE_PROGRESS`. The mixed case allows a separately confirmed missing relation to be queried while retaining another requirement's `MODEL_UNAVAILABLE` semantic-pending state. Already-present but semantically pending evidence produces no automatic retrieval. See [evidence_gap_recovery.py](../../../../wattbot/evidence_gap_recovery.py) and [test_evidence_gap_recovery.py](../../../../tests/test_evidence_gap_recovery.py).

## Verified tests

- Focused command: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -q tests/test_evidence_gap_recovery.py tests/test_evidence_chains.py tests/test_question_requirements.py tests/test_kohaku_production.py tests/test_table_geometry.py tests/test_table_structure_gate.py`
- Result: **151 passed, 0 failed, 0 skipped**.
- Full safe suite command: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -rs`
- Result: **659 collected / 653 passed / 0 failed / 6 skipped**, 3 existing Score.py Pandas warnings. Two optional tests skip because `litellm` is missing; four optional PaperQA tests skip because `paperqa` is missing. The Step 02 report baseline was 628 / 622 / 6 / 0, so the current suite is +31 collected and passed. Machine receipt: [offline_test_results_dependency_resolved.json](./test_receipts/offline_test_results_dependency_resolved.json).

## Acceptance status and next gate

Overall status remains **PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING**. The dependency blocker is cleared and real retrieval is operational, but full STEP 03 acceptance requires a real pinned-index recovery case with an evidenced initial source gap, targeted retrieval of that missing bridge, valid provenance, increased before/after EvidenceChain coverage, and a matched wrong-identity/baseline control. Do not infer recovery progress from a retrieval result that already contains the bridge. Semantic model inference also remains pending. Do not begin STEP 04 without a new user instruction.

Final reports: [RETRIEVAL_INTERFACE_AUDIT.md](./RETRIEVAL_INTERFACE_AUDIT.md), [REAL_KOHAKURAG_RECOVERY_RECEIPT.md](./REAL_KOHAKURAG_RECOVERY_RECEIPT.md), [STEP3_TEST_RESULTS.md](./STEP3_TEST_RESULTS.md), and [STAGE_03_ACCEPTANCE.md](./STAGE_03_ACCEPTANCE.md).
