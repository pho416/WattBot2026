# Interrupted evidence-routing work: resumed offline validation

Continued from the existing files and authenticated failed-smoke requests. No production source or test function was modified in this continuation. No further generic defect was demonstrated after the existing wiring repairs; no additional implementation change was justified. Prior outputs remain intact; continuation artifacts are in this directory.

## Execution and results

- Focused suite: **140 passed in 25.09s**. Files: evidence wiring, question-page recovery, operand followup, operand verification, table geometry, table structure gate, Kohaku production.
- Full offline regression: **537 passed in 37.55s**, three existing pandas deprecation warnings from the official scorer. The focused tests are a subset of this total.
- Editor diagnostics: no errors.
- Saved replay executed all three existing cases (q222, q243, q133) using recorded retrieval outputs and completions. It authenticated the historical native/hierarchy split against saved request sources. No new dense retrieval or generation occurred.
- No paid calls, full inference run, index rebuild, commits, pushes, resets, or cleanup.

## q222

The original failed smoke selected Gao's correct operands but rejected its flat source proof with `Unit is not present in the original bound source/header`.

The current production recovery path checks Gao PDF page 21 before the broader hierarchy complement can occupy both geometry-page slots. It retains `gao2025:pdf-geometry:p21:ccea32c8e5d02d332522` in the actual final context. Every source in the saved final prompt was reauthenticated against the original native record or PDF-derived geometry packet.

The historical structured proof accepts against the repaired final context through the unchanged source and operand verifiers:

- Gemma2: zero-based row 1, column 5; 1,247.61 tCO2e.
- BLOOM: zero-based row 0, column 5; 50.5 tCO2e.
- Both model identities are present in source-verified row keys. This historical proof omits an explicit row-label-column selector, so the reported primary labels remain Google and BigScience; its verified row identities include Gemma2 and BLOOM in column 1.
- Column 5 supplies the original carbon-emissions unit; the training scope comes from the original table caption.
- BLOOM's numeric token 50.5 is separated from attached superscript `a`; its table-local note includes equipment manufacturing through operational consumption. The note is retained, rather than treating the amount as training-only operational emissions. Gemma2's emissions cell has no attached marker; note `b` remains in the packet for its unavailable parameter/energy cells.
- Binding status: `source_constraints_checked`, with no fidelity issues. The verifier does not certify general semantic entailment, and its receipt retains that limitation.
- Result: **24.70514851485148514851485148514851485149 multiplier**, cited to Gao.

Removing the geometry packet rejects this historical proof. Existing regression tests also verify rejection of the wrong-model 131.30 proof, unit borrowing, ambiguous/missing footnotes, and tampered geometry.

The frozen smoke completion still rejects: it cites the old flat packet ID, which is absent from the new six-packet recovery selection. This is expected when replaying a completion produced from different evidence. It provides no measurement of how fresh generation would use the repaired context.

## q243: independent evidence-loss diagnosis

The earliest observable absence is **the initial native selected-context boundary**: Dodge is retrieved with page 3, but the page 7 parameter-count measurement is absent. The recorded native recovery output also lacks page 7. Saved traces do not contain the earlier dense candidate/reranking sequence, so the precise upstream cause cannot be identified from this replay.

A separate, proven recovery loss follows: Dodge is the **twelfth distinct retrieved document**. The original insertion-order eight-document hierarchy cutoff excludes it entirely. The replay reproduces the original six hierarchy additions exactly, authenticating this historical boundary.

The existing repair considers already retrieved documents under the same global 2,048-node traversal bound. Dodge page 7 ranks first among hierarchy candidates, survives the shared final packer, and appears in the actual final prompt. Its passage states the model comprised **over 6.1 billion parameters**. The historical source proof accepts and serializes **6,100,000,000 parameters**, cited to Dodge; the source's “over” qualifier remains relevant.

The frozen second smoke completion remains `insufficient`, as it was generated without this passage. q243 therefore remains rejected in frozen-response replay, while deterministic evidence coverage and independent historical-proof verification pass.

