# Step 05 adversarial validation

Current status is **BLOCKED — BLOCKED_BY_NFS_IO** on 2026-11-18.

## Environment and stop condition

Actual shell commands identified gpu154-4029GPTRT2, the required Linux repository and HEAD fc986c1. All initial identity, stat and Git commands exited 0. The dirty starting worktree was saved in [session_start/git_status.txt](test_receipts/session_start/git_status.txt). The authorized interpreter reported Python 3.11.18.

After the focused semantic tests, the operational suite timed out after 35 seconds with an empty output file. A separate bounded import diagnostic timed out after eight seconds. Host I/O pressure reported some avg10=89.92 and full avg10=72.38. Source stat operations remained responsive. The import trace ended after standard-library subprocess imports, without IMPORT_COMPLETE. NFS-related import congestion is an operational diagnosis from these observations. A kernel-level wait-site attribution was unavailable.

Execution stopped under the user's NFS gate. No replacement suite was launched. The timed-out suite and diagnostic had returned exit 124 before the stop. Final regression, ablation and integrity comparisons remain pending.

## Initial coverage matrix

| Requirement and failure mode | Current path | Existing evidence | Initial gap and minimal action |
| --- | --- | --- | --- |
| Relation attribution and direction | evidence_chains._predicate_assertions | Step 02/04 typed-chain tests | Add conditional, embedded, interrogative and third-party counterfactuals, then narrow reviewed frames where false support occurs |
| Numeric subject/value binding | evidence_chains._numeric_assertions | Original numeric and operand tests | Test another entity's value in one sentence, negation, modality and conditional claims |
| Time/population attribution | evidence_chains._scope_assertions | Contract scope tests and Step 04 negative cases | Test a requested scope attached to another entity in a comparison clause |
| Source/proof trust | semantic_proof_integration and canonical answer/refine_native | Historical 106 Step 04 cases | Execute current canonical adversarial captures and mutation checks |
| CLI/accounting/restart | cli.main, SharedBudget, NativeBudget, ProofCompletion, canonical checkpoint functions | Historical injected financial and resume tests | Execute noninteractive CLI, missing-key, failed-charge and replay-tamper cases |
| Four-mode evaluation | Canonical injected answer/refine_native | Historical single two-source fixture | Expand controlled pairs and report source-grounded support metrics separately from injected proof behavior |
| Async infrastructure | Historical bounded-selector runner | Historical full regression | Audit selector changes, add independent deadlines and verify assertion/deadlock observability |

## Completed corrections

Only [evidence_chains.py](../../../../wattbot/evidence_chains.py) changed among existing production files.

- _asserted_context excludes questions and qualified/embedded contexts from reviewed explicit support.
- _predicate_frame checks the complete connective between requested endpoints. _predicate_assertions uses it to reject third-party and proposed relationships while preserving reviewed active/passive and numeric frames.
- _numeric_assertions binds a number to a reviewed predicate following the requested entity. Another entity's predicate, negation, modality and a conditional premise cannot supply that binding.
- _scope_assertions checks entity/scope co-occurrence within comparison/conjunction clauses and preserves the original whole-source anchor.

[test_step5_adversarial.py](../../../../tests/test_step5_adversarial.py) and [step5_cases.py](../../../../tests/step5_cases.py) provide the paired controlled fixtures. The latest executed result is 41 passed, exit 0, in 0.42 seconds. [adversarial.txt](test_receipts/adversarial.txt) and [adversarial.xml](test_receipts/adversarial.xml) contain the current result.

## Claims affected

The historical Step 04 result established its specific offline integration fixtures. These new cases demonstrate limitations in the broader source-grounded semantic correctness claim. Its prior passing suite has not been rerun after the shared matcher changes. Historical Step 01–04 reports and receipts were preserved. Step 04 acceptance must receive a current regression check before any subsequent promotion.

## Remaining work

Execute the operational tests, related Step 01–04 regressions, canonical captures, paired four-mode evaluation and full safe regression after storage/import responsiveness is restored. Inspect the response-replay integrity finding described in [SESSION_HANDOFF.md](SESSION_HANDOFF.md). Complete final source/protected-file comparisons against the session-start baseline. The seven required Step 05 reports record this blocked state.
