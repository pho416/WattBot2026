# ONE canonical WattBot runner — preparation complete

The stable entrypoint is **`.venv/bin/python -m wattbot inference`**, implemented in the minimally extended original [submission_run.py](../../../wattbot/submission_run.py) and exposed by [cli.py](../../../wattbot/cli.py). It reuses `SubmissionKohakuWattBot`, `SubmissionNativeBudget`, `SubmissionProofCompletion`, native/proof replay, the existing source-bound verifier and submission serializer. New [run_budget.py](../../../wattbot/run_budget.py) provides an independently authorized allocation using the existing canonical journal/transport/lock. Reusable implementation stays under the main project; no research-directory inference runner was added.

The original 317-question trial was orchestrated by the same submission runner; completed OpenRouter recovery used [openrouter_resume.py](../../../wattbot/openrouter_resume.py), confirmed by the historical active-provider receipt. Earlier provider-specific compatibility modules and research scripts remain archival. The new CLI never calls the trial-specific exporter that can write the original root baseline.

## Profiles are configurations of ONE source

| Profile | Configuration | Interpretation |
| --- | --- | --- |
| baseline | [baseline.json](../../../configs/inference/baseline.json) | Frozen original feature policy on the current shared source; historical source/prediction artifacts are preserved, not re-executed or overwritten |
| control | [control.json](../../../configs/inference/control.json) | Exact A control flags from the real ROUND 2E.2 proof-head pilot |
| candidate | [candidate.json](../../../configs/inference/candidate.json) | Exact A + source geometry + operand-verification flags from that paid pilot |

Candidate flags:

```json
{
  "controlled_experiment": true,
  "source_span_selection": true,
  "evidence_complete_selection": false,
  "question_page_recovery": true,
  "operand_query_fallback": true,
  "scope_operand_selection": false,
  "source_operand_verification": true,
  "table_geometry_adapter": true
}
```

The constructor validates these dependencies. Feature equality against the actual paid-pilot policies is checked during preparation and by tests. CONTROL enables the same A dependencies but disables geometry and operand verification. Baseline keeps source-span selection on with the experimental flags off. All profiles instantiate the same `SubmissionKohakuWattBot`; they do not contain independent model or retrieval implementations. None of the profile files changes active production configuration.

## Executed offline engineering and validation

- **522 tests passed, zero failures, three existing scorer warnings in 48.14s**, including the previous 504 and 18 new canonical lifecycle tests. [Full test log](./full_tests.log).
- The first full-suite run overlapped model loading in the dry-run, causing the existing five-second subprocess diagnostic to time out. The suite passed when run separately; no transport timeout or production behavior was changed.
- Full and smoke **canonical dry-runs PASS**, zero API calls. Their source/profile/index/limit compatibility digests match.
- All **317 input IDs**, original order, questions and units were checked; the test input contains no answers. All 317 historical predictions passed current source/citation/URL/schema serialization checks. They were read for validation, not imported into the new run as new predictions.
- The three frozen real paid-model proofs were re-evaluated with existing numeric/source checks and actual request-limit guards. The q222 prepared request is 161,570 bytes, below 512,000; all three retained context receipts pass. This does not claim that every future prompt for all 317 questions will fit; live oversize checks reject before dispatch.
- The native embedding/search path executed locally using existing offline weights, a deterministic query-only recovery primitive and a temporary copy of the frozen index; **27 packets** were returned. No native LLM planner, synthesis or paid proof was called. This is a dependency/retrieval dry-run, not a new end-to-end answer-accuracy result.
- Checkpoint tests verify skip/reuse, tamper rejection, missing-checkpoint detection, crash adoption via integrity sidecars, and repeated run-specific CSV export. A completed checkpoint is skipped before `bot.answer`; completed requests for a partially interrupted question replay only when exact request/response/usage hashes match.
- Run-specific exports preserve official schema, citation IDs, pinned URLs, supporting quotes and all original columns. The canonical loop uses a temporary authenticated index copy, never opens the frozen native index through the writable upstream store, and writes submission output only under its own run directory.
- A disabled authorization template was passed through the canonical `preflight` action and rejected **before** credentials, GETs, allocation creation or dispatch. Expected rejection log: [draft_authorization_rejection.log](./draft_authorization_rejection.log).

Executed commands:

```bash
OPENROUTER_API_KEY='' OPENAI_API_KEY='' MODELAPI_API_KEY='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q
OPENROUTER_API_KEY='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m wattbot inference dry-run --profile candidate --cohort full --output outputs/runs/round2e2_candidate_317
OPENROUTER_API_KEY='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m wattbot inference dry-run --profile candidate --cohort smoke --output outputs/runs/round2e2_candidate_smoke
```

Receipts: [full dry-run](../../runs/round2e2_candidate_317/offline_validation.json), [smoke dry-run](../../runs/round2e2_candidate_smoke/offline_validation.json), [source-change manifest](./SOURCE_CHANGE_MANIFEST.json), [preservation](./PRESERVATION_RESULT.json).

## Fixed model, request and budget guards

Unchanged approved model: `deepseek/deepseek-v4.1-flash-1017`, Wafer only, temperature 0, reasoning disabled, no provider/model fallback. Input/output ceilings: $0.038/M and $0.500/M. Context ceiling 1,048,576, serialized request-byte ceiling 512,000, deadline 120s. Native output maximum 4,096; proof output maximum 8,192.

