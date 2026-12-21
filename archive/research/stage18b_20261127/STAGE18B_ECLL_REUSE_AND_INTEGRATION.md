# Stage 18B — ECLL Reuse, Integration & Case Demonstration Report

## 1. Component Reuse Assessment

Existing repository components were inspected before writing any new code:

| Existing Component | Location | Reuse Decision | Rationale |
|---|---|---|---|
| `extract_question_requirements` / `QuestionRequirements` | `repro/stage14_rafr/rafr_ranker.py:L208` | **REUSED directly** | Deterministic, zero-API extraction of candidate entities, measures, years, units, and answer types for `demand_manifest.py`. |
| `QuestionRequirementContract` / `QuestionRequirementPlanner` | `wattbot/question_requirements.py:L201,L542` | **Vocabulary referenced; NOT instantiated** | Requires a second LLM question-decomposition call (`parse_requirement_response`), which is explicitly forbidden in Stage 18B. |
| `SourceAnchor` | `wattbot/evidence_chains.py:L120` | **Field contract mirrored (`anchor_ref`)** | Full `SourceAnchor` requires verbatim `quote` and `start/end` char offsets; Stage 18A lineage intentionally logs no document text. `source_anchor_constructible=false` records why without fabricating offsets. |
| `EvidenceChain` / `EvidenceCoverageDiagnostics` | `wattbot/evidence_chains.py:L168,L182` | **Deferred to 18C/18D** | Tied to legacy proof-head `RequirementEvidence` / `ProcessingOutcome` enums; importing them into shadow mode would pull in proof-verifier semantics we must not revive. |
| `AuthenticatedTextSpan` | `wattbot/stage10a_evidence_recovery.py:L48` | **Identity contract reused** | C2 receipt spans (`span_id`, `document_id`, `physical_page`, `source_sha256`, `text_sha256`) populate `c2_recovered_source_span` entries with `source_authentication="c2_authenticated_span"`. |
| `RankTracker` | `repro/stage16/fusion_packer.py:L107` | **Hierarchy convention reused** | `doc:sec:p:s` prefix slicing links child sentence/paragraph entries to `parent_evidence_ids` in the ledger. |
| `LineageRecorder` | `repro/stage18a/lineage.py` | **Primary producer** | Supplies all retrieval, fusion, candidate, selected, packed, C2, and locator inputs to `build_evidence_ledger` without mutating the pipeline. |

## 2. Shadow-Mode Integration & Non-Interference Guarantees

- `demand_manifest.py` and `evidence_ledger.py` operate strictly in **offline shadow mode** on cached planner outputs, Stage 18A lineage records, and historical traces.
- Neither module filters evidence, modifies ranking/fusion/Packer V2/C2/RAFR, edits M1 prompts, rejects native answers, or introduces abstention rules.
- Verified on `q171` and `q515`: `checkpoint_validate_dry_run.jsonl` produced in Stage 18B has **identical `request_sha256` and identical `lineage`** to Stage 18A (`test_dry_run_requests_unchanged_by_18b_vs_18a`).
- **Metric honesty:** `evidence_demand_coverage_d_p_context_based` only measures retrieval-provenance association of queries to `D_P` nodes. **Complete Evidence Demand Rate** on actual model-visible prompts is **not** claimed measurable before Stage 18C packing integration.

## 3. Case Demonstrations (`q029`, `q221`, `q252`, `q052`, plus `q171`, `q515`)

Artifacts saved in `outputs/research/stage18b_20261127/ecll_cases/`. Each case was run against both (a) **full offline dry-run replay lineage** (`lineage_completeness=1.0`) and (b) **partial historical `EVIDENCE_TRACE.jsonl`** (`lineage_completeness=0.3333`, explicitly reporting missing `d_p_node_ids`, packer decisions, locators, and C2 receipts rather than fabricating them).

| QID | Demands (Unresolved) | Replay Entries (Sel / Packed / C2 / Docs in `D_P`) | Captured in Manifest & Ledger | Explicitly Unknown / Unverified | Historical Partial Trace (`EVIDENCE_TRACE.jsonl`) |
|---|---|---|---|---|---|
| **`q029`** | 4 (`D3` unresolved) | 143 (16 / 26 / 0 / 16 docs) | Explicit unit `multiplier`, ratio relation, entities `per-kWh, Amazon, AWS`, planner facet `D2` (`AWS, WUE`), multi-doc `D_P` provenance across 16 docs, 95.1% anchor-ref coverage. | All fact values (`3.1 L/kWh`, `0.18 L/kWh`), scope dims (`time`, `geography`, `condition`), operand-to-doc compatibility, `D3` entities/metrics. | 45 entries; `lineage_completeness=0.3333`, `attr=0.0` (missing locators, `D_P`, packer, C2). |
| **`q221`** | 4 (0 unresolved) | 112 (16 / 25 / 0 / 22 docs) | Explicit entity `BLOOM`, unit `MWh`, `difference` relation, 3 planner facets, 22 docs in `D_P`, 95.5% anchor-ref coverage. | All extracted BLOOM energy figures, scope dims, whether the two papers conflict (`conflict_status=not_assessed`), table cell bindings. | 41 entries; `lineage_completeness=0.3333`, `attr=0.0`; C2 status recorded as failed/absent. |
| **`q252`** | 4 (0 unresolved) | 137 (16 / 24 / 0 / 22 docs) | Explicit entities `GPU, AI`, unit `years`, explicit `time=['2024']`, 3 planner facets, 94.9% anchor-ref coverage. | Geography/dataset/stage/condition scopes, extracted lifetime values, semantic verification of `2024` scope on passages. | 47 entries; `lineage_completeness=0.3333`, `attr=0.0`. |
| **`q052`** | 4 (`D3` unresolved) | 129 (16 / 25 / 0 / 25 docs) | Explicit unit `kWh`, heuristic metric `energy_use`, 3 planner facets (`D3` marked `unresolved` with text retained), 93.8% anchor-ref coverage. | Entity (image generation task not extracted as entity), raw vs normalized precision, scope dims, all fact values. | 39 entries; `lineage_completeness=0.3333`, `attr=0.0`. |
| **`q171`** | 1 (0 unresolved) | 44 (1 / 3 / 0 / 2 docs) | Explicit entity `Great Lakes`, unit `gallons per day`, 63.6% anchor-ref coverage (16 section-level nodes lack `source_sha256` in metadata, kept without invalidation). | All fact/scope/relation fields; cached literal query has `planner_status=None` (flagged). | 16 entries; `lineage_completeness=0.3333`. |
| **`q515`** | 1 (0 unresolved) | 42 (9 / 9 / 1 C2 / 7 docs) | Explicit `Wisconsin, GW`, explicit `time`, 1 C2 authenticated span (`iea2025:pdf100:box7`) preserved with `c2_authenticated_span` status, 76.2% anchor-ref coverage. | All fact/scope/relation fields; cached literal query flagged `planner_status=None`. | 16 entries; `lineage_completeness=0.3333`. |

- Across all 6 cases: `unknown_metadata_rate = 1.0`, `scope_verification_coverage = 0.0`, `pre_visual_input_sha256_match = True`.
- **Stage 18C investigation item:** On `q029`, `q221`, `q252`, `q052`, and `q171`, `packed_supplemental` exceeds Packer V2 `selected_supplemental` (e.g. 26 vs 16 on `q029`, 3 vs 1 on `q171`). Left untouched in Stage 18B and flagged for Stage 18C.
