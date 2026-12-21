# Candidate inference campaign — STOPPED at failed E2E smoke

The authorized progressive-budget implementation is complete and tested, but the **fresh end-to-end smoke FAILS**. The supervisor correctly blocked the full317 phase. No full test question was inferred, no candidate317 submission exists and no new hidden-test Score is claimed.

## Actual answers

| Exposed diagnostic | answer_value | ref_id | Correct | Citation F1 | Requests | Billed USD |
| --- | --- | --- | --- | --- | --- | --- |
| q222 | `is_blank` | `is_blank` | False | 0.0 | 4 | 0.003534488 |
| q243 | `is_blank` | `is_blank` | False | 0.0 | 4 | 0.006001184 |
| q133 | `H100` | `["griggs2024"]` | True | 1.0 | 4 | 0.005499024 |

All three are actual fresh native-planner/retrieval/synthesis/proof trajectories from the supplied question, with no saved native evidence, saved completion or known answer injected. Only after freezing predictions were the explicitly authorized q222/q243/q133 labels selected for grading. No protected/hidden label was used. This is exposed regression/operational evaluation, not independent validation.

q222 and q243 ended as explicit source-verification abstentions, not successful proofs or accepted native fallbacks. q133's H100/griggs2024 answer passes. All three rows satisfy the official CSV answer/unit/citation/abstention/provenance serializer, but serialization success does not make the failed answers correct.

## Exact remaining failure stages

- **q222 — live recovery/packing does not deliver the geometry evidence.** The first proof had 46 native packets and returned insufficient evidence. The second had 69 packets and selected the correct Gao `1247.61 / 50.5` values from `kohaku:gao2025:sec21:p44`, using flat lines rather than structured cells. There is **no `original_pdf_geometry_table` source in either actual proof request**. Existing unit validation rejects the second proof with `Unit is not present in the original bound source/header`. Source verification was not weakened.
- The actual q222 recovery adds **23** packets (46→69), while the geometry integration enforces a maximum **six** total new recovery packets and its slot replacement handles a single empty same-page navigation marker. With 23 additions it cannot append a geometry packet under that cap. The retained request bodies prove the missing structured source; the abstention checkpoint does not retain the detailed recovery rejection trace, so the exact internal page-selection/rejection receipt is unavailable. The observed integration/cap mismatch must be resolved generically offline before another paid smoke; no question-specific exception or post-start algorithm change was made.
- **q243 — relevant measurement was not retrieved.** Its two actual proof contexts contain 65 and 99 packets. Both contain only Dodge page-3 nodes (`dodge2022:sec3:p3`, `dodge2022:sec3`); neither contains the `6.1 billion` measurement present in the earlier frozen-A regression context. The model returns insufficient evidence twice. This is fresh retrieval/recovery coverage failure, unlike the successful saved-A proof-head pilot.
- **q133 — PASS.** The real trajectory eventually generates `H100` with `["griggs2024"]`; numeric binding is not applicable to its categorical answer and the existing scope/serialization checks pass.

The earlier paid ROUND2E.2 proof-head pilot validated the adapter on authenticated saved A context. This campaign measured fresh E2E behavior and exposed the remaining retrieval/geometry-delivery gap. No claim that the earlier proof-head result established E2E correctness is made.

## Budget readiness and enforcement

Reusable code remains in the existing [canonical runner](../../../wattbot/submission_run.py), [run budget](../../../wattbot/run_budget.py) and [CLI](../../../wattbot/cli.py). No research-directory inference implementation was added.

