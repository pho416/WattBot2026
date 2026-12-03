# Canonical CP runtime and live parity probe preparation

**Status: NOT READY TO EXECUTE.** No live execution is authorized or performed here. The official native profile remains unchanged; there is no completed Frozen CP baseline or candidate_v2 CLI command. Existing components and fifteen commits remain intact, but the fresh-input runtime chain is not fully wired. This is a prepared plan, not evidence of canonical live parity.

## Candidate cohort and historical evidence

All seven below are in the authenticated 59-question exposed pool and are disjoint from the 15 strict zero-touch IDs. `q516` is not in that authenticated pool; its eligibility and requested branch coverage were not established, so `q015` is the exposed replacement. `PROBE_MANIFEST.json` contains exact pinned request hashes, per-question history, and cost inputs.

| QID | Historical branch or coverage evidence | Limit |
|---|---|---|
| q156 | P-rebuilt base with guarded eligible P1 receipt; table recovery | Fresh P0 and an optional fresh P1 need not generate the same plan; the original P1 receipt must not be used as a runtime decision. |
| q015 | B5 base, no R-v2 selected nodes, no V1 block and unchanged relative to table-only/original placement | This isolates absence of those additions, not absence of all packing or protected expansion. |
| q189 | Table-header recovery selected two recorded nodes | Visible-node IDs were absent from its historical B5 fixture. |
| q410 | Saved V1 visual evidence and B5 identity receipt | Visual execution and its underlying model/index provenance need fresh validation. |
| q176 | Recorded child-descent sentence and changed final CP body | Final change is child-plus-placement together; isolate the two boundaries in the probe. |
| q029 | Table, second-document and child-descent recovery; recorded visible-node IDs | Historical answer failure remains a scientific/evaluation limitation. |
| q061 | Genuine abstention control; B5 protected-expansion receipt reports 12 expansions; table/child recovery | Its output must be independently parsed and grounded; raw citation count alone is insufficient. |

Historical branch coverage is observational, not a rule that a fresh runtime must trigger a stage for a particular QID. Do not use question IDs, saved queries, final requests or gold to route production behavior.

## Boundary comparison protocol

For each selected question, store immutable question/unit identity and input artifact hashes, configuration and ordered receipts, without saving or accessing any protected question. Compare each boundary only after its preceding input is authenticated:

1. **P0 and guarded repair:** compare planner system/user messages and parameters with `cp_p0_contract`; compare parser/repair logic exactly on an identical saved response. For a fresh stochastic planner, compare schema and inputs, record the resulting queries and optional guarded repair rather than requiring identical text. Record whether a separately authorized P1 call is made; the historical q156 P1 receipt cannot silently be reused for fresh production.
2. **Retrieval/ranks:** record index/model hashes, requested depth, ordered dense and lexical candidates, stable node IDs, source IDs, ranks and per-query membership. Compare exactly given the same fixture inputs. The native identity adapter alone does not reproduce the historical rank/fusion contract.
3. **Fusion:** record ordered inputs, rank tracker state and outputs before packing; compare exact IDs, ranks and scores on identical inputs.
4. **Packed evidence:** compare dense backbone, supplemental selections, document identity, exact text/order and visible node membership. Do not equate retrieved nodes with packed-visible nodes.
5. **Protected expansion and recovery:** compare node lookup provenance, protected pre/post identity, expansion bytes, table/child trigger receipts, selected/rejected nodes, budgets and appended text exactly for identical inputs. Note the historical reconstruction used B5 node IDs even on P-rebuilt bodies and supplied an empty list where B5 fixtures lacked IDs; preserve this as a lineage fact rather than hardcoding it into the fresh runtime.
6. **Visual:** compare trigger inputs, source/page/figure identity, model and index hashes, versioned prompt/schema and authenticated no-op/enrichment receipts. New visual model text is stochastic; assess evidence fidelity and provenance rather than byte equality.
7. **CP and M1 request:** compare source tags, source/text membership and ordering, table structure, placement, prompt, system/user roles, model, provider, token limits and complete request hashes for identical deterministic inputs. Fresh upstream variation may produce different contexts and must be attributed to its earliest boundary.
8. **Raw M1:** validate route, parameters, response schema, usage and finish reason; record text without requiring a byte match to a historical stochastic sample.
9. **Parser/grounding:** with identical raw response and context, require exact `parse_native_answer(..., deterministic_v2=True)` and citation-grounder output/receipts.
10. **Selection/serialization:** on identical sample sequences require exact Exact E5 or tolerance complete-link selection and intact-response selection, then compare final serialization. A fresh one-sample probe is not an E5 result.
11. **Layer 2:** after a candidate_v2 selection only, require skip behavior for grounded abstentions or at most one distinct grounded citation; otherwise compare packet, model config, parsed operations and lock invariants. A verifier response is only comparable to its identical locked answer and context.

