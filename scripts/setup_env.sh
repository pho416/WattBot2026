#!/usr/bin/env bash
# Main (mandatory) environment. Linux x86_64, Python 3.11 (3.12+ is untested; the pins below were resolved for 3.11).
# Status: written from the pinned requirement files; NOT executed on a clean machine by the authors.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3.11}"
KOHAKU_COMMIT=f3d27c8d24616b75508795766355632640979e5b
KOHAKU_DIR=outputs/research/linux_migration_20261115/upstream/kohaku

"$PYTHON" -c 'import sys; assert sys.version_info[:2] >= (3, 11), "Python >= 3.11 required"'
"$PYTHON" -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
# pinned core stack (CPU torch wheel is sufficient: the builders force CPU for query embeddings)
python -m pip install -r repro/migration/requirements-core-linux.txt
python -m pip install -e '.[test]' --no-deps   # the wattbot package itself (dependencies already pinned above)

# pinned KohakuRAG source (imported from source; it is not installed from PyPI)
if [ ! -d "$KOHAKU_DIR/.git" ]; then
  mkdir -p "$(dirname "$KOHAKU_DIR")"
  git clone https://github.com/Kohaku-Lab/KohakuRAG.git "$KOHAKU_DIR"
fi
git -C "$KOHAKU_DIR" fetch --quiet origin "$KOHAKU_COMMIT" || true
git -C "$KOHAKU_DIR" checkout --quiet "$KOHAKU_COMMIT"
mkdir -p references/upstream && ln -sfn "$(pwd)/$KOHAKU_DIR" references/upstream/kohakurag

echo "OK. Next: cp .env.example .env.openrouter (add your key), then scripts/prepare_corpus.sh"
echo "Verify offline: python tools/verify_final_submission.py && python -m pytest -q tests/test_ask_cli.py"
