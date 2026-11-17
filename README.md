# WattBot

One codebase in `wattbot/`, one CLI: `python -m wattbot`.
The current primary path is provisional native KohakuRAG retrieval/synthesis with
a source-bound Decimal/unit proof head, conservative categorical scope fallback
and lossless answer serialization. The previous hybrid pipeline remains a control.
Invalid model JSON/API failures stop execution; they are not scientific NA answers.

## Current Linux production and measured results

Only the Linux workspace is authorized for future paid WattBot evaluations.
Windows is a frozen backup; stopped Windows workers must not run concurrently.
The single global OpenRouter authorization is $2.00 with a $0.20 reserve, including
existing accounted spending. Historical $5 examples below grant no new budget.
Do not rebuild the existing 122-PDF indexes or rerun completed paid predictions.

The original 18-question confirmation is complete: PaperQA2 and Kohaku both reach
10/18 correctness, official score 0.594074 and Citation F1 0.637037. Kohaku is the
provisional engineering choice on lower measured cost/latency, not a proven
accuracy winner. Two disjoint fresh eight-question production cohorts each reach
5/8 correctness; 90%+ is not achieved. Blind PDF-table augmentation does not
improve correctness and lowers Citation F1, so it remains experimental/off.

See [implementation, official results and accounting](outputs/research/linux_migration_20261115/WATTBOT_IMPLEMENTATION_RESULTS.md)
and [current source-native implementation/results](outputs/research/linux_migration_20261115/source_native_integration/SOURCE_NATIVE_RESULTS.md).
The latest source-bound policy is
[production_selection.json](outputs/research/linux_migration_20261115/source_native_integration/production_selection.json).
The new disjoint production sample reaches 7/8 correctness, official 0.90625 and
Citation F1 1.0. A subsequent exposed source-scope recovery and lossless identifier
ablation reaches 8/8; it is not independent evidence of 90%+ general accuracy.
The duplicate mandatory evidence-schema head regresses 7/8 to 3/8 and stays off.
Production reuses pinned TAGOP span grouping and FinQA row rendering helpers,
not their trained models. Native hierarchy recovery, exact request-rate evidence,
Decimal precision and concise source-supported identifiers address measured failures.
CPU/offline execution selects the existing Jina dynamic-code cache automatically;
no GPU allocation, model download or index rebuild is required.

Score the completed frozen run without new API calls:

```bash
.venv/bin/python -m wattbot production-evaluate \
  --output outputs/research/linux_migration_20261115/source_native_integration/fresh_production
```

New evaluations require a question-only permitted-development freeze and current
source/provider/ownership receipts. Unknown charges halt; exact completed orphan
responses are reused only when their request identity is unchanged. Never print
the credential, reset accounting or access locked/frozen evaluation labels.
Historical run authorizations bind their original source snapshots and must not
be silently rewritten after code changes. New inference uses `production-run`
with a newly frozen protocol, the current policy and canonical global guard.

## Historical control/reference commands — not current authorization

The preserved Windows/control examples below describe earlier research. Do not
execute them on the backup or treat their budget flags as spending permission.

Use the existing environment; no model download or index rebuild is needed:

```powershell
cd E:\WattBot2026
$py = '.\.venv-phase2\Scripts\python.exe'
& $py -m wattbot --help
```

Run the frozen 16-question **development** benchmark (paid, only when you choose to run):

```powershell
# OPENROUTER_API_KEY must be available in THIS PowerShell process.
# If saved as a Windows user environment variable, import it without displaying it:
if (-not $env:OPENROUTER_API_KEY) {
  $env:OPENROUTER_API_KEY = [Environment]::GetEnvironmentVariable('OPENROUTER_API_KEY', 'User')
}
if (-not $env:OPENROUTER_API_KEY) { throw 'Set OPENROUTER_API_KEY in this PowerShell session first.' }

& $py -m wattbot run `
  --benchmark outputs/core_v2/working_v1 `
  --output outputs/benchmark `
  --model deepseek/deepseek-v4.1-flash-1017 `
  --max-dollars 5 --approve-spend 5 --max-calls 48

if ($LASTEXITCODE -eq 0) {
  & $py -m wattbot evaluate --benchmark outputs/core_v2/working_v1 --run outputs/benchmark
}
```

The cap includes one public model-catalog request and at most 47 model requests;
zero retries. Each question permits at most two evidence/recovery generations.
Current pricing is checked before completion requests; provider price ceilings,
byte/token bounds and durable reservations enforce the cap. A missing/unsupported
model, unverified price, uncertain charge or operational failure halts the run.
Use `--resume` with the identical command/configuration after a clean interruption.
Failed/unknown requests require reconciliation; they are never automatically retried.
A pre-existing output directory requires `--resume`; it is never overwritten.

Results: `submission.csv`, `questions/*.json`, raw `request-*`/`response-*`,
`requests.json`, `configuration.json`, and post-run `evaluation.json`.
Evaluation uses the unchanged official `Score.py` on selected development IDs only.
Locked development and frozen validation are excluded from inference/evaluation.

Generate the full 317-question competition submission through the same pipeline:

```powershell
# Choose and explicitly approve a separate submission budget before executing.
# Set $SubmissionBudget yourself; a full run can require 634 model calls.
& $py -m wattbot submit --output outputs/submission `
  --model deepseek/deepseek-v4.1-flash-1017 `
  --max-calls 635 --max-dollars $SubmissionBudget --approve-spend $SubmissionBudget
```

Offline verification (no API calls):

```powershell
& $py -m pytest tests -q
& $py -m wattbot smoke --output outputs/smoke
```

The smoke uses actual cached BM25/BGE/FAISS/cross-encoder retrieval and a narrow
local literal extractor over an original source statement. It verifies wiring,
provenance, calculations and serialization; it does not measure LLM accuracy.
Native PDF extraction/rendering is available for targeted recovery. Paid vision
is disabled. Commands `parse`, `index`, `query` and `download` use the same CLI.
Install a new environment with `pip install -r requirements.txt` if needed.

Consolidation removed `experiments/` and its runners, legacy phase modules,
alternate retrieval orchestration, old answer normalization/generation, obsolete
tests, duplicate phase plans, root downloader, temporary scripts and generated
package metadata. Useful Core V2 and transport tests now live under `tests/`.
No parallel Phase C inference remains; historical scored outputs remain available.

Original datasets/PDFs, indexes/model caches, official scorer, split/locked
manifests, research provenance and historical benchmark/checkpoint outputs remain
in place. Historical `phase2` cache paths and `outputs/core_v2/working_v1` are kept
as artifact locations, not runnable architectures. Research documents are dated
historical findings; this README defines current commands.
An external recovery snapshot was saved before deleting old implementations:
`C:/Users/tribu/AppData/Local/Temp/vscode-agent-codex-sandbox-x3cdBW/WattBot-before-consolidation.zip`.

The interrupted historical `outputs/core_v2/live_comparison_v1/paired` ledger has
one reserved request with unknown outcome/cost. It is preserved and must be
reconciled before treating any earlier comparison as complete.

Redundant standalone preflight/smoke receipts and old pytest XML were removed. Current checks are outputs/test_results.xml and
outputs/smoke/receipt.json; outputs/cleanup_receipt.json lists removed check files.
