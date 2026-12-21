# Asset manifest

Inventory from the Windows workspace on 2026-11-21. Sizes are local observed
bytes and may change only when assets are deliberately replaced. Dataset,
index, cache and `outputs/` paths are ignored and must be obtained separately.

| Asset | Location | Size | Git status | Required for | How to obtain |
|---|---|---:|---|---|---|
| WattBot source and scorer | repository root (`wattbot/`, `Score.py`, `pyproject.toml`) | source | tracked | Code, CSV export, scoring | Clone repository |
| Competition metadata/questions/labels | `data/raw/` | 7 files, 381,628 B | ignored | Corpus metadata, allowed development evaluation; labels only after freeze | Obtain from the authorized WattBot2026 competition data package; keep outside Git |
| Canonical source PDFs | `data/papers/*.pdf` | 122 PDFs, 318,931,345 B | ignored | Native retrieval, source verification, rebuilding | Authorized corpus bundle or `scripts/download_corpus.py` (or `python -m wattbot download`) using `data/raw/metadata.csv`; verify against the parse/source manifest |
| Parsed corpus and source manifest | `data/processed/` | 2,463 files, 93,989,382 B | ignored | `Corpus.load`, BM25 build and native index rebuild | Rebuild with `python -m wattbot parse`; preserve `parse_manifest.json` and compare source hashes |
| BM25 sparse index | `indexes/bm25/` | 7 files, 23,871,470 B | ignored | `Corpus.load`, sparse retrieval and native index preparation | Rebuild with `python -m wattbot index --chunks data/processed/chunks.jsonl --output indexes/bm25` |
| Kohaku native KVault index | `outputs/research/backbone_duel_20261114/kohaku_index/` | 135 files, 906,621,758 B (includes a preserved DB backup) | ignored | Current canonical Kohaku loading; the historical trial protocol hashes the full directory | Prefer an authorized, compatible frozen bundle. Verify `manifest.json` and `native.db`; see rebuild notes below |
| Kohaku index manifest | `.../kohaku_index/manifest.json` | 14,342 B; SHA-256 `33b17c7e0e8c75550b83f855e3d6ca671eae12729f1d012be0dfa67044aa180f` | ignored | Confirms 122 documents, upstream commit, 1024 dimensions, Jina averaged paragraph embeddings, and source fingerprints | Included in the matching index bundle |
| Kohaku KVault database | `.../kohaku_index/native.db` | 458,162,176 B; SHA-256 `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14` | ignored | Native retrieval | Included in the matching frozen index bundle |
| Pinned Kohaku source | `references/upstream/kohakurag` resolves locally to `outputs/research/linux_migration_20261115/upstream/kohaku` | source checkout | external/ignored output-backed link | Kohaku runtime, index creation | Clone `https://github.com/Kohaku-Lab/KohakuRAG.git` and checkout `f3d27c8d24616b75508795766355632640979e5b`; verify `wattbot/backbone_protocol.py` pin |
| Jina embedding model cache | `data/phase2/models/hub/models--jinaai--jina-embeddings-v3/` | part of 1,388,851,279 B HF hub cache | machine-local ignored | Native query embedding and native index rebuild | Obtain the exact model snapshot/revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6` under the applicable model license; runtime is offline and does not implicitly download |
| Other phase-2 model cache | `data/phase2/models/` (`exports`: 182,793,113 B; `hf_native`: 556,705 B; `hub`: 1,388,851,279 B) | 1,572,203,456 B total | ignored | Other dense, reranking and historical experiment paths; not all are needed for the current Kohaku native index | Use the model IDs/revisions in the asset manifests for the specific path; no cache belongs in Git |
| BGE dense index | `indexes/phase2/bge/` | 4 files, 104,953,631 B | ignored | Optional dense-retrieval paths, not a replacement for Kohaku KVault | Rebuild only for a separately selected dense-retrieval experiment |
| Frozen protocols, predictions and provider receipts | `outputs/` | varies; includes the Stage 8B run | ignored | Exact historical replay and accounting | Preserve/share through approved private research storage; never force-add to Git |
| Python environments and caches | `.venv/`, `.venv-kaggle/`, `.step5-local-env/`, `.pytest_cache/`, model caches | machine-dependent | ignored or local-only | Local execution | Recreate Python environment from `pyproject.toml`; obtain licensed external model assets separately |
| Credentials | process environment / approved secret store | n/a | never commit | Provider calls only | Issue credentials through the provider's approved mechanism; never place in `.env` or receipts |

## Frozen-index identity and loading

The frozen Kohaku index manifest identifies upstream commit
`f3d27c8d24616b75508795766355632640979e5b`, 122 documents, 1024-dimensional
`jinaai/jina-embeddings-v3`, and averaged paragraph embeddings. Its source corpus
fingerprints are `chunks=190cc354f42ae1cdc2513cda82b660df311723ba0c92b3392883c1d91ca98f1d`
and `parse_manifest=34ef612128be4334b1249eaefc77eefb4318af61c007de24c81b58e295514c32`.
The historical canonical protocol under `outputs/submission/trial_01/` also
binds source files and index files by hash. Copy the exact authorized protocol,
corpus, index and cache into their expected relative locations; do not edit old
protocols to accept a different index. Otherwise create a new run protocol after
validating a compatible fresh index.

## Rebuilding

The supported sparse preprocessing commands are `python -m wattbot parse` and
`python -m wattbot index`. The native KVault builder is the existing
`wattbot.kohaku_live.prepare(root, reference, output)` function. It reuses
`Corpus.load`, checks source PDF hashes, invokes the pinned Kohaku
`DocumentIndexer`, and writes the KVault database, per-document checkpoints,
parse receipts and manifest. It requires all 122 PDFs, the parsed corpus/BM25
inputs, pinned Kohaku source, and the local Jina snapshot. There is no separate
documented public `wattbot index-kohaku` CLI command. Rebuilding is costly and
was not performed for this handoff.

The historical native index directory contains backup and diagnostic files in
addition to `native.db`; full historical replay requires the exact directory
because the frozen protocol includes its files in integrity validation. Do not
share the unrelated BGE index as if it were a compatible native index.

## Production asset bundle: kept private

The parsed corpus (`data/processed/`), the BM25 index (`indexes/bm25/`) and the Kohaku native index
(`outputs/research/backbone_duel_20261114/kohaku_index/`) that produced the 0.904 submission are **not distributed**,
in Git or as a release: they contain the extracted full text of the 122 corpus papers and reports, which belong to
their authors and publishers. The author keeps a private copy. Everyone else rebuilds them (Section "Rebuilding" and
`docs/USAGE.md` 1.1) and can tell whether the rebuild is byte-identical to production with:

```bash
sha256sum -c docs/asset_sha256.txt    # run from the repository root
```

The hashes in `docs/asset_sha256.txt` were checked on 2026-12-21 against the author's preserved copy; they agree with
the fingerprints in the table above. A rebuild from re-downloaded PDFs may differ (see the caveat in `docs/USAGE.md` 1.1); in
that case results can differ from the 0.904 submission.
