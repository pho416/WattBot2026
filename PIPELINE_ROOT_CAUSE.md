# WattBot pipeline root cause audit

Audit date: 2026-11-16. Scope: current candidate implementation, its frozen candidate policy/configuration, and saved current/historical traces. No inference, dataset labels, locked partitions, index or source PDF was changed by this audit.

## q243: evidence chain and decision

The canonical smoke is [the run directory](./outputs/runs/campaign_20261116_candidate_smoke_wiring_fresh/). Its machine state says `progress.state=complete`, 3 completed; the smoke receipt says `actual_end_to_end_inference=true`, `passed=false`, and `correctness_measured=false`. The q243 checkpoint is an abstention after two actual model calls (request IDs 19 and 20). This is fresh inference, distinct from either historical replay or the earlier proof-head pilot.

| Stage | Observed evidence | Classification |
|---|---|---|
| PDF supports relation | Pinned `data/papers/dodge2022.pdf` SHA-256 is `f5ffcb4accc8b7b35def3cc110fb432bd1d36ec6552f42a29dc4c907e2e53264`, matching the packet source hash. Its page 7 text names “6 Billion Parameter Transformer” and states the training run was of a large language model “comprising over 6.1 billion parameters”. The same passage gives 8 days, 256 A100s, and 13.8 MWh. | **CONFIRMED** source support in the pinned PDF. |
| Retrieved | Attempt 1 request 19 has 48 original sources and no Dodge page 7. Attempt 2 request 20 has 54 sources and includes `kohaku:dodge2022:sec7:p7` at source position 48. | **CONFIRMED** second-attempt retrieval. |
| Survived packing | Inspected the actual serialized HTTP request `request-0020.json`, not an evidence-ID list: the page 7 passage appears in its `messages[1].content`. | **CONFIRMED**. |
| Exact model prompt | System prompt SHA-256 `393d7033438461857066ee60956eca1c13cce2b86a2c2d6a5d4a90b43daf87e5`; final user prompt SHA-256 `f4af25ced875802e0246f94857f186cac1aebbcd03a52da81cabddffb8e824da` (173,631 UTF-8 bytes). Full serialized request-file SHA-256 is `5e114f4df1a718c34eacd83eca2a7e130176625a3774730418dadfcd0a9a7734`. | **CONFIRMED** from the persisted outbound request. |
| Model interpretation | It recognized 6.1B and 175B mentions, but said no passage tied a parameter count to the benchmark model and returned `status=insufficient`, even though the visible Dodge passage explicitly describes the 6.1B training run. | **CONFIRMED** model missed a relation in visible context; the pipeline's abstention is still correct under the returned proof. Cause of the model miss is unresolved; this is not evidence of a verifier defect. |
| Verification | Insufficient proofs do not enter the answer verifier; the run rejected unresolved proof and serialized blank. | **CONFIRMED**. Do not weaken source verification or hardcode the answer. |

Attempt 1 user prompt SHA-256: `0ec6abab51b4ac5ace76f46135a7fcc6da4363b8a201950ccff2f877c40d9caf` (149,173 bytes). The shared system prompt hash above is the same for both calls. Request JSONs are in `outputs/research/backbone_api_budget/allocations/campaign_candidate20261116/request-0019.json` and `request-0020.json`; their content hashes are what matter for reconstructing model visibility.

## Historical q243 results are separate experiments

| Result | Input/context and outcome | Identity evidence |
|---|---|---|
| Historical accepted offline proof replay | The saved candidate proof selects `dodge2022`, source quote and value `6.1 billion`; verifier-only replay accepted it. The replay prompt fixture has 71 source entries and Dodge page 7 at position 65. This is a saved response evaluated offline, not fresh generation. | Replay policy SHA-256 `18412895c6ecb3ad720300753a086dcaf106f0edd6b3da2a8795f182e71b1af2`; replay result SHA-256 `0defdf3642debedfdb3a196db368b85333724b8d9fa2828026993177b0fc6be6`; fixture bytes SHA-256 `c2e786c1dfc88ce6e3aa4e796f8107013b3c8435e997d53be3f4aa0200261734`. No inference prompt was sent in this replay. |
| Previous paid proof-head pilot | One actual proof request (response `gen-1794813087-xMF2K1xVVJccWBXvRgCE`) produced the accepted 6.1B proof. Its exact prompt had 66 source entries; Dodge p7 was at position 60. | Candidate policy SHA-256 `df992bb3d4995e51db61738119e9e5377ccc73a5aa8b8fb6a2f47b07d615b56c`; system prompt SHA-256 `393d7033438461857066ee60956eca1c13cce2b86a2c2d6a5d4a90b43daf87e5`; user prompt SHA-256 `946e5d6e6f907682bafafab2752fea6d6c34a1693bc1ce834a72f35fe0546113`; request `outputs/research/backbone_api_budget/request-1955.json`. |
| Latest fresh smoke | Attempt 1 lacked Dodge p7. Attempt 2 had p7 in the actual prompt but produced an insufficient proof. | Run policy SHA-256 `7c3a7c690dac8c6a857babf7e021784d624d8be92342121e3b5dd548234a92c3`; frozen candidate config SHA-256 `1d44ee3eb7ea1e140dbf32e52a302e2fdc808613a0ae7322b4be038fafa96294`; prompt hashes above. |

