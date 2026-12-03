# Step 02 — Source-Grounded Evidence Chains

## Scope and status

This step adds a bounded evidence-chain diagnostic to the existing KohakuWattBot path. It consumes the Step 1 `QuestionRequirementContract` and evidence from the existing Kohaku retrieval run. It does not alter retrieval, proof prompts, the source-bound verifier, answer selection, or abstention. The semantic model runtime remains pending.

## Existing retrieval and hierarchy path

The canonical path remains:

1. `KohakuWattBot.answer` invokes `kohaku_live.pipeline` and `kohaku_live.answer`.
2. The WattBot adapter configures the existing `RAGPipeline` with `top_k=16`, three planner queries, retrieval deduplication, frequency reranking, `parent_depth=1`, `child_depth=0`, `snippet_dedup="none"`, and no BM25 append.
3. Upstream `RAGPipeline.retrieve` calls `matches_to_snippets` after retrieval/reranking. Expansion uses the configured hierarchy depths and dedup mode; it is not replaced or widened here.
4. `kohaku_live.answer` returns the selected snippets as `{doc_id, node_id, text, page, metadata}`. Step 2 consumes that exact pre-proof evidence list.
5. `canonical_kohaku_evidence` binds each snippet to the loaded corpus document SHA-256 and converts it to the existing WattBot `EvidencePacket` contract. It removes only repeated identical node IDs; distinct nodes with identical text remain distinct.
6. `EvidenceChainAssembler.assemble` produces per-requirement source anchors, chains, coverage, and Step 3 routing diagnostics.

Relevant implementation sources:

- WattBot: `wattbot/kohaku_production.py` (`KohakuWattBot.answer`, `assemble_semantic_evidence`, `refine_native`).
- WattBot: `wattbot/kohaku_live.py` (`pipeline`, `answer`).
- Existing proof packet converter: `wattbot/scientific.py` (`native_packets`). It is left unchanged; its legacy text fingerprint dedup remains separate from Step 2's node-identity conversion.
- KohakuRAG, Apache-2.0, commit `f3d27c8d24616b75508795766355632640979e5b`, remote `https://github.com/Kohaku-Lab/KohakuRAG.git`: `src/kohakurag/pipeline.py` (`RAGPipeline.retrieve`, `run_qa`), `src/kohakurag/datastore.py` (`matches_to_snippets`, hierarchical context lookup).

The upstream pipeline expands before snippet deduplication. The canonical WattBot configuration intentionally uses `snippet_dedup="none"`; any repeated expansion nodes therefore reach the native evidence record. Step 2 collapses repeated copies of the same node ID only. It never merges distinct nodes by text, document, page, or section. The positive saved-source receipt demonstrates this with two node IDs preserving two auditable anchors.

## Provenance and hierarchy contract

`KohakuEvidence` wraps the existing `EvidencePacket`; it does not create a competing citation format. Each accepted packet must have a nonempty source/document/node identity, positive page, 64-character SHA-256 that matches the loaded corpus manifest, exact source text, valid source spans, and `source_identity_verified=True`. A mismatch produces a technical failure and cannot support an edge.

Each `SourceAnchor` retains the EvidencePacket ID, document ID, SHA-256, page, original Kohaku node ID, source kind, exact quote, packet-text character offsets, coordinate-space label, section path, bounding boxes, supplied hierarchy fields, role, and table context where available. `SourceHierarchy` retains only metadata actually supplied: document, section, paragraph, sentence index, parent/child IDs, and paragraph character bounds. The code does not synthesize absent hierarchy, sentence boundaries, source offsets, table headers, or footnotes.

Tables can support a numerical requirement only when the packet carries a faithful grid, an identity column, exact row/header/cell spans, and a compatible unit. The anchor carries row identity, every column header, the value cell, caption, footnotes, and original spans. Missing or inconsistent structure remains candidate/unresolved. Co-location on a page, section, parent, or document never establishes scientific entailment.

The current native evidence contract usually preserves text node boundaries and section/paragraph/sentence metadata. It does not guarantee parent-child IDs, absolute PDF character coordinates, faithful table cells, captions, or footnote associations. Those fields are preserved when genuinely present; otherwise the receipt makes the gap visible. No source context is retrieved or expanded by this step.

## Requirement and support contracts

The assembler accepts `Question + QuestionRequirementContract + Sequence[KohakuEvidence]`. It emits `EvidenceCoverageDiagnostics`, `RequirementEvidence`, `EvidenceChain`, and `SourceAnchor` objects. Fact slots remain distinct from directed relation slots. Numeric operands, required units/dimensions, table row/column requirements, comparisons, operations, scopes, source roles, dependencies, alternative anchors, and missing links remain attached to their requirement IDs.

Evidence assessment and execution outcome are separate dimensions:

