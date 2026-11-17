# GitHub checkpoint push manifest

## Verified destination and ancestry

Local repository is /mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026 on gpu154-4029GPTRT2. Local main and remote default main were verified at fc986c19a2c3853b58e331f41a86af065518977c. GitHub owner pho416, PRIVATE visibility and push/admin permissions were verified through the API.

Preferred target is main by normal non-force fast-forward. If remote ancestry changes, a dedicated repro/step05-checkpoint-20261118 branch requires a fresh exact manifest review. Unrelated histories will remain separate. Ruleset API inspection returned HTTP 403 due repository plan restrictions. Real publication must be verified.

Git author configuration was absent. Command-scoped metadata uses verified GitHub login pho416 and public noreply identity 187207682+pho416@users.noreply.github.com. Existing Git configuration is preserved.

## Exact scope and size

FILE_ALLOWLIST.json is the authoritative exact-path staging input. ARTIFACTS_MANIFEST.json records payload hashes. Initial selected payload is 211 files and 2281431 bytes, followed by repro metadata and two MIT helper bundles. Anticipated total remains below 5 MiB. The final tree audit records exact sizes before commit. Every selected individual file is below 2 MiB.

All current 74 wattbot Python files and 49 test/helper Python files are selected byte-exactly, including current Step 04 and Step 05 corrections. No scientific source or current test received packaging edits.

## New reproduction files

The repro directory contains environment records, portable candidate specifications, WSL2 instructions, source/data/upstream manifests, research inclusion index, explicit allowlist, verification scripts and packaging/audit receipts. Final allowlisting enumerates every new path individually.

## Exclusions and licenses

Exclude credential files, protected labels, submission.csv, original PDFs, parse/index artifacts, weights/caches, giant/redundant logs, full upstream checkouts and GPU154 output-directory symlinks. Source-bearing receipts remain external where redistribution authorization is unverified. Original session snapshots and temporary pytest directories are excluded.

Inherited Score.py and legacy source/tests remain from the already-published parent without edits. Existing THIRD_PARTY_NOTICES.md and original bundled MIT licenses retain attribution. Only two verified hash-pinned MIT helper files are newly bundled. Other upstreams receive restoration records.

The independent E:\GPU154_Export backup received no task actions. The checkpoint supplies current Step 05 code.

## Audit and scientific status

Selected candidate contents and 33 reachable parent blobs were scanned for recognizable provider/GitHub tokens, private-key blocks and authenticated URLs, with zero findings. Complete staged content and final tree will receive the same scan. Explicit paths exclude protected data. Automated/manual scope review cannot prove the absence of every possible secret encoding.

Step 03 remains PARTIAL, Step 04 retains its historical offline PASS, Step 05 remains BLOCKED_BY_NFS_IO, and Step 06 remains NOT STARTED. Packaging smoke is distinct from research acceptance.

## Commit and verification

Use an independent temporary index based on the verified parent. Preserve raw file bytes and inherited preexisting deletions. Inspect the full staged diff and tree. Create the checkpoint through commit-tree and retain local HEAD/index/worktree.

Push the new commit to the reviewed remote ref without force. Confirm the remote SHA equals the created SHA and inspect the GitHub tree for source, tests, configurations, Step 04/05 reports and repro. Record the commit/URL in the publication result. Dry-run success alone is insufficient.

Administrative inventories are bound by the Git tree instead of hashing themselves recursively. A local post-publication receipt can identify the final commit.


## Paths already preserved in parent HEAD

- .gitignore
- PHASE1.md
- PHASE2_PLAN.md
- README.md
- Score.py
- download_corpus.py
- pyproject.toml
- requirements-baseline.txt
- requirements-phase2.txt
- tests/test_indexing.py
- tests/test_metrics.py
- tests/test_parsing.py
- tests/test_phase2.py
- wattbot/__init__.py
- wattbot/__main__.py
- wattbot/audit.py
- wattbot/chunking.py
- wattbot/cli.py
- wattbot/common.py
- wattbot/dense.py
- wattbot/diagnostics.py
- wattbot/evaluation.py
- wattbot/fusion.py
- wattbot/indexing.py
- wattbot/neural_assets.py
- wattbot/neural_backend.py
- wattbot/neural_context.py
- wattbot/neural_retrieval.py
- wattbot/parsing.py
- wattbot/phase2.py
- wattbot/phase2_resources.py
- wattbot/reranking.py
- wattbot/retrieval.py