## Limits audit

| Case | Geometry pages checked | Final recovery packets | Added prompt bytes | Final prompt bytes | Serialized request bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| q222 | 2 | 6 | 30,227 | 149,122 | 166,130 |
| q243 | 2 | 6 | 24,458 | 247,791 | 273,283 |
| q133 | 2 | 6 | 20,677 | 217,212 | 243,460 |

- Geometry page limit: **2**. Current ordering gives directly retrieved pages priority, then table/entity relevance and deterministic page identity. This is broader than an equal-score-only tie-break; the continuation did not change it.
- Shared retained recovery limit: **6 packets**, **32,768 added UTF-8 prompt bytes**, checked against the actual prompt and request contract. Geometry precedes other recovery additions; substantive packets precede bare `Page N` navigation. Existing prompt sources remain present.
- Existing document ceiling: **2,048**, sharing a global **2,048-node** hierarchy budget. The inherited removal of the old eight-document restriction is supported by q243's twelfth-document trace. Traversal can still report incomplete; this is not exhaustive corpus coverage.
- Existing request ceiling: **512,000 serialized bytes**, **1,048,576 conservative context tokens**, **8,192 output tokens**. The request guard also includes its fixed 8,192-token framing allowance. All three actual final prompts pass the unchanged guard.
- No limit was raised during this continuation. Native top-k remains 16, parent depth 1, child depth 0, and BM25 top-k 0.

## Exact implementation functions inspected

No production function was changed in this continuation. The interrupted routing work being validated is implemented in:

- [`recover_geometry_tables`](../../../../wattbot/kohaku_recovery.py): bounded geometry-page priority, extraction and receipts.
- [`pack_recovery`](../../../../wattbot/kohaku_recovery.py): single shared packet/byte/request budget, deduplication and substance/navigation ordering.
- [`recover_question_pages`](../../../../wattbot/kohaku_recovery.py): retrieved-document hierarchy traversal, provenance checks and bounded context selection. Its eligible-document count comes from the module-level `PAGE_RECOVERY_LIMITS` constant.
- [`recover_incomplete`](../../../../wattbot/kohaku_recovery.py): native recovery and question-page complement integration.
- [`KohakuWattBot.refine_native`](../../../../wattbot/kohaku_production.py): passes directly retrieved page receipts to geometry recovery, performs shared packing, then enforces unchanged source/operand verification.

The four existing wiring fixture functions also pass: `test_direct_retrieval_pages_are_checked_before_hierarchy_complement`, `test_geometry_and_substance_share_one_budget_before_navigation`, `test_packer_checks_actual_request_deduplicates_and_skips_oversize`, and `test_question_to_second_proof_recovers_late_retrieved_document` in [the wiring tests](../../../../tests/test_evidence_wiring.py).

Only new diagnostic functions were added here: `read`, `evaluate`, and `main` in [audit.py](./audit.py). They reconstruct/authenticate final source packets, run existing verifiers, assert binding/limit contracts, and save diagnostic receipts. They are not imported by production.

## Preservation and remaining blockers

[Integrity receipt](./INTEGRITY_AFTER.json): all **6,328 captured files unchanged**, including production sources, native index and captured ledgers/smoke artifacts. All **317 original checkpoints**, submission, scorer and original protocol match the established baseline. Git status is unchanged. A recoverable source/test/config snapshot and tracked diff are retained here.

Offline routing, binding and regression checks are complete. **Real end-to-end smoke remains unvalidated**: fresh generation on repaired prompts was not run under the no-paid-calls restriction. The replay cannot measure new retrieval behavior, answer accuracy or upstream q243 dense/ranking causes. Existing frozen policies/checkpoints were preserved; the local replay policy refreshes source hashes only for deterministic replay.

Evidence: [replay output](./AFTER_REPLAY.json), [binding and limit audit](./BINDING_AND_LIMIT_AUDIT.json), [focused tests](./focused_tests.log), [full regression](./full_tests.log), and [integrity](./INTEGRITY_AFTER.json).