| Evidence assessment | Meaning |
| --- | --- |
| `UNASSESSED` | Requirements or evidence could not be validly assessed. |
| `CANDIDATE` | Relevant source context exists but relation/role binding is not established. |
| `SUPPORTED` | A reviewed explicit source assertion or validated injected semantic judgment has exact anchors. |
| `CONTRADICTED` | Anchored source text explicitly contradicts the requested relation. |
| `UNRESOLVED` | Evidence is absent, conflicting, or insufficiently bound. |

The independent processing outcomes include `SUCCESS`, `MODEL_UNAVAILABLE`, `EXTRACTION_FAILED`, `SOURCE_ANCHOR_INVALID`, `ASSESSMENT_TIMEOUT`, `SERIALIZATION_FAILED`, `CONTEXT_TRUNCATED`, `INVALID_REQUIREMENTS`, `REQUIREMENTS_UNAVAILABLE`, and `ASSESSMENT_FAILED`. Technical outcomes route to `TECHNICAL_FAILURE`; they do not become evidence gaps.

The support-state lattice is `candidate`, `explicit_textual_support`, `verified_grounded_derivation`, `unresolved`, and `contradicted`. A chain reaches `verified_grounded_derivation` only when every dependency/operand is independently supported and each bridge entity has exact identity. The chain does not calculate answers. A matching value, same-page co-occurrence, or shared document ID cannot promote a relation.

Deterministic support is intentionally narrow. The relation evaluator accepts only reviewed predicate frames with exact endpoint mentions and directional syntax within a short single clause. Active voice must follow subject → predicate → object; passive voice is accepted only in the inverse surface order for the same directed relation. Negated assertions are retained as contradictions, and support plus contradiction stays unresolved. Numeric support requires exact entity and measure mentions, a source number, a source-adjacent compatible unit, and a predicate frame. Table support requires exact row, column, value, and offsets. Unknown predicates, paraphrases, ambiguous identities, and cross-passage relation assertions do not receive deterministic support.

For those cases, `SemanticRelationAssessor` is an injected, constrained interface. The response must preserve requirement ID and direction, cite supplied evidence IDs, and return exact quote offsets whose source text contains both relation endpoints. Invalid IDs, quotes, directions, or schema produce technical errors. There is no default model client, hidden request, or paid call.

## Bounds, deduplication, and failure behavior

- Maximum 256 packets and 240,000 total evidence characters per assembly; over-limit input is not truncated or assessed.
- Semantic assessor input is capped at 96,000 serialized bytes; source text is never cut to fit.
- Diagnostics are capped at 256,000 serialized bytes. If serialization would exceed that cap, all assessments are invalidated to `UNASSESSED` with `CONTEXT_TRUNCATED`; no partial quote or support claim is emitted.
- Each requirement retains at most 48 anchors per anchor class. Alternative/contradictory evidence is retained separately from support.
- Invalid source identity, malformed native evidence, timeout, model absence, or serialization failure is surfaced by its own processing status. Technical failures never request Step 3 recovery.

The feature flag `semantic_evidence_chains_enabled` is separate from `evidence_ordering` and `question_requirement_planning`, and remains false in baseline, control, and candidate profiles. If enabled without a valid Step 1 contract, canonical output receives an explicit `UNASSESSED / REQUIREMENTS_UNAVAILABLE` receipt. That receipt does not alter the normal answer or trigger abstention.

## Executed evidence receipts

- `test_receipts/saved_kohaku_explicit_relation.json` runs the actual `KohakuWattBot.assemble_semantic_evidence` method on saved native evidence from an existing permitted q243 run, using `Corpus.load` for source-hash validation. A question-only schema fixture (not an inference result) asks whether the example model uses GPUs. The explicit source assertion is supported by two node anchors from `luccioni2023`, page 5, retaining exact quotes and the original source SHA-256. No answer label or citation was supplied to the requirement fixture.
- `test_receipts/q243_saved_native_evidence_chain.json` runs the original q243 question against the saved 54-node native evidence list. Exact model identity remains an alias candidate and the benchmark→model bridge is unresolved; the assembler does not infer the named analyzed model. The resulting route is `SEMANTIC_INTERPRETATION_PENDING`, so Step 3 must resolve the requirement before evidence recovery. This saved native snapshot does not establish that a fresh q243 proof request or a live model response is fixed.
- `tests/test_evidence_chains.py::test_canonical_kohaku_runtime_runs_step2_only_when_enabled_and_keeps_result` uses the canonical runtime interface with a real-shaped native record, exercises `canonical_kohaku_evidence`, `native_packets`, `scientific.refine`, and the existing `evaluate_proof` verifier with an injected offline response. OFF and ON produce identical proof request content, verifier result, answer, and citations; ON adds only diagnostics. Missing requirements under ON remain non-authoritative and do not force abstention.

The saved-source positive receipt verifies explicit textual support for that source statement only. It is not semantic model inference and does not establish fresh q243 accuracy.
