# Step 03 gap eligibility and routing

`EvidenceGapRecoveryController.decide` in [evidence_gap_recovery.py](../../../../wattbot/evidence_gap_recovery.py) makes decisions per requirement and derives an overall route from those rows. It consumes the typed Step 1 `QuestionRequirementContract`, Step 2 `EvidenceCoverageDiagnostics`, and source-validated `KohakuEvidence`. It does not treat Step 2's global route as sufficient evidence that every requirement has the same state.

## Assessment and processing are separate

| Step 2 state | Step 3 behavior |
| --- | --- |
| `SUPPORTED` | `NO_RECOVERY_NEEDED` for that requirement. Existing verification remains authoritative. |
| `CANDIDATE` / `UNASSESSED` with exact endpoints and a concrete missing source role | Inspect the actual anchors and endpoint availability. A missing bridge may be recoverable; a complete passage that needs semantic interpretation remains pending. |
| `UNRESOLVED` with `NOT_IN_SUPPLIED_PACKETS` and a safe exact-identity query | `RECOVERABLE_EVIDENCE_GAP`. |
| Relevant source text is present, but relation, unit, scope, or identity remains semantically unclear | `SEMANTIC_INTERPRETATION_PENDING`; no automatic search. |
| `CONTRADICTED` or contradictory anchors | `CONTRADICTORY_EVIDENCE`; preserve both sides and do not search to bury the conflict. |
| `EXTRACTION_FAILED`, `SOURCE_ANCHOR_INVALID`, `ASSESSMENT_TIMEOUT`, `SERIALIZATION_FAILED`, `CONTEXT_TRUNCATED`, `INVALID_REQUIREMENTS`, `REQUIREMENTS_UNAVAILABLE`, or `ASSESSMENT_FAILED` | `TECHNICAL_FAILURE`; no recovery query. |
| Recovery retrieval/local execution fails, times out, or exceeds a bound | Keep Step 2 coverage intact, report the Step 3 execution status, close further automatic retrieval, and do not describe the technical failure as evidence insufficiency. |

`MODEL_UNAVAILABLE` is not treated as a global evidence-gap signal. The controller still inspects each requirement. This permits an independent, concretely missing bridge to be searched while a different complete passage remains semantically pending. Tests cover that mixed case. An ambiguous endpoint identity blocks queries that depend on that identity.

## Dependency and source-role routing

The controller walks Step 1 dependencies before targeting dependent facts or quantities. An unresolved prerequisite keeps its dependent requirement from generating a second, duplicate query. A source-role requirement delegates to its linked fact/relation requirements; it does not create an abstract duplicate search when a linked requirement is pending or already being recovered. When all linked rows are supported, the source role is complete for recovery purposes.

For a directed relation, both endpoints must be `exact_mention` identities. A complete candidate passage with both endpoints already present but no reviewed directional assertion is semantic-pending. If endpoints occur in separate packets or a specific endpoint/bridge source role is absent from retained packets, a bounded relation query is eligible. Same document, page, section, or number never joins endpoints.

## Gap origin and known limitation

Origins distinguish `NOT_IN_RETAINED_PACKETS`, `DROPPED_AFTER_RETRIEVAL`, local hierarchy/page context gaps, semantic-pending evidence, unknown availability, technical failure, contradiction, and no gap. `DROPPED_AFTER_RETRIEVAL` is used only when an explicit observation identifies the requirement and validates the dropped node. The existing native diagnostic trace records node identities and hashes but does not bind every dropped node to a Step 1 requirement. Without such a binding, the controller reports absence from retained packets; it does **not** claim that the passage was never retrieved. This limitation remains open.

The actual q243 Step 2 receipt remains `SEMANTIC_INTERPRETATION_PENDING` with unresolved benchmark/model identity. The saved-evidence gate fixture in [q243_semantic_pending_gate.json](./test_receipts/q243_semantic_pending_gate.json) produces zero recovery queries. It is not a fresh q243 retrieval or answer run.
