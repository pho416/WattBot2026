#!/usr/bin/env bash
# Corpus acquisition, PDF parsing and BM25 chunk index. Needs network (public source websites). NOT executed on a clean machine by the authors.
# Prerequisite: data/raw/metadata.csv (shipped as frozen/corpus/metadata.csv). Kaggle's train_QA.csv / test_Q.csv / Score.py are NOT redistributed here.
set -euo pipefail
cd "$(dirname "$0")/.."
. .venv/bin/activate
mkdir -p data/raw
[ -f data/raw/metadata.csv ] || cp frozen/corpus/metadata.csv data/raw/metadata.csv
python -m wattbot download --metadata data/raw/metadata.csv --out data/papers      # 122 PDFs, ~320 MB, resumable
python -m wattbot parse --metadata data/raw/metadata.csv --papers data/papers --output data/processed
python -m wattbot index --chunks data/processed/chunks.jsonl --output indexes/bm25
echo "NOTE: the frozen native index pins the exact PDF/chunk hashes (docs/ASSET_MANIFEST.md). Re-downloaded PDFs may differ from the originals; if hash gates fail, restore the original corpus bundle instead."