Pilot and fresh prompts are not identical. The system prompt hash is equal, but user prompt payload hashes, source counts/order, and source scope differ. The fresh run also has newer `kohaku_production.py`, `kohaku_recovery.py`, `submission_run.py`, `cli.py`, plus `run_budget.py` fingerprints; the source hashes are recorded in each policy. The fresh run did not enable evidence-complete selection (`false`), and historical pilot notes explicitly say it was an experimental proof-head comparison, not promotion. Thus the pilot does not establish reproducible fresh success.

Relevant source-hash deltas (pilot → fresh): `cli.py` `968aa593…` → `a71b163d…`; `kohaku_production.py` `ac7f1940…` → `bb2b9c85…`; `kohaku_recovery.py` `7cf6eb21…` → `9c687bd4…`; `submission_run.py` `786a6910…` → `83ce4692…`; `run_budget.py` was absent in the pilot map and is `0d57160f…` in fresh. `scientific.py`, `source_selection.py`, `contracts.py`, and `operand_verification.py` hashes match across both policy maps. The frozen candidate JSON hash is the same baseline config; output policy hash captures run-specific source map and feature choices.

## Boundary-by-boundary findings

| Boundary | Current behavior and evidence | Finding |
|---|---|---|
| Question/answer planning | The live candidate is Kohaku native retrieval plus `source_bound_scientific`; policy says `source_span_selection=true`, `evidence_complete_selection=false`, `scope_operand_selection=false`. The generic `planning.analyze` creates regex-derived slot clauses; it is not the live candidate's complete semantic requirement planner. | **SUPPORTED HYPOTHESIS:** required-slot planning is not enabled end-to-end in the frozen candidate. q243 shows why coverage metadata is useful, but does not prove that this alone fixes model abstention. |
| Retrieval/reranking | Live run uses pinned Kohaku native store/ranking, while the separate generic `HybridSearch` supports BM25, dense RRF and optional reranking. Request 19→20 shows targeted recovery changed actual context and recovered the defining page. | **NOT REPRODUCED** as a general retrieval outage; q243 first-attempt miss followed by successful recovery is directly observed. |
| Hierarchical recovery | `kohaku_recovery.recover_question_pages` is bounded, source-hash checks document/node identity, and request 20 includes recovered page 7. | No q243 recovery defect confirmed. More general passage coverage needs independent tests. |
| Packing | Actual request 20 preserves full page 7, showing no relevant-passage truncation in this failure. `pack_recovery` and `retrieval.assemble` report packet/byte/token exclusions. | q243 packing starvation is **NOT REPRODUCED**. Candidate-wide priority behavior remains a supported hypothesis for other questions. |
| Final model visibility | Request journal stores exact serialized messages and proves page 7 visibility. Checkpoint evidence-ID lists alone would not establish this. | No q243 visibility defect; report artifacts did not surface prompt text directly, but exact request journal did. |
| Proof generation/repair | `scientific.refine` records raw proof, response ID, evidence IDs, errors, and performs one bounded recovery. The exact user messages survive in request journal. | Model returned explicit insufficiency. No proof-generation code defect confirmed. |
| Verification/abstention | `scientific.evaluate_proof` returns `None` for `status=insufficient`; `reject_native_fallback` raises; canonical runner records explicit blank with unresolved-proof reason. | Correct fail-closed behavior. Do not relabel model uncertainty as verifier failure. |
| Checkpoint/report/accounting | Current machine receipts agree on 3 completed requests/checkpoints; old `RESULT.md` begins “NOT RUN” and claims zero calls. It is a preflight snapshot with no terminal-state refresh. | **CONFIRMED CODE/REPORTING DEFECT:** human terminal status can contradict authoritative checkpoint and receipt state. Reconciler added; historical text retained and labeled. |

## Scope and confidence labels

**CONFIRMED CODE DEFECT:** stale terminal reporting. **SUPPORTED HYPOTHESIS:** candidate feature set omits full slot-aware completeness; query/scope heuristics may miss other relations. **NOT REPRODUCED:** verifier defect, q243 final-prompt omission, or q243 context truncation. The remaining accuracy hypotheses require permitted development-span annotations and offline or separately authorized live evaluation.

## Source map for reproduction

- Input allowlist: `wattbot/contracts.py:Question.from_dict`.
- Generic plan/slots: `wattbot/planning.py:analyze`; these are not equivalent to the disabled live candidate completeness feature.
- Live candidate and proof options: `wattbot/kohaku_production.py:KohakuWattBot.answer`, `refine_native`; query recovery: `wattbot/kohaku_recovery.py:recover_question_pages`, `pack_recovery`.
- Proof prompt and source-coordinate adapter: `wattbot/scientific.py:proof_prompt`, `refine`; `wattbot/source_selection.py:source_prompt`, `evaluate_source_bound`.
- Source validation, numeric binding and arithmetic: `wattbot/scientific.py:fact_value`, `evaluate_proof`; `wattbot/operand_verification.py:verify_operand_bindings`.
- Fail-closed state and checkpoints: `wattbot/submission_run.py:canonical_run`; reporting fix: `wattbot/status_report.py:reconcile`.