Every row should record the earliest divergence as one of: missing runtime producer, incorrect implementation, configuration mismatch, different index/model artifact, historical research-specific routing, or stochastic variation. Do not convert unrecorded historical ranks or absent visual receipts into asserted matches.

## Proposed staged calls and cost

No calls below are authorized by this plan. Revalidate live route, model, price, quota and budget state after a separate authorization, and stop on any failed guard or uncertain settlement. Sequential reservations release only after settlement. Use the existing authoritative ledger once an appropriate CP profile and its budget contract actually exist.

| Stage | Inventory | Expected cost using historical token observations |
|---|---:|---:|
| 1: upstream | 7 P0 calls; guarded repair is local; fresh retrieval and conditional visual inference | P0 **$0.000501308**, assuming historical per-question P0 token usage and zero input-cache discount. Local GPU/CPU execution is unpriced and requires separate authorization. |
| 2: one Original M1 | 7 calls | **$0.009408800**, using each question's mean historical input and output token counts and zero cache discount. |
| 3: adaptive completion | 14–28 additional M1 calls if all seven reach this stage | **$0.018817600–$0.037635200**, using the same per-question average for each additional sample; actual counts and token use vary. |
| 3: optional candidate_v2 Layer 2 | 0–7 verifier calls after final selection | Unknown for the new selected responses. The single prior q171 verifier cost $0.001912856 with no cache; seven such calls would be **$0.013389992**, a proxy, not a per-case quote. |

Stages 1 and 2 sum to **$0.009910108 expected** at the recorded Flash route prices ($0.036/M input and $0.50/M output). Fresh contexts may differ, and current route/prices are unverified. P1 is not included; a future policy that actually invokes it adds a separately reserved and settled call, at most one per affected question only if explicitly authorized. No cross-model calls are included.

Starting committed expenditure is **$0.651491041**, cap **$0.750**, headroom **$0.098508959**. Under the historical 1,048,576 input-token ceiling and zero cache discount, full-context per-call reservations are $0.037876736 for P0 (256 output), $0.041844736 for M1 (8,192 output), and $0.039796736 for Layer 2 (4,096 output). These are historical assumptions, not verified current provider guarantees. Check `committed + applicable reservation <= $0.750` before **every** physical call and settle the actual charge before proceeding. Estimates do not guarantee the full continuation fits; stop cleanly when the next reservation fails. No retries, hidden continuation, full 59-question run or Stage 19.

## Required implementation before approval can be acted on

- Connect the historical B5 depth-192 ranked retrieval, R1-C, packed-visible identity and BD_C2 renderer to the actual canonical runtime; the existing adapter does not prove this contract.
- Connect conditional RAFR A1-E0 and V1 visual producers and authenticated no-op receipts; saved evidence is a fixture only.
- Connect P0, recovery, placement and Exact E5/candidate_v2 to the official profile/CLI and the actual provider-to-serializer path. `RunBudget.call` currently enforces reasoning-disabled requests, whereas P0 omits reasoning and M1/Layer 2 use medium; extend and verify the authoritative budget/protocol contract without changing native defaults.
- Complete focused offline mocked full-path tests and deterministic fixture parity. Then document actual executable CLI commands. Do not present the existing native candidate command as this pipeline.

No code was modified and no new commit was created in this preparation. Existing fifteen commits and 145 unrelated working-tree entries remain. No API call or local model inference was made. Committed expenditure remains $0.651491041.
