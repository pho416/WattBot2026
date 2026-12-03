# Phase-wise SharedBudget repair ? Option C continuation

Status: **BLOCKED BEFORE DISPATCH**

## Recovered campaign state

- Campaign: `option_c_6e7b8f003a29`; frozen protocol SHA-256 `d27975007a18ff0b6d8a8b5abb0a21698fc48ba3be71d948359eea7c1bcc64da`.
- Existing explicit run authorization: `2.00` hard / `1.95` working; authorization receipt SHA-256 `555dc0d3248c38a4d0d40111b62da17023b4f33ed05733bfa9617d6805903a92`. This is the existing authorization, not a new grant.
- Existing planner calls: 24/24 completed, no failed or in-flight entries in this run allocation; actual campaign spend `$0.000848888`; RunBudget ledger SHA-256 `6f6e6ee7b287826724f027f0e27394759074fff087d162b4d637b490bfc3a1eb`.
- Planner freeze SHA-256 `31f7a3967caee5a677f563fd844207185cf4caa648f5d0fd1bb890c997ef7da9`; table opportunity receipt SHA-256 `8d58872bf8c697fb0887def5ea52066932d61c8e51a518f9d620e33e1335c2b5`; table screen freeze SHA-256 `7ac2079ec0c4c47939411cb84719b6d3f2ba547999283d52c79e07a14a00cce5`. These were not rewritten.
- Native answers: 0; Proof Head calls: 0; labels read: no; candidate changed: no.

## Phase reservation feasibility

The existing exact answer schedule contains 72 logical slots and 49 unique request bodies with a worst-case reservation of `$0.407232894`. Current canonical SharedBudget working headroom is `$0.748430039`. After reconciling the already-completed planner spend of `$0.000848888`, effective capacity is `$0.747581151`; the answer phase would fit and leave `$0.340348257` before its settlement. The protocol's maximum proof envelope is `$0.580190208` for 48 requests; proof capacity must be recalculated after native predictions are frozen and answer usage is settled.

The implementation adds atomic, append-only phase reserve/settle events to canonical SharedBudget. The full answer phase is held before dispatch; the normal global request reservation path subtracts active phase holds; settlement converts the hold to authenticated actual RunBudget usage. RunBudget continues to enforce each request reservation and the existing `$2.00` campaign hard cap / `$1.95` working cap. No global capacity extension or historical liability release is made.

## Exact dispatch blocker

The canonical SharedBudget ledger SHA-256 is `8d8f03625f2facc68bd93174b092b620326eec0f982e3f65db4e1640b88a67cf`. Its working headroom remains `$0.748430039`. It contains two unresolved failed physical requests:

- `#2094`, q153/X, reservation `$0.009649154`.
- `#2104`, q434 planner, reservation `$0.000877192`.

Both amounts remain included in global exposure. Existing timeout acknowledgment receipts are bound to other run IDs and different candidate sets; none authorizes `option_c_6e7b8f003a29`. Existing SharedBudget behavior fails closed on unacknowledged failures. The new phase reservation gate also refuses dispatch on them. The check returned `Unresolved failed SharedBudget requests require a run-scoped acknowledgment or reconciliation`; no phase event or amendment was written. This is an integrity gate, not a capacity shortfall.

The current process can load an OpenRouter credential from the existing local environment file, but no authenticated credit/route GET was made in this continuation. It was unnecessary once the SharedBudget fail-closed gate stopped execution. The saved older live route/credit receipt is not treated as a refreshed account check after the account switch.

## Implementation and validation

- Added a canonical atomic phase hold/settlement path in `wattbot/api_budget.py`; ordinary SharedBudget calls account for phase holds, and failed history remains fail-closed.
- Added run-bound phasewise resume controller in `repro/full_development_evaluation/campaign_phasewise_resume.py`. It checks unresolved global failures before creating amendments or performing provider metadata GETs, binds exact infrastructure source changes, and wires planner reconciliation plus the native-answer phase reserve/settlement. A proof execution stage has not been added or run; that phase remains downstream of the blocked native stage.
- Added focused tests in `tests/test_campaign_phasewise_resume.py`.
- Pinned interpreter: `.step5-local-env\Scripts\python.exe`.
- Focused command: `& .\.step5-local-env\Scripts\python.exe -m pytest -q tests/test_campaign_phasewise_resume.py tests/test_full_development_preparation.py tests/test_full_evaluation_campaign_runner.py tests/test_api_budget.py`.
- Result: **65 passed, exit 0**.
- `api_budget.py` SHA-256: `12bd6ccf37004d646ef0f272d491ae4e8e892b73fdee68112da0931b92594507`.
- phasewise controller SHA-256: `f8e346e99c2db63fe923fab2adf1c25c5175ca074b92754d4448f8d0a2140014`.
- No `EXECUTION_AMENDMENT_006.json`, phase reservation, live-preflight revision, SharedBudget event, answer request, proof request, or label read was created.

## State preserved

- Canonical SharedBudget file hash remains `8d8f03625f2facc68bd93174b092b620326eec0f982e3f65db4e1640b88a67cf` with 0 phase events.
- RunBudget still contains the original 24 completed planners and no answer/proof attempts.
- Frozen protocol/cohort/planner/table receipts, historical liabilities, candidate and scorer are unchanged.
- To resume, first reconcile the two failed global entries, or provide an explicit run-scoped acknowledgment allowing those exact preserved liabilities to carry forward for this campaign. That acknowledgment must not release either reservation or alter the `$2.00` campaign cap. Then refresh live route/credit and resume this same run.