## Tracked modifications selected

- README.md
- pyproject.toml
- tests/test_indexing.py
- tests/test_parsing.py
- wattbot/__init__.py
- wattbot/__main__.py
- wattbot/chunking.py
- wattbot/cli.py
- wattbot/common.py
- wattbot/dense.py
- wattbot/evaluation.py
- wattbot/fusion.py
- wattbot/indexing.py
- wattbot/neural_assets.py
- wattbot/neural_backend.py
- wattbot/neural_context.py
- wattbot/parsing.py
- wattbot/reranking.py
- wattbot/retrieval.py

## Untracked implementation/test/config/document paths selected

- EVALUATION_SUMMARY.md
- IMPLEMENTATION_GAP_MATRIX.md
- PIPELINE_ROOT_CAUSE.md
- REPAIR_CHANGELOG.md
- THIRD_PARTY_NOTICES.md
- WATTBOT_CODEX_MISSION.md
- configs/inference/README.md
- configs/inference/baseline.json
- configs/inference/candidate.json
- configs/inference/control.json
- configs/inference/semantic_step4.json
- references/upstream/README.md
- requirements.txt
- tests/fixtures/paperqa_fidelity.json
- tests/step5_cases.py
- tests/test_acceptance.py
- tests/test_answer_serialization.py
- tests/test_api_budget.py
- tests/test_campaign_amendments.py
- tests/test_campaign_budget.py
- tests/test_canonical_inference.py
- tests/test_common.py
- tests/test_core.py
- tests/test_diagnostic_trace.py
- tests/test_evidence_chains.py
- tests/test_evidence_gap_recovery.py
- tests/test_evidence_ordering.py
- tests/test_evidence_selection.py
- tests/test_evidence_wiring.py
- tests/test_kohaku_production.py
- tests/test_llm_io.py
- tests/test_migration.py
- tests/test_modelapi.py
- tests/test_modelapi_budget.py
- tests/test_modelapi_prepaid.py
- tests/test_openrouter_resume.py
- tests/test_operand_followup.py
- tests/test_operand_verification.py
- tests/test_paired_pilot_scope.py
- tests/test_paperqa_agent.py
- tests/test_paperqa_sources.py
- tests/test_pdf_tables.py
- tests/test_production_environment.py
- tests/test_q145_recovery.py
- tests/test_question_page_recovery.py
- tests/test_question_requirements.py
- tests/test_retrieval.py
- tests/test_runner.py
- tests/test_scientific.py
- tests/test_scientific_policy.py
- tests/test_scientific_run.py
- tests/test_scope_selection.py
- tests/test_semantic_proof_integration.py
- tests/test_semantic_proof_integration_hardening.py
- tests/test_source_selection.py
- tests/test_status_report.py
- tests/test_step5_adversarial.py
- tests/test_step5_operations.py
- tests/test_submission.py
- tests/test_table_geometry.py
- tests/test_table_structure_gate.py
- wattbot/answer_serialization.py
- wattbot/api_budget.py
- wattbot/backbone_live.py
- wattbot/backbone_protocol.py
- wattbot/benchmark.py
- wattbot/campaign_authorization.py
- wattbot/contracts.py
- wattbot/corpus.py
- wattbot/diagnostic_trace.py
- wattbot/download.py
- wattbot/evidence_chains.py
- wattbot/evidence_gap_recovery.py
- wattbot/evidence_ordering.py
- wattbot/evidence_selection.py
- wattbot/extractive.py
- wattbot/generation.py
- wattbot/kohaku_live.py
- wattbot/kohaku_production.py
- wattbot/kohaku_recovery.py
- wattbot/kohaku_runtime.py
- wattbot/llm_io.py
- wattbot/modelapi.py
- wattbot/modelapi_budget.py
- wattbot/modelapi_prepaid.py
- wattbot/modelapi_submission.py
- wattbot/numeric.py
- wattbot/openrouter_resume.py
- wattbot/operand_verification.py
- wattbot/paperqa_agent.py
- wattbot/paperqa_fidelity.py
- wattbot/paperqa_runtime.py
- wattbot/paperqa_sources.py
- wattbot/pdf_tables.py
- wattbot/pipeline.py
- wattbot/planning.py
- wattbot/production_run.py
- wattbot/prompts.py
- wattbot/q145_recovery.py
- wattbot/question_requirements.py
- wattbot/resources.py
- wattbot/run_budget.py
- wattbot/runner.py
- wattbot/scientific.py
- wattbot/scientific_policy.py
- wattbot/scientific_run.py
- wattbot/scope_selection.py
- wattbot/semantic_proof_integration.py
- wattbot/smoke.py
- wattbot/source_selection.py
- wattbot/sparse.py
- wattbot/status_report.py
- wattbot/storage.py
- wattbot/submission_budget.py
- wattbot/submission_csv.py
- wattbot/submission_run.py
- wattbot/table_geometry.py
- wattbot/transport.py
- wattbot/upstream_mechanisms.py
- wattbot/verification.py

