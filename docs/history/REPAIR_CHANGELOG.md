# Repair changelog

## Implemented

- Added `wattbot/status_report.py`, a standalone reconciler that verifies checkpoint file hashes and smoke-receipt identity, derives terminal status from machine receipts, atomically refreshes `RESULT.md`, and preserves any prior narrative under a historical section. It does not modify checkpoints, predictions, ledgers, progress, or receipts.
- Added deterministic tests for complete-but-smoke-failed reporting, preservation of the old preflight narrative, and rejection of checkpoint/receipt disagreement.
- Refreshed the current smoke's `RESULT.md`: it now says inference completed for 3 checkpoints and the smoke acceptance gate failed. The stale preflight report remains embedded and explicitly historical.

## Regressions and scope

- No retrieval, model, provider, decoding, token, request, or budget ceiling changed.
- No answer, citation, source PDF, dataset, checkpoint, ledger, or scorer changed.
- q222 and q133 machine checkpoints remain byte-identical; status reconciliation validates all three checkpoint hashes before writing.
- The reporting helper is not automatically wired into the historical runner. Doing so would change source hashes recorded in the frozen protocol and undermine exact provenance of the already completed run. A later protocol can call the reconciler after terminal writes.
- No generic retrieval or proof behavior change was justified by q243: the relevant evidence is in the exact second prompt, and abstention is a valid model decision. Completeness/priority improvements remain hypotheses for independent development evidence.

## Validation

- New report tests: source added; pytest could not be run in this workspace because the configured `.venv` points to a missing Python installation. Manual execution of the reconciler against the actual run succeeded and validated all checkpoint/receipt hashes.
- Full existing offline suite: not run for the same interpreter availability issue. See [EVALUATION_SUMMARY.md](./EVALUATION_SUMMARY.md).
