# Step 04 implementation and interface

Current offline acceptance on 2026-11-18 is `STEP 04 PASS — OFFLINE SOURCE-BOUND PROOF INTEGRATION VERIFIED; LIVE ACCURACY UNMEASURED`.

## Existing implementation recovered

The independent strict Boolean flag, controlled semantic_step4 profile, typed recovery retention, prepare_view consumer, bounded additive navigation and canonical answer/refine_native seam already existed. The historical focused count was 29. The historical full count was 688 passed and six skips. Those counts are preserved below as historical observations.

## Repairs completed in this session

- [semantic_proof_integration.py](../../../../wattbot/semantic_proof_integration.py) adds packet_binding and group digests to ProofNavigationView. prepare_view checks nested types, complete requirement membership, Step 02 dependency/edge reconstruction, table-context bindings, actual recovery character totals, operation bounds and round provenance. _reconcile checks immutable bindings, actual packet uniqueness, spans, available metadata and verifier-native line coordinates. append_navigation checks the prepared group digest on each attempt.
- [kohaku_production.py](../../../../wattbot/kohaku_production.py) updates refine_native. Each semantic prompt retains only recovered packets used by complete mapped groups, updates the shared actual packet list, and binds evaluator inputs to that prompt. The semantic evaluator checks packet digests before calling the existing evaluator. Diagnostic tracing now wraps the final composed prompt.
- [source_selection.py](../../../../wattbot/source_selection.py) updates plain_source_control to bypass replay attempts whose source packets were excluded during revalidation. The diagnostic returns through its existing later-attempt/native-control behavior.
- [evidence_chains.py](../../../../wattbot/evidence_chains.py) updates _predicate_assertions to retain modal wording such as “might have” as candidate context. The new canonical adversarial test demonstrated false explicit support in that case.
- [test_semantic_proof_integration.py](../../../../tests/test_semantic_proof_integration.py) extends injected fixtures and actual evaluator captures. [test_semantic_proof_integration_hardening.py](../../../../tests/test_semantic_proof_integration_hardening.py) adds 77 collected defensive cases.

## Flag and interface

semantic_proof_integration_enabled defaults to false and accepts a real Boolean. True requires controlled_experiment, source_bound_scientific, question_requirement_planning and semantic_evidence_chains_enabled. Step 03 recovery remains optional. Baseline, control, candidate and semantic_step4 configurations retain their starting hashes.

prepare_view accepts Question, QuestionRequirementContract, EvidenceCoverageDiagnostics, tuple[KohakuEvidence, ...] and optional EvidenceGapRecoveryReport. Its output is a ProofNavigationView or an explicit skip reason. The report remains typed internally in last_evidence_gap_recovery_report. The public recovery return remains report.as_dict().

answer resets current-question semantic state under _answer_lock. Missing contracts, unsupported graphs, technical processing outcomes and invalid recovery produce explicit diagnostics. Existing answer verification and serialization determine the returned answer.

## Actual data flow

canonical_run constructs SubmissionKohakuWattBot. Its inherited answer invokes KohakuWattBot.answer, optional question planning, kohaku_live.pipeline/answer, assess_semantic_evidence and optional recover_evidence_gaps. SubmissionKohakuWattBot.refine_native injects its proof completion adapter into KohakuWattBot.refine_native.

refine_native calls scientific.native_packets, prepares the optional view and shared packet list, and runs scientific.refine. The actual prompt composition is source_prompt, optional ordered_prompt, semantic navigation and final diagnostic tracing. scientific.refine invokes the existing completion and evaluator. The evaluator path is evaluate_source_bound, scientific.evaluate_proof/fact_value and optional verify_operand_bindings. answer then invokes serialize_answer. The existing checkpoint/export path follows in canonical_run.

scientific_run.run is a separate legacy runner. The canonical path above uses submission_run and the production bot.

## Preserved bounds

Navigation is bounded to 8192 UTF-8 bytes. The normalized full API request is bounded to 512000 bytes. Complete groups are admitted atomically. Existing limits remain two proof attempts, 24 recovered nodes, 48000 recovered characters, 256 total packets and 240000 total characters.

Snapshots contain digests of bounded proof packets and anchor groups. Corpus objects and model data retain their existing ownership. Current results are in [STEP4_TEST_RESULTS.md](STEP4_TEST_RESULTS.md) and [PROOF_INTEGRATION_TRACE.md](PROOF_INTEGRATION_TRACE.md).

## Preserved historical record from 2026-11-17

# Step 04 implementation and interface

**Status: PARTIAL offline acceptance.** The opt-in bridge is implemented and exercised through `KohakuWattBot.answer`, but the complete supplemental negative/table/live matrix is not established. No live inference was run.

## Changed code

- `wattbot/semantic_proof_integration.py`: frozen `ProofNavigationView`, typed contract/recovery checks, source-anchor reconciliation, deduplicated bounded JSON navigation, and dry full-request validation. It uses existing Step 1/2/3 evidence types; it does not define a new assessment or verifier.
- `wattbot/kohaku_production.py`: validates `semantic_proof_integration_enabled`; resets per-question Step 04 state inside `_answer_lock`; retains the controller's typed recovery report locally while returning the same `report.as_dict()` public Step 3 receipt; wraps the active proof builder after ordering and before diagnostics; passes admitted recovered packets to the same `scientific.refine` prompt/evaluator list; records a nonauthoritative ON-only receipt.
- `wattbot/submission_run.py`: accepts isolated `semantic_step4` profile, validates the new strict Boolean and dependencies, and adds the new policy key only when true. Historical OFF policy keys are left as before.
- `configs/inference/semantic_step4.json`: controlled, explicit Step 1/2/4 experiment; Step 3 remains optional and OFF. The original three profiles remain OFF and unchanged.
- `tests/test_semantic_proof_integration.py`: injected canonical proof routes, four-mode capture, typed recovery, real saved-node replay, rejection, budget, profile/policy, and constructor cases.

The Step 04 gate requires a controlled experiment, `source_bound_scientific`, `question_requirement_planning=true`, and `semantic_evidence_chains_enabled=true`. It does not select a planner or semantic model. With no question-only contract it skips navigation and invokes the legacy proof path. Step 3 is optional.

The public `answer()` result gains `semantic_proof_integration` only when the Step 04 flag is true. It is diagnostic and does not alter `serialize_answer`, source citations, fallback, or the existing proof verifier. OFF takes the historical prompt/packet route without a Step 04 request-affecting operation. The typed recovery report exists only on the bot for the current locked question; its dictionary return schema is preserved.

The navigation limit is 8,192 UTF-8 bytes, under the existing 512,000-byte serialized request cap. Each complete chain is considered in stable Step 2 order; source anchor identities are deduplicated in the navigation section. A full request cap failure drops all optional navigation. Proof attempts remain at two, and the Step 4 gate adds no native or provider calls.

See [the identity audit](SOURCE_BOUND_PROOF_INTEGRATION_AUDIT.md), [test results](STEP4_TEST_RESULTS.md), and [machine-readable four-mode requests](MACHINE_READABLE_FOUR_MODE_RECEIPT.json).
