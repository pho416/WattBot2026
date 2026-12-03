# Step 04 consumer interface and readiness

Step 04 should consume the real typed structures already emitted by the canonical Step 3 path; it should not rebuild an alternate evidence schema.

## Inputs and outputs

Input:

- `Question`
- the exact Step 1 `QuestionRequirementContract`
- initial canonical `Sequence[KohakuEvidence]`
- Step 2 `EvidenceCoverageDiagnostics`
- Step 3 `EvidenceGapRecoveryReport` from `KohakuWattBot.recover_evidence_gaps`

The report preserves:

- `initial_evidence_ids` and `recovered_evidence_ids` separately;
- the actual recovered `KohakuEvidence` packets;
- initial/final Step 2 coverage and source anchors;
- per-requirement decisions, routes, missing links, candidate/support/contradiction IDs, and rationale;
- query IDs/text/target constraints, round, source and query provenance;
- index operations, local page/hierarchy lookups, physical request count and count completeness;
- rejected/duplicate nodes, characters, source-coverage progress, semantic-resolution progress;
- execution status, semantic runtime status, and stop reason.

The present source-bound proof path still receives the original native answer evidence. Step 3's recovered context is diagnostic/runtime output only and is not sent to the proof model. Step 04 must explicitly decide how validated `EvidenceChains` are serialized into proof inputs under a new independent opt-in flag. It must preserve all original source anchors and verifier checks and must not turn semantic-pending or technical-failure rows into support.

## Status interpretation

- `SUPPORTED` relation/fact/table/numeric rows carry exact source anchors and Step 2 assessment provenance.
- `CANDIDATE` rows identify source material that has not established the requested relation.
- `CONTRADICTED` rows preserve contradictory anchors; Step 3 does not choose one.
- `UNRESOLVED` rows retain their missing links and absent-source diagnostics.
- `UNASSESSED` rows and non-`SUCCESS` processing statuses remain separate technical/contract failures.
- Semantic model inference remains pending; only reviewed explicit assertions are deterministic support.

## Readiness

The typed bounded recovery interface and local source-page path are regression-tested. Step 04 can consume the report shape for design/testing. Full Step 03 acceptance remains partial because a real pinned-index retrieval and source-backed bridge improvement could not run without the unavailable `kohakuvault` package. Do not claim source-retrieval accuracy or fresh answer accuracy based on the fixture bridge or q222 page context.
