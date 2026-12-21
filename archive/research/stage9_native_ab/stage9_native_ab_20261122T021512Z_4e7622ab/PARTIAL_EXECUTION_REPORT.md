# Stage 9 Native A/B ? Partial Execution

Status: **BLOCKED**. The frozen 20-question cohort was not completed. The canonical candidate was not promoted.

## Completed work

- Frozen cohort: 20 questions; manifest SHA-256 `739fa794198316565052915d62b433f4e11ce142b95af676a8e772f34e103abd`.
- Provider/model: OpenRouter / Wafer, `deepseek/deepseek-v4.1-flash-1017`.
- Physical paid requests completed: **4**.
- New actual spend: **$0.002218312**.
- Completed outputs: q418 shared planner, A and B; q203 shared planner. The q418 A/B responses and q203 planner response remain in the RunBudget request/response archive.
- q418 has two raw prediction rows; SHA-256 `d1360d569cb1aac660b4bab1fb97fd1e3b466cccab41791a7c0f4ab4507a0b6b`. Predictions were not frozen as a full cohort.
- No labels read, no Score.py run, no proof call, no retry.

## Blocking condition

For q203, real planning and local dense retrieval completed. While serializing the first native A/B request, the existing `WaferLimit` rejected the request with `ContractError: Native context exceeds conservative token/byte bound`. The frozen request-size ceiling is 128,000 bytes. The guard rejected before an A or B answer request was dispatched; the exact rejected payload size was not recorded. The cohort and request limit were left unchanged.

This is a context/request-bound blocker, not a provider timeout. Do not treat q203 as scored or silently omit it. Continuing would require a separately frozen protocol/budget revision and an explicit decision about the request bound; this run stopped without attempting a bypass.

## Budget and ledger

All four physical requests are `completed`; none is unresolved in this run. Their original per-request reservation ceilings remain recorded alongside actual settlements. Total settled cost is $0.002218312; sum of recorded reservation maxima is $0.018774468. Historical unresolved timeout liabilities remain in the shared ledger unchanged. The shared working headroom reported immediately before dispatch was $0.748430039; this run's allocation was $0.60 hard / $0.55 working / $0.05 reserve.

## Validation and source changes

Focused command: `.step5-local-env\Scripts\python.exe -m pytest -q tests\test_stage9_native_ab_runner.py tests\test_stage9_answer_contract.py tests\test_answer_serialization.py tests\test_canonical_inference.py` ? **78 passed**.

The runner's local receipt lifecycle was repaired append-only; RunBudget now handles explicit native-only candidate lists without eager legacy-field lookup and resolves append-only live/offline receipt revisions with hash checks. Existing protocol, authorization, route, and offline receipts were preserved; revisions are under `PROTOCOL_REVISION_*`, `AUTHORIZATION_REVISION_*`, `LIVE_ROUTE_RECEIPT_REVISION_*`, `LIVE_PREFLIGHT_REVISION_*`, and `OFFLINE_VALIDATION_REVISION_*`.

The expanded campaign test file was also attempted: it had 8 failures at the existing progressive-campaign mode gate (same gate exists in `HEAD:wattbot/run_budget.py`), unrelated to this native-only execution path.

No labels were opened. Official scores are unavailable. Promotion criteria are not met because the experiment has fewer than 12 complete fresh A/B pairs.
