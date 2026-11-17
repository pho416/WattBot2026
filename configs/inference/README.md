# Canonical WattBot inference

Use **`python -m wattbot inference`** for new runs. The implementation is the extended original [submission runner](../../wattbot/submission_run.py), using the existing `SubmissionKohakuWattBot` native/proof classes, replay journals and [submission serializer](../../wattbot/submission_csv.py). [RunBudget](../../wattbot/run_budget.py) supplies a separately authorized allocation under the existing canonical budget directory/lock. Historical trial, provider-recovery and research scripts remain archival; new runs do not call their trial-specific export or create another inference implementation.

## Frozen profiles of the same source

| Profile | Purpose | A operand follow-up | Geometry | Operand verification | C scope selector | Evidence ordering | Semantic question requirements | Semantic evidence chains |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [baseline](./baseline.json) | Original feature policy on current shared source; original source snapshots and predictions remain preserved | OFF | OFF | OFF | OFF | OFF | OFF | OFF |
| [control](./control.json) | Reproduce the paid pilot's A control configuration | ON | OFF | OFF | OFF | OFF | OFF | OFF |
| [candidate](./candidate.json) | Exact paid ROUND 2E.2 candidate dependencies | ON | ON | ON | OFF | OFF | OFF | OFF |

Candidate and control both require `controlled_experiment`, `source_span_selection`, `question_page_recovery` and `operand_query_fallback` true. `evidence_complete_selection` and `scope_operand_selection` are false. Only candidate enables `source_operand_verification` and `table_geometry_adapter`. Baseline retains `source_span_selection=true` with the experimental flags off. These files are explicit profiles, **not an activation of the active production policy**. Each prepared run freezes its own resolved policy and all source/PDF/index/input hashes.

`question_requirement_planning` is an explicit top-level opt-in for the new question-only semantic contract. It is OFF in all three profiles. Opting in requires a caller-injected, separately authorized structured model backend; no default call is added. Its output is not yet consumed by retrieval or proof generation.

`semantic_evidence_chains_enabled` is a separate opt-in diagnostic, OFF in all three profiles and independent of both `evidence_ordering` and `question_requirement_planning`. If it is enabled without a typed, question-matched Step 1 contract, canonical output contains an `UNASSESSED` receipt. Step 2 diagnostics never change proof prompts, verifier decisions, answers, citations, or abstention behavior. No semantic assessor is configured by default.

The approved model is `deepseek/deepseek-v4.1-flash-1017` on Wafer. Both stages retain temperature 0, disabled reasoning, no provider/model fallback, 1,048,576 context limit, 512,000 request-byte limit and 120-second deadline. Native output is capped at 4,096 tokens, proof output at 8,192. At most two native and two proof physical calls per question are permitted. Price ceilings are $0.038/M input and $0.500/M output. Cache discounts are never assumed in the budget.

Evidence ordering is an explicit top-level feature flag and is OFF in all three current profiles. It may be turned on only in a controlled profile and a newly frozen run; this change does not activate it for production or authorize inference.

## Prepare and dry-run (no paid calls)

From the repository root:

```bash
.venv/bin/python -m wattbot inference dry-run --profile candidate --cohort full --output outputs/runs/round2e2_candidate_317
.venv/bin/python -m wattbot inference dry-run --profile candidate --cohort smoke --output outputs/runs/round2e2_candidate_smoke
```

`prepare` freezes question-only inputs, configuration, source hashes and a **disabled** authorization template. `dry-run` also authenticates/serializes the 317 historical predictions without copying them into the new run, rechecks the three real paid proof/context receipts, exercises checkpoint/crash-adoption/resume, and performs local native retrieval with API dispatch forbidden. Native retrieval uses a temporary copy of the frozen index and existing offline embedding weights. It is not a new model answer or an end-to-end accuracy measurement.

The smoke cohort is fixed to exposed development q222/q243/q133. It is an operational/regression diagnostic, not independent validation. No hidden or protected answer bank is put into inference.

## Future end-to-end smoke (requires NEW explicit authorization)

After an explicit authorization for the **$0.28 working / $0.33 total / 12-call** smoke, materialize its run-specific `authorization.json` from the disabled template, recording the real user confirmation. Do not mark the draft authorized without that instruction.

```bash
.venv/bin/python -m wattbot inference preflight --profile candidate --output outputs/runs/round2e2_candidate_smoke --authorization outputs/runs/round2e2_candidate_smoke/authorization.json
.venv/bin/python -m wattbot inference smoke --profile candidate --output outputs/runs/round2e2_candidate_smoke --authorization outputs/runs/round2e2_candidate_smoke/authorization.json
```

This invokes fresh native planner, retrieval, synthesis, A recovery when needed, geometry and proof verification through the existing bot. It does not substitute saved native traces, offline proofs or paid pilot answers. A generated unresolved source proof becomes an explicit abstention; transport, budget, context or malformed-response errors halt instead of becoming guessed answers.

## Future full run (requires NEW explicit authorization and matching successful E2E smoke)

Strict worst-case quota: **1,268 physical requests; $28.960227328 inference bound; $28.97 working + $0.05 reserve = $29.02 total allocation**. This pessimistic bound funds every native/proof request at maximum serialized byte and output limits; actual spend may be much lower. It is not a forecast of likely spend or guaranteed successful completion.

After the smoke, the full authorization must include its exact `smoke_receipt` path and SHA-256. Full candidate dispatch checks smoke source/profile/index/limits compatibility, real checkpoint/call receipts, current credit after historical liabilities/reserves, approved route/pricing, source hashes and the separate run allocation. Historical ledgers are not reset, reused or widened.

```bash
.venv/bin/python -m wattbot inference preflight --profile candidate --output outputs/runs/round2e2_candidate_317 --authorization outputs/runs/round2e2_candidate_317/authorization.json
.venv/bin/python -m wattbot inference run --profile candidate --output outputs/runs/round2e2_candidate_317 --authorization outputs/runs/round2e2_candidate_317/authorization.json
```

Resume with the **same run command and output directory**. Completed checkpoints are verified and skipped; exact completed native/proof requests for an interrupted question replay from the durable journal before any new physical call. A completed checkpoint saved just before a crash can be adopted only with its matching integrity sidecar. Changed source/config/input/checkpoint/request hashes reject resume. Unknown charges and unresolved locks halt for reconciliation; never delete ledgers or blindly release a live/stale lock. Preflight expires after one hour; rerun the same free preflight command when needed. It accounts for already billed calls on resume.

Each run writes only its own `questions/`, manifests and `submission.csv`. A completed run can revalidate/export without inference:

```bash
.venv/bin/python -m wattbot inference export --profile candidate --output outputs/runs/round2e2_candidate_317
```

The original root submission, original trial checkpoints, original index, scorer and historical accounting are not export destinations. There is no Kaggle submission action in this CLI.