## Ignored research paths selected explicitly

- outputs/research/semantic_evidence_program/STEP4_CONTEXT_INVENTORY.md
- outputs/research/semantic_evidence_program/step1/QUESTION_REQUIREMENT_CONTRACT.md
- outputs/research/semantic_evidence_program/step1/SEMANTIC_PLANNER_IMPLEMENTATION.md
- outputs/research/semantic_evidence_program/step1/STEP1_TEST_RESULTS.md
- outputs/research/semantic_evidence_program/step1/STEP2_INTERFACE_AND_READINESS.md
- outputs/research/semantic_evidence_program/step1/UPSTREAM_SOURCE_MANIFEST.md
- outputs/research/semantic_evidence_program/step1/VERIFIED_SOURCE_MECHANISMS.md
- outputs/research/semantic_evidence_program/step2/SOURCE_GROUNDED_CHAIN_DESIGN.md
- outputs/research/semantic_evidence_program/step2/STAGE_02_ACCEPTANCE.md
- outputs/research/semantic_evidence_program/step2/STEP2_TEST_RESULTS.md
- outputs/research/semantic_evidence_program/step2/test_receipts/q243_saved_native_evidence_chain.json
- outputs/research/semantic_evidence_program/step3/BOUNDED_RECOVERY_RUNTIME.md
- outputs/research/semantic_evidence_program/step3/CANONICAL_PAGE_RECOVERY_AUDIT.md
- outputs/research/semantic_evidence_program/step3/DEPENDENCY_RESOLUTION_AUDIT.md
- outputs/research/semantic_evidence_program/step3/FINAL_MISSING_SOURCE_EXPERIMENT.md
- outputs/research/semantic_evidence_program/step3/GAP_ELIGIBILITY_AND_ROUTING.md
- outputs/research/semantic_evidence_program/step3/HIERARCHY_ACCOUNTING_CORRECTION.md
- outputs/research/semantic_evidence_program/step3/PROVENANCE_AND_HIERARCHY_AUDIT.md
- outputs/research/semantic_evidence_program/step3/REAL_KOHAKURAG_RECOVERY_RECEIPT.md
- outputs/research/semantic_evidence_program/step3/RETRIEVAL_INTERFACE_AUDIT.md
- outputs/research/semantic_evidence_program/step3/SEMANTIC_RECOVERY_CORRECTNESS.md
- outputs/research/semantic_evidence_program/step3/SESSION_HANDOFF.md
- outputs/research/semantic_evidence_program/step3/STAGE_03_ACCEPTANCE.md
- outputs/research/semantic_evidence_program/step3/STEP3_TEST_RESULTS.md
- outputs/research/semantic_evidence_program/step3/STEP4_INTERFACE_AND_READINESS.md
- outputs/research/semantic_evidence_program/step3/TARGETED_QUERY_GENERATION.md
- outputs/research/semantic_evidence_program/step3/test_receipts/deterministic_bridge_fixture.json
- outputs/research/semantic_evidence_program/step3/test_receipts/hierarchy_accounting_correction.json
- outputs/research/semantic_evidence_program/step3/test_receipts/offline_test_results.json
- outputs/research/semantic_evidence_program/step3/test_receipts/offline_test_results_dependency_resolved.json
- outputs/research/semantic_evidence_program/step3/test_receipts/pinned_index_blocker.json
- outputs/research/semantic_evidence_program/step3/test_receipts/q243_semantic_pending_gate.json
- outputs/research/semantic_evidence_program/step3/test_receipts/real_kohaku_seed_retrieval.json
- outputs/research/semantic_evidence_program/step4/MACHINE_READABLE_FOUR_MODE_RECEIPT.json
- outputs/research/semantic_evidence_program/step4/PROOF_INTEGRATION_TRACE.md
- outputs/research/semantic_evidence_program/step4/SESSION_HANDOFF.md
- outputs/research/semantic_evidence_program/step4/SOURCE_BOUND_PROOF_INTEGRATION_AUDIT.md
- outputs/research/semantic_evidence_program/step4/STAGE_04_ACCEPTANCE.md
- outputs/research/semantic_evidence_program/step4/STEP4_GAP_MATRIX.md
- outputs/research/semantic_evidence_program/step4/STEP4_IMPLEMENTATION_AND_INTERFACE.md
- outputs/research/semantic_evidence_program/step4/STEP4_TEST_RESULTS.md
- outputs/research/semantic_evidence_program/step4/STEP5_INTERFACE_AND_READINESS.md
- outputs/research/semantic_evidence_program/step4/TRUST_IDENTITY_PLAN.md
- outputs/research/semantic_evidence_program/step4/test_receipts/current_artifact_validation.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_focused.txt
- outputs/research/semantic_evidence_program/step4/test_receipts/current_focused.xml
- outputs/research/semantic_evidence_program/step4/test_receipts/current_four_mode.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_full.txt
- outputs/research/semantic_evidence_program/step4/test_receipts/current_full.xml
- outputs/research/semantic_evidence_program/step4/test_receipts/current_off_invariance.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_recovered_verifier.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_regression_summary.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_session_changes.diff
- outputs/research/semantic_evidence_program/step4/test_receipts/current_shell_gate.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_source_identity.json
- outputs/research/semantic_evidence_program/step4/test_receipts/current_wrong_source_verifier.json
- outputs/research/semantic_evidence_program/step4/test_receipts/generate_current_receipts.py
- outputs/research/semantic_evidence_program/step4/test_receipts/offline_pytest_runner.py
- outputs/research/semantic_evidence_program/step5/ADVERSARIAL_VALIDATION.md
- outputs/research/semantic_evidence_program/step5/FULL_REGRESSION_RESULTS.md
- outputs/research/semantic_evidence_program/step5/OFFLINE_ABLATION_RESULTS.md
- outputs/research/semantic_evidence_program/step5/SEMANTIC_RELATION_VALIDATION.md
- outputs/research/semantic_evidence_program/step5/SESSION_HANDOFF.md
- outputs/research/semantic_evidence_program/step5/STAGE_05_ACCEPTANCE.md
- outputs/research/semantic_evidence_program/step5/STEP6_INTERFACE_AND_READINESS.md
- outputs/research/semantic_evidence_program/step5/test_receipts/adversarial.txt
- outputs/research/semantic_evidence_program/step5/test_receipts/adversarial.xml
- outputs/research/semantic_evidence_program/step5/test_receipts/discovery_tests.txt
- outputs/research/semantic_evidence_program/step5/test_receipts/execution_summary.json
- outputs/research/semantic_evidence_program/step5/test_receipts/import_probe.txt
- outputs/research/semantic_evidence_program/step5/test_receipts/offline_runner.py
- outputs/research/semantic_evidence_program/step5/test_receipts/scope_discovery.txt

## Preexisting deletions excluded from staging

- PHASE1.md
- PHASE2_PLAN.md
- download_corpus.py
- requirements-baseline.txt
- requirements-phase2.txt
- tests/test_metrics.py
- tests/test_phase2.py
- wattbot/audit.py
- wattbot/diagnostics.py
- wattbot/neural_retrieval.py
- wattbot/phase2.py
- wattbot/phase2_resources.py
