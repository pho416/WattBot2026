# Step 04 pre-edit gap matrix

Assessment recorded in the conversation before production edits on 2026-11-18. Existing test names are historical evidence until the fresh runs below.

| Requirement | Initial implementation | Existing evidence | Initial status | Missing functionality and minimal correction |
| --- | --- | --- | --- | --- |
| A, independent flag and OFF invariance | KohakuWattBot constructor and answer lock, submission_run.canonical_profile/canonical_prepare | Strict profile, constructor and four-mode tests | NOT VERIFIED | Execute exact current request/evaluator captures and repeated-question/failure cases |
| B, genuine typed inputs | semantic_proof_integration.prepare_view | Raw recovery dictionary, stale hash and processing-failure cases | PARTIAL | Check nested typed rows/anchors/chains, full requirement membership and exact dependency/edge closure |
| C, source identity | semantic_proof_integration._valid_anchor/_reconcile | Eleven forged anchors and native text-collision case | PARTIAL | Snapshot mutable metadata, reject duplicate actual IDs, verify table context and use source_lines for Unicode line boundaries |
| D, actual prompt integration | KohakuWattBot.refine_native semantic prompt wrapper | Four canonical modes through answer and refine_native | NOT VERIFIED | Capture current model inputs and revalidate changed attempt-two sources |
| E, recovered packets | Typed report retained internally and shared proof packet list | Positive recovered bridge fixture | PARTIAL | Validate actual character totals, bounded operation counts and round provenance, capture evaluator arguments directly |
| F, budgets and proof safeguards | Existing 8192-byte navigation and 512000-byte request caps | Adjusted-limit exact/overflow tests and operand fallback case | PARTIAL | Exercise actual fixed limits, source/recovery caps and parser/provider/insufficiency separation |
| G, mutability and stale state | Frozen view retaining mutable packets | Audit disclosed limitation | PARTIAL | Immutable binding digests and mutation, replacement, repeated-question and failed-question tests |

The old source was replayed offline after repair. It accepted an additional invented graph edge and continued emitting navigation after packet caption mutation. The current source rejects both cases. The before/after receipt is [current_source_identity.json](test_receipts/current_source_identity.json).

Additional defects found during execution were the plain-source control replay of a removed packet, modal wording accepted as an explicit relation, and diagnostic tracing before semantic prompt composition. Each received a production correction and regression coverage. Final gate outcomes are in [STAGE_04_ACCEPTANCE.md](STAGE_04_ACCEPTANCE.md).
