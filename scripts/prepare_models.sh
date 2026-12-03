#!/usr/bin/env bash
# Jina embedding model (mandatory; ~1.4 GB). Uses the layout the code expects: data/phase2/models/hf_native (HF_HOME).
# NOT executed on a clean machine by the authors; the remote-code helper repo revision is not pinned in this repository.
set -euo pipefail
cd "$(dirname "$0")/.."
. .venv/bin/activate
export HF_HOME="$(pwd)/data/phase2/models/hf_native"
python - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download('jinaai/jina-embeddings-v3', revision='ab036b023d30b4d1138c4c3bfa9f0c445ab455d6')
snapshot_download('jinaai/xlm-roberta-flash-implementation')   # trust_remote_code module used by Jina v3
PY
