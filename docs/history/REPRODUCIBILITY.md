# Reproducibility

## Environment

Use Python 3.11+ and install the declared project/test dependencies:

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -e '.[test]'
& $py -m wattbot --help
```

The package metadata does not vendor the Kohaku repository or the Jina model
weights. The native runtime resolves a source checkout and requires local assets;
`wattbot kohaku-check --reference <checkout> --output <fresh-output>` checks the
pinned source/dependency/import boundary without model download or inference.
The project source pin is in `wattbot/backbone_protocol.py`. Do not install
upstream setup scripts blindly; provision the runtime dependencies declared by
the pinned source and verify them locally.

## Input and index identity

The canonical run validates its frozen question protocol, profile, corpus
hashes, source PDFs, retrieval index and scorer identity. The source files are
not in Git. A normal clone therefore cannot load the historical run until the
authorized external source corpus, parsed files, BM25 index, Kohaku index,
Jina cache and required historical protocol are supplied. See
`ASSET_MANIFEST.md` for exact local paths and observed fingerprints.

The existing native index is at
`outputs/research/backbone_duel_20261114/kohaku_index`; its manifest says 122
documents, upstream commit `f3d27c8d24616b75508795766355632640979e5b`, and Jina
revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`. `outputs/` is ignored, and
the index is not included in the repository. Historical protocols bind the
index and source files to exact hashes. Do not replace it in-place.

## Offline validation and evaluation

`python -m pytest ...` runs local tests. `python -m wattbot smoke --output ...`
checks offline wiring with the assets present. Neither operation measures paid
model answer quality. The official scorer is the unchanged root `Score.py`; its
input is the authorized solution CSV and the frozen prediction CSV. Score only
after immutable prediction artifacts are written and hashed. Never load
development labels into retrieval or generation.

The Stage 8B A/B/C run is reproducible only with its frozen ignored run folder,
shared retrieval packets, prompt receipts, responses, and scorer identity. Its
outputs were not committed. The compact measurement and limits are recorded in
`RESEARCH_PROGRESS.md`; no model responses can be recreated from those summaries.

## Limits

- `candidate` is the current CLI default, but it is not Stage 8B's native-only A
  condition as a complete output pipeline: candidate also applies its configured
  source-bound answer head.
- The native-first profile is opt-in and not production-promoted.
- Development results are exposed, small-cohort evidence, not full competition
  generalization.
- The 12-question Stage 8B score comparison does not independently validate
  claim-level source support.
- Provider credentials, account state and cost journals are machine/account
  specific and cannot be recreated from Git.