At most two native planner/synthesis physical calls and two proof physical calls per question. A retrieval fallback does not call an additional LLM planner. Every physical request is reserved durably before dispatch. Any unknown charge, failed response, changed hash, unsupported route or expired preflight stops the run. There is no automatic transport/unknown-charge retry. The per-question and allocation counters include every request actually dispatched, including a failed one. Exact successful replay does not spend again.

A run requires a NEW explicit authorization bound to the output path, protocol hash, exact IDs, model/route/limits, dollar ceilings and maximum request count. Prepared templates have `authorized=false` and grant nothing. New allocations live under the existing canonical accounting directory and lock; no historical ledger is reset, widened or overwritten. Live preflight checks actual key/account credit, route parameters/pricing, historical liabilities/reserves, current worker ownership and source/configuration hashes. It expires after one hour; a resume refresh accounts for this run's already-billed charges.

A full candidate run additionally requires a successful matching **real end-to-end smoke** receipt and its genuine checkpoint/call receipts. The prior successful proof-head pilot and these offline dry-runs cannot satisfy that gate.

## Strict forecast

| Scope | Native maximum | Proof maximum | All physical requests maximum | Strict inference-cost bound | Rounded working cap | Untouched reserve | Required total allocation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Three-question E2E smoke | 6 | 6 | **12** | **$0.274071552** | $0.28 | $0.05 | **$0.33** |
| Full 317 candidate | 634 | 634 | **1,268** | **$28.960227328** | $28.97 | $0.05 | **$29.02** |

A native request costs at most `(512000+8192)*0.038/1e6 + 4096*0.500/1e6 = $0.021815296`. A proof request bound is the same input ceiling plus 8,192 output tokens: `$0.023863296`. Full strict bound: `634*(0.021815296+0.023863296) = $28.960227328`. All requests are pessimistically charged at their complete byte/output ceilings; no cache discount or speculative typical token ratio is used.

This is deliberately larger than the seven-call pilot's $0.010882240 bill, because that pilot reused retrieval and native traces and received cache hits. It cannot provide a full end-to-end worst-case guarantee. The new quota is an enforced maximum reservation forecast, not expected spend and not guaranteed successful completion. The process may halt safely on invalid context, response, source or unknown billing. [Exact forecast JSON](./REQUEST_AND_COST_FORECAST.json).

## Future commands — blocked until separately authorized

The exposed diagnostic cohort is fixed to q222, q243 and q133. It is not independent validation. Following a new explicit $0.33/12-request smoke authorization, materialize the corresponding `authorization.json` from its disabled draft with the real user confirmation:

```bash
.venv/bin/python -m wattbot inference preflight --profile candidate --output outputs/runs/round2e2_candidate_smoke --authorization outputs/runs/round2e2_candidate_smoke/authorization.json
.venv/bin/python -m wattbot inference smoke --profile candidate --output outputs/runs/round2e2_candidate_smoke --authorization outputs/runs/round2e2_candidate_smoke/authorization.json
```

Following successful matching smoke, sufficient verified credit, and a NEW $29.02/1,268-request full authorization including the smoke receipt path/hash:

```bash
.venv/bin/python -m wattbot inference preflight --profile candidate --output outputs/runs/round2e2_candidate_317 --authorization outputs/runs/round2e2_candidate_317/authorization.json
.venv/bin/python -m wattbot inference run --profile candidate --output outputs/runs/round2e2_candidate_317 --authorization outputs/runs/round2e2_candidate_317/authorization.json
```

Resume by repeating the exact same `run` command and directory. It verifies and skips completed checkpoints; it replays completed calls for an interrupted question before new requests. Changed source/configuration/inputs/checkpoints reject resume. Unknown charges and unresolved locks require reconciliation, never blind retries or ledger deletion. After one hour, repeat the same free preflight first. Completed export can be revalidated without new inference:

```bash
.venv/bin/python -m wattbot inference export --profile candidate --output outputs/runs/round2e2_candidate_317
```

Full output is exclusively [this run's submission.csv](../../runs/round2e2_candidate_317/); the original root baseline is never an export destination. No Kaggle action is implemented here.

## Is it safe to authorize the full run now?

**Not yet.** Engineering preparation and offline gates pass, but the paid ROUND 2E.2 result measured a proof head on saved A context. The fixed fresh end-to-end smoke has not been run, and this task authorizes no paid calls. Full dispatch is intentionally gated on that smoke. A separate current credit/route check and new funding authorization are also absent; the last verified account balance ($3.347938215 after the pilot) cannot cover the strict $29.02 allocation after historical holds. No live credit was queried in this offline preparation.

The next bounded action to consider authorizing is the fixed **three-question E2E smoke**, with a strict $0.33 total allocation and 12-call ceiling. It uses this same runner and source; no new research runner is needed. There is no claim of independent accuracy or permission for full inference.

## Preservation

The original 0.843 baseline CSV, all 317 checkpoints, frozen index, Score.py, active policy and all historical ledgers have matching before/after hashes. All active experimental production flags remain OFF. No git add/commit/push/reset/clean, broad refactor, paid inference, corpus reindex, model download or Kaggle submission occurred. Only the existing CLI/runner were extended; reusable budgeting, frozen profiles, tests and documentation were added to the main project. Logs and receipts reside here.
