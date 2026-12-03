# WattBot2026

WattBot answers scientific questions using KohakuRAG retrieval over a fixed PDF
corpus, native model generation, source-aware validation, and the official CSV
contract. The repository also preserves earlier retrieval and answer-head
experiments. No result from the exposed development cohorts establishes full
competition generalization.

## Current baseline and experiments

The Stage 8B native-generation A/B/C pilot used the same question and retrieval
evidence in all arms. Its native-only A control scored 11/12 answers, citation
F1 0.8667, and official score 0.910833. Evidence-locator B and evidence-plus-
prompt C each scored 9/12, citation F1 0.7222, and official score 0.756944.
Retain A as the native-generation control. B and C remain opt-in experiments and
are not promoted.

The current CLI still defaults to `candidate`. Its native context and prompt
remain in baseline mode; the Stage 8B locators and additional instructions are
only selected by the explicit B/C profiles. The canonical `candidate` path also
runs its configured source-bound answer head, so its final output is not the
same as Stage 8B's native-only A result.

The opt-in `native_first_proof_on_abstention` profile preserves a valid,
nonblank native answer and calls the existing Scientific Proof path only after a
native abstention. It is separate from the preferred Stage 8B native-generation
control and is not the default. `semantic_candidate`, `proof_only`, and related
profiles are experimental and remain available for reproducibility.

```text
canonical candidate: retrieval -> native answer -> configured source-bound proof -> export
native-first opt-in: retrieval -> native answer ->
  accepted native answer OR proof only after explicit native abstention -> export
Stage 8B A/B/C: shared retrieval -> one native-only answer per arm; no proof calls
```

See [Architecture](docs/ARCHITECTURE.md), [Research progress](docs/RESEARCH_PROGRESS.md),
and the [asset manifest](docs/ASSET_MANIFEST.md) before running anything.

## Windows setup

Python 3.11 or newer is required. The project dependencies and optional test
dependency are declared in `pyproject.toml`. The pinned Kohaku source checkout,
PDF corpus, native index, and local embedding snapshot are external runtime
assets; a Git clone by itself is not a complete inference environment.

```powershell
Set-Location (git rev-parse --show-toplevel)
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install --upgrade pip
& $py -m pip install -e '.[test]'
& $py -m wattbot --help
& $py -m wattbot inference --help
```

Provide `OPENROUTER_API_KEY` in the current PowerShell process only when an
authorized provider operation requires it. Do not put credentials in source,
reports, or committed `.env` files. The environment check reports key presence
without printing its value:

```powershell
& $py -m wattbot inference-environment
```

## Assets and indexes

The active canonical Kohaku path expects the pinned Kohaku source at commit
`f3d27c8d24616b75508795766355632640979e5b`, the 122-document source corpus, the
frozen native KVault index under
`outputs/research/backbone_duel_20261114/kohaku_index`, and the local
`jinaai/jina-embeddings-v3` snapshot at revision
`ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`. These are ignored/external assets.
The current native index occupies about 907 MB; source PDFs occupy about 319 MB.
Exact files, sizes, hashes to check, compatible loading, and rebuild prerequisites
are in [ASSET_MANIFEST.md](docs/ASSET_MANIFEST.md).

The sparse BM25 index at `indexes/bm25` and BGE dense index at
`indexes/phase2/bge` support other repository paths; they are not substitutes for
the pinned Kohaku native index. Do not mix indexes with a different corpus
fingerprint or upstream commit.

For a new corpus download, first inspect metadata without network access, then
download only if the dataset terms and workspace policy permit it:

```powershell
& $py .\download_corpus.py --metadata data\raw\metadata.csv --out data\papers --dry-run
# Download is an explicit separate operation:
& $py .\download_corpus.py --metadata data\raw\metadata.csv --out data\papers
```

`python -m wattbot parse` and `python -m wattbot index` build the repository's
parsed corpus and BM25 index. The native Kohaku KVault build routine is
`wattbot.kohaku_live.prepare(root, reference, output)`; there is no dedicated
public CLI subcommand for that build. It requires the pinned source, all source
PDFs, parsed/index inputs, and the exact local Jina snapshot. See the manifest
before attempting a rebuild. No assets are downloaded automatically by the
inference loader.

## Offline checks

Use the focused test set below for the current native, routing, export, and
Stage 8B runner contracts. These commands do not invoke a provider:

```powershell
& $py -m pytest -q tests\test_native_evidence_first.py tests\test_stage8c_abc_runner.py tests\test_canonical_inference.py tests\test_kohaku_production.py tests\test_submission.py
& $py -m wattbot smoke --output outputs\research\collaborator_smoke_YYYYMMDD
```

The smoke command uses local retrieval and cached assets. It is a wiring check,
not an answer-quality evaluation. Choose a fresh output directory each time;
the command refuses to reuse an existing smoke directory. `--help` is
authoritative if options differ from these examples.

## Native inference and submission export

Inference is run-scoped and requires a fresh protocol, explicit run-specific
authorization, current preflight, and single-writer ownership. Preparing or
dry-running does not authorize spending. The example below shows the real CLI
sequence; supply a new run path and a budget that has been separately approved.
The full cohort is the competition question set, so protect predictions and
follow competition rules.

```powershell
$run = 'outputs\runs\candidate-full-YYYYMMDD'
$auth = Join-Path $run 'authorization.json'
& $py -m wattbot inference prepare --profile candidate --cohort full --output $run
& $py -m wattbot inference dry-run --profile candidate --cohort full --output $run
# Authorize only after the protocol, budget, provider route, and single-writer checks are reviewed.
& $py -m wattbot inference authorize --profile candidate --cohort full --output $run `
  --authorization $auth --maximum-actual-spend-usd '<approved-cap>' `
  --confirmation '<explicit approval text>' --ownership-confirmation '<single-writer confirmation>'
& $py -m wattbot inference preflight --profile candidate --cohort full --output $run --authorization $auth
& $py -m wattbot inference run --profile candidate --cohort full --output $run --authorization $auth
& $py -m wattbot inference export --profile candidate --cohort full --output $run
```

For the optional native-first policy, replace `candidate` with
`native_first_proof_on_abstention`. `native_evidence_v1` and
`native_evidence_prompt_v1` are distinct opt-in profiles; they do not change the
default. Do not use development labels in inference. Do not treat old receipts or
this documentation as spending authorization.

The export action writes the production-compatible CSV from the selected run.
For a completed development evaluation, use the unchanged scorer with its real
solution and prediction CSVs:

```powershell
& $py .\Score.py .\path\to\authorized_solution.csv .\path\to\submission.csv
```

The Stage 8B run and score receipts are under
`outputs/research/stage8c_fresh_abc/runs/run_stage8c_abc_20261120T172445Z_703a1ca2`.
The `outputs/` tree is ignored and is not part of a normal Git clone; compact
results are summarized in `docs/RESEARCH_PROGRESS.md`.

## Research and reproducibility

- [Architecture](docs/ARCHITECTURE.md)
- [Research progress and measured results](docs/RESEARCH_PROGRESS.md)
- [Assets and index inventory](docs/ASSET_MANIFEST.md)
- [Reproducibility](docs/REPRODUCIBILITY.md)
- [Next steps](docs/NEXT_STEPS.md)
- [Collaborator handoff](docs/COLLABORATOR_HANDOFF.md)

Large outputs, PDFs, indexes, model caches, virtual environments, and credentials
are intentionally not committed. Check these files before assuming a collaborator
can reproduce an inference run.
