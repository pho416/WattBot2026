# Collaborator handoff

## What works

- The `python -m wattbot` CLI and frozen profile validation.
- Native Kohaku retrieval and source-bound answer path when its pinned source,
  corpus, index and model cache are present.
- Optional native-first/proof-on-abstention routing as an explicit profile.
- Stage 8B A/B/C profiles, shared-evidence runner receipts and citation
  canonicalization on the originating workstation.
- Official CSV export and unchanged `Score.py` scoring.

## Which profile to use

The CLI defaults to `candidate` and keeps the baseline native prompt/context.
The canonical candidate's full final result includes its source-bound answer
head. `native_first_proof_on_abstention` is a separate opt-in route, not a new
default. `native_evidence_v1` and `native_evidence_prompt_v1` are experimental
and did not beat native-only A on the 12-question Stage 8B cohort; do not promote
them.

## Setup and execution

Create an environment with `pip install -e '.[test]'`, then run
`python -m wattbot --help` and `python -m wattbot inference --help`. Read the
root README for run-scoped prepare/dry-run/authorize/preflight/run/export
commands. Inference requires an explicit run authorization and verified assets;
these are not created by setup. Never print the provider key.

## External assets

A Git clone is insufficient for inference. Obtain the authorized 122 source PDFs,
matching metadata and parsed corpus, pinned Kohaku source, the exact compatible
native index, and the local Jina model snapshot. The native index currently
resides in ignored `outputs/research/backbone_duel_20261114/kohaku_index/` and
is about 907 MB. Detailed paths, checksums and rebuild requirements are in
`ASSET_MANIFEST.md`. The index, PDFs, caches, ignored historical runs, and local
`submission.csv` were not added to this commit.

## Known limits

- Stage 8B's 12-question A/B/C run is exploratory and exposed; A performed best
  on that cohort but does not establish generalization.
- The native-only A score is not the complete canonical candidate output.
- Source document/node authentication does not prove claim-level support.
- q085-style table-cell/header binding remains a known evidence limit unless
  authenticated geometry is present.
- Historical run protocols reference ignored paths and machine-specific assets;
  preserve them as immutable data and do not rewrite hashes to fit a new setup.

## Suggested work

Start by verifying asset hashes and running focused offline tests. Then improve
evidence completeness and authenticated table association before considering
any new generation prompt treatment. Keep baseline A and a fresh control cohort
frozen; evaluate only after predictions are immutable.
