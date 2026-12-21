# Stage 02 Acceptance

## Completion classification

**PASS — SOURCE-GROUNDED ASSEMBLY VERIFIED; MODEL SEMANTICS PENDING**

This classification covers source-faithful canonical packet conversion, a defensible subset of explicit relation/numeric/table support, the separate evidence/processing status contract, and the opt-in canonical integration. It does not claim that paraphrase or general multi-passage interpretation has a verified semantic model runtime.

## Acceptance matrix

| Claim | Status | Evidence / limit |
| --- | --- | --- |
| Step 1 handoff was verified | PASS | All six requested reports exist under `step1/` and were checked against code. `MASTER_SPEC.md` is absent; the explicit Step 2 requirements in the user request were used. Step 1 semantic model runtime remains pending. |
| KohakuRAG retrieval/index backbone remains in place | PASS | Canonical retrieval still uses the pinned KohakuRAG pipeline, frozen index, parent depth 1/child depth 0, and existing snippet dedup setting. No reindex or upstream mutation. Upstream checkout is Apache-2.0 at `f3d27c8d24616b75508795766355632640979e5b`. |
| Source, page, hierarchy, quote, table, and coordinate provenance are preserved when available | PASS | `canonical_kohaku_evidence` validates source hashes/pages and exact source text. `SourceHierarchy` and `SourceAnchor` preserve supplied fields only. Faithful table tests preserve identity/header/value/cell offsets. Missing metadata is explicitly reported; no hierarchy is invented. |
| Multiple directed requirement edges and bridge dependencies are assembled | PASS | Explicit two-document Benchmark X → Model A → parameter count test yields separate anchored edges and a grounded chain only when all dependencies and exact bridge identities pass. Cross-document operands and table rows have separate tests. |
| Unsupported joins and wrong direction are rejected | PASS | Wrong model/benchmark/study, same-number distractors, missing bridge, wrong units/headers, and reversed active relation do not become supported chains. A passive paraphrase is accepted only by a constrained fixture assessment and exact anchors. |
| Technical execution failures are separated from evidence assessment and Step 3 routing | PASS | Missing model, missing contract, extraction failure, invalid source anchors, timeout, invalid semantic response, and context/serialization saturation have distinct outcomes. Technical failures route to `TECHNICAL_FAILURE`; no recovery route is emitted. |
| Canonical feature flag is isolated and OFF by default | PASS | `semantic_evidence_chains_enabled` is independent of the planner and evidence ordering; baseline/control/candidate are false. OFF/ON canonical source-bound test produces identical proof request, proof verifier outcome, answer, and citations. ON without requirements produces `UNASSESSED / REQUIREMENTS_UNAVAILABLE`, without forcing abstention. |
| Real canonical evidence invocation yields source anchors | PASS | `test_receipts/saved_kohaku_explicit_relation.json` uses saved real Kohaku native evidence and the canonical assembler method. The explicit relation has exact source quotes, document/page, offsets, and source hash. This question-only schema fixture is not model inference. |
| q243 benchmark → analyzed model → parameter count is resolved | BLOCKED / PENDING | In `test_receipts/q243_saved_native_evidence_chain.json`, the model remains an alias candidate and both directed edges are `UNASSESSED`; no exact analyzed-model bridge is inferred. The Step 3 route is `SEMANTIC_INTERPRETATION_PENDING`, not evidence recovery. This is a saved-evidence diagnostic, not a fresh retrieval or live model test. |
| General semantic model inference is demonstrated | BLOCKED / PENDING | No suitable offline semantic runtime is configured. Fixture responses prove only adapter validation. No paid call or model download was made. |
| Full safe offline regression passes | PASS | 628 collected, 622 passed, 6 optional PaperQA skips, 0 failures; exact commands and skip reasons are in `STEP2_TEST_RESULTS.md`. |

## Evidence and processing status semantics

Evidence is reported as `UNASSESSED`, `CANDIDATE`, `SUPPORTED`, `CONTRADICTED`, or `UNRESOLVED`. Processing independently reports `SUCCESS`, `MODEL_UNAVAILABLE`, `EXTRACTION_FAILED`, `SOURCE_ANCHOR_INVALID`, `ASSESSMENT_TIMEOUT`, `SERIALIZATION_FAILED`, `CONTEXT_TRUNCATED`, `INVALID_REQUIREMENTS`, `REQUIREMENTS_UNAVAILABLE`, or `ASSESSMENT_FAILED`.

The future Step 3 routing contract is:

| Route | Step 3 meaning |
| --- | --- |
| `RECOVERABLE_EVIDENCE_GAP` | Processing succeeded, but required source context/links are absent or unresolved. |
| `SEMANTIC_INTERPRETATION_PENDING` | Question interpretation or source relation requires a semantic runtime/decision. |
| `CONTRADICTORY_EVIDENCE` | Anchored source support and contradiction coexist or an explicit contradiction exists. |
| `TECHNICAL_FAILURE` | Extraction, provenance, timeout, serialization, or context processing failed; do not trigger recovery. |
| `NO_RECOVERY_NEEDED` | All represented requirements have defensible support. |

This is an interface only. Step 3 retrieval/recovery is not implemented here. Step 3 must not treat `TECHNICAL_FAILURE` as a missing-evidence signal, and the Step 2 result remains non-authoritative to the current answer verifier.

## Error analysis limits

The fixture set observed zero false support across the explicit wrong-entity/study/benchmark/value/unit/table/direction controls. All direct positive cases intended for deterministic assessment remained supported, including an actual saved-source relation receipt. Paraphrased relations without a semantic assessor remain candidate/pending by design. This small hand-authored suite measures implementation invariants only; it is not a corpus-level error-rate estimate, and no false-abstention or fresh LLM accuracy claim is made.

## Next-step interface and readiness

Step 3 can consume:

```text
QuestionRequirementContract + Sequence[KohakuEvidence]
    -> EvidenceCoverageDiagnostics
    -> per-requirement support/candidate/contradiction anchors,
       missing_links, alternatives, and route_for_step3
```

Use `canonical_kohaku_evidence(native_record, loaded_corpus)` and `EvidenceChainAssembler.assemble(...)` as the tested source boundary. Recovery may be considered only for successful assessments routed as `RECOVERABLE_EVIDENCE_GAP`. Preserve original requirement IDs, document IDs, node IDs, source hashes, page/section/table coordinates, quote offsets, and contradictory alternatives. Semantic pending and technical failures need their own handling. Do not make Step 2 diagnostics authoritative for final answer acceptance.

**Ready for Step 03 implementation behind its own tests and opt-in controls. Step 02 is complete; do not advance automatically.**
