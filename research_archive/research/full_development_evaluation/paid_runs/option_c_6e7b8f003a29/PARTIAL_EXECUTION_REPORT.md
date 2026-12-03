# Partial execution report ? option_c_6e7b8f003a29

Status: **PARTIALLY_COMPLETED_WITH_EXACT_BLOCKER**

The already-authorized run was resumed. Its 24 frozen shared planner requests completed and are preserved. Genuine local retrieval produced 120 prompt/evidence records for the frozen cohort. The pre-answer table-opportunity screen is frozen. No native answer request, proof request, label read, scorer run, or candidate change occurred.

## Table screen

The pre-answer table subset, selected from real planner/local retrieval metadata, is: q516, q244, q478, q496, q576, q568. Across 24 questions, the screen found 18 `NO_TABLE_OPPORTUNITY`, 5 `VERIFICATION_FAILED`, and 1 `VERIFIED_AND_EXPOSED` (q496). q496 exposed nine authenticated row-relation nodes from `mehlin2023` pages 8?9. This measures table opportunity/exposure, not answer quality.

## Paid activity and budget

- Completed provider attempts: **24**, all shared planner requests.
- Native answer attempts: **0**. Proof attempts: **0**.
- Confirmed new spend: **$0.000848888**. Failed or unresolved new requests: **0**.
- Remaining of the user-authorized $2.00 campaign cap: **$1.999151112**.
- Current SharedBudget working headroom: **$0.748430039**.
- Unique B/BD/BF answer bodies from the exact real-context artifacts: **49** across 72 logical slots; existing worst-case reservations total **$0.407232894**.
- Frozen worst-case P1 Proof Head reserve: **$0.580190208** for 48 calls, at the protocol's 4096-token output cap and byte-bound input reservation.
- Remaining conservative exposure required to finish: **$0.987423102**. It exceeds SharedBudget headroom by **$0.238993063**. Therefore the campaign-wide financial gate fails closed. The separate $2 authorization does not add SharedBudget capacity.

The latest live preflight passed immediately before the planner stage: OpenRouter/Wafer `wafer/us`, model `deepseek/deepseek-v4.1-flash-1017`, available-after-holds **$1.735115036**, versus **$1.696713736** then-required exposure. Provider credit was adequate at that check; current SharedBudget capacity is the blocker.

## Integrity and validation

- Frozen cohort unchanged: 24 questions; no labels read.
- Exact serialized B/BD/BF request maximum: **213,783 UTF-8 bytes**, under the **256,000-byte** guard. Request bytes are not treated as exact tokenizer counts; the conservative byte-plus-output bound is under the advertised 1,048,576-token model context.
- Planner ledger: 24/24 complete, actual cost **$0.000848888**, no unresolved reservations.
- Table receipt SHA-256: `8d58872bf8c697fb0887def5ea52066932d61c8e51a518f9d620e33e1335c2b5`.
- Screen-fix amendment SHA-256: `37399a601ca657ac974f943c0a17e731841a2b91dd8fbdce450f056b94bab2de`. The fix maps logical BD/BF to the builder's actual D_P/F_P source-arm names. It changes no evidence or generation semantics.
- Focused tests after the fix: **89 passed; exit code 0**.
- Candidate remains `2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724`; Score.py remains `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.

## Not completed

No B vs BD answer scores, BD vs BF native table comparison, architecture selection, Proof Head ablation, final candidate decision, or submission-readiness determination is available. The run must not be scored as a native evaluation.

To resume the remaining frozen phases under current pricing assumptions, SharedBudget working headroom must cover at least **$0.987423102** (the current shortfall is **$0.238993063**). This report does not alter any cap, ledger, or authorization.