- **532 offline tests PASS**, zero failures, three existing scorer warnings; focused fiscal/checkpoint tests also passed. Final offline test log: [full_tests.log](./full_tests.log).
- Smoke and full share **one** new canonical allocation journal, with $2.50 working ceiling, $0.50 untouched reserve and $3.00 total authorization. The theoretical $29 worst-case forecast remains informational and is not required as an upfront campaign allocation.
- Every physical POST was preceded by fresh free authenticated account/key/route/price checks and historical-liability reconciliation. The original account balance was $3.347938215; $0.254160226 historical holds, $0.162631 historical uncertainty and $0.60 preexisting reserves remained held. No historical allocations were borrowed or reset.
- The existing durable transport reserves the individual request's bounded liability before POST under the canonical lock. Completed billed usage replaces that reservation; failed/unknown requests retain exposure and block further dispatch/resume. The next reservation must fit both remaining campaign working budget and verified account credit after historical holds plus the $0.50 campaign reserve.
- Smoke max12 and full max1268 are separately enforced, with a combined max1280. Existing two-native/two-proof limits remain unchanged. The fixed candidate/model/route/decoding/index/proof contract was frozen before paid calls. No algorithm was changed during inference.
- New tests cover shared spend across phases, pre-POST durable holds, insufficient-budget denial, reserve protection with low account credit, failed/unknown/incomplete response holds, route/price failure, phase caps, and immutable passed-smoke receipts on campaign resume.

## Actual accounting

- Smoke: **12 physical requests** = six native + six proof calls, **$0.015034696 billed**.
- Full: **0 requests, $0 billed, 0/317 completed**.
- Three second proof attempts were used under the existing policy (one for each diagnostic); **zero automatic HTTP/transport retries**.
- Every response is completed and confirms the approved exact DeepSeek model and Wafer serving provider. There are **zero reserved, failed, uncertain or unreconciled new charges**.
- Remaining nominal campaign working budget: **$2.484965304**; safety reserve: **$0.50 untouched**. This does not imply all nominal allowance is backed by spare account credit after other holds.
- Final authenticated account balance: **$3.332903519**. The **$0.015034696** credit decrease exactly matches all journaled billed usage. [ACCOUNT_AFTER.json](./ACCOUNT_AFTER.json).

Actual token/cache/latency fields and proof issues are saved per question in [CAMPAIGN_RESULT.json](./CAMPAIGN_RESULT.json); raw request/response artifacts and all reservations are in [the new canonical campaign journal directory](../backbone_api_budget/allocations/campaign_candidate20261116/).

## Durable outputs and resume

- [Smoke CSV — THREE diagnostic rows only](../../runs/campaign_20261116_candidate_smoke_v2/submission.csv).
- [Smoke checkpoints — three real completed diagnostic records](../../runs/campaign_20261116_candidate_smoke_v2/questions/).
- [Smoke gate review](../../runs/campaign_20261116_candidate_smoke_v2/smoke_review.json).
- [Prepared full run directory](../../runs/campaign_20261116_candidate_full_v2/). No full checkpoint manifest, full authorization or full CSV was created.
- [Campaign status](./status.json), [spending](./spending.json), [execution log](./campaign.log), [explicit authorization](./campaign_authorization.json).

The campaign ran in tmux session `wattbot_candidate_20261116` and exited after the failed-smoke gate. SSH/VS Code connection lifetime did not control the worker.

Exact resume command:

```bash
.venv/bin/python -m wattbot inference campaign --profile candidate --output outputs/runs/campaign_20261116_candidate_full_v2 --authorization outputs/research/candidate_campaign_20261116/campaign_authorization.json
```

**This command intentionally refuses full execution after revalidating the frozen failed-smoke review.** It does not retry the exhausted 12-request smoke or bypass its result. There is no authorized automatic path from this failed smoke to full inference. Fix/revalidate the live retrieval/packing integration offline before considering a newly authorized smoke; no additional paid call is being made now.

## Preservation and decision

All frozen execution source hashes stayed unchanged during paid inference. The candidate feature profile still exactly matches the paid pilot; scope selector C remains OFF. Active production experimental defaults remain OFF. The original 0.843 submission CSV, original317 checkpoints, frozen source index, Score.py, active production policy and historical ledgers have matching preservation hashes. No git add/commit/push/reset/clean, reindex, model/reranker change, Kaggle upload or production merge occurred.

**HOLD. A valid 317-row candidate submission is NOT ready.** This run stopped at the user's required safety gate, rather than spending on full inference after an observed smoke regression.
