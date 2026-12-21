# Verified interface for a future Step 05

Step 04 offline integration is accepted on 2026-11-18. This document records the completed consumer boundary.

## Available interface

The existing canonical consumer accepts QuestionRequirementContract, typed initial KohakuEvidence, EvidenceCoverageDiagnostics and an optional typed EvidenceGapRecoveryReport. prepare_view returns a bounded, source-bound ProofNavigationView or an explicit skip reason. The canonical bot exposes a non-authoritative semantic_proof_integration receipt only when enabled.

The experimental flag remains isolated. Existing baseline, control and candidate configurations retain their starting state. A caller supplies any separately authorized question planner or semantic assessor through the existing injected interfaces. Model/provider authorization remains governed by the existing request and budget controls.

## Outstanding future evidence

- Step 01 general semantic planner runtime remains pending.
- General semantic relation assessment and live answer accuracy remain unmeasured.
- Step 03 remains PARTIAL because its genuine missing-source experiment retained unresolved semantic coverage.
- Supported table consumption follows the existing Step 02 typed coverage. Source-valid unresolved table/marker or scientific-scope cases retain their assessment states.
- Future changes should rerun the preserved OFF captures and shared canonical proof/verifier tests.

The accepted Step 04 artifacts are [STAGE_04_ACCEPTANCE.md](STAGE_04_ACCEPTANCE.md), [PROOF_INTEGRATION_TRACE.md](PROOF_INTEGRATION_TRACE.md) and [SESSION_HANDOFF.md](SESSION_HANDOFF.md). A future Step 05 implementation requires its own explicit instruction and acceptance scope.
