#!/usr/bin/env bash
# Idempotent restoration of the frozen Stage 14/17/18 VLM runtime under /tmp
# Preserves exact model revisions & package versions without consuming project storage quota.
set -euo pipefail

STAGE14_TMP="/tmp/wattbot-stage14.VJejE4"
VENV_VLM="${STAGE14_TMP}/venv-vlm"
QWEN_REV="c202236235762e1c871ad0ccb60c8ee5ba337b9a"
QWEN_DIR="${STAGE14_TMP}/models/R1/${QWEN_REV}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BASE_PY="${ROOT_DIR}/.venv/bin/python"

echo "[restore_vlm_runtime] Target: ${STAGE14_TMP} (base python: ${BASE_PY})"
mkdir -p "${STAGE14_TMP}/models/R1"

# 1. Restore venv-vlm idempotently (exact torch==2.7.1+cu118, transformers==5.3.0)
if [[ -x "${VENV_VLM}/bin/python" ]] && "${VENV_VLM}/bin/python" -c "import torch, transformers; assert torch.__version__=='2.7.1+cu118' and transformers.__version__=='5.3.0'" 2>/dev/null; then
  echo "[restore_vlm_runtime] venv-vlm already valid (torch==2.7.1+cu118, transformers==5.3.0)."
else
  echo "[restore_vlm_runtime] Creating venv-vlm under ${VENV_VLM}..."
  mkdir -p "${STAGE14_TMP}/pip-cache"
  "${BASE_PY}" -m venv "${VENV_VLM}"
  PIP_CACHE_DIR="${STAGE14_TMP}/pip-cache" TMPDIR="${STAGE14_TMP}" "${VENV_VLM}/bin/pip" install --upgrade pip
  PIP_CACHE_DIR="${STAGE14_TMP}/pip-cache" TMPDIR="${STAGE14_TMP}" "${VENV_VLM}/bin/pip" install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu118
  PIP_CACHE_DIR="${STAGE14_TMP}/pip-cache" TMPDIR="${STAGE14_TMP}" "${VENV_VLM}/bin/pip" install transformers==5.3.0 accelerate safetensors pillow huggingface_hub qwen-vl-utils sentencepiece
  rm -rf "${STAGE14_TMP}/pip-cache"
fi

# 2. Restore Qwen/Qwen3.5-9B at exact frozen revision idempotently
if [[ -f "${QWEN_DIR}/model.safetensors.index.json" ]] && [[ -f "${QWEN_DIR}/model.safetensors-00004-of-00004.safetensors" ]]; then
  echo "[restore_vlm_runtime] Qwen/Qwen3.5-9B (${QWEN_REV}) already present under ${QWEN_DIR}."
else
  echo "[restore_vlm_runtime] Downloading Qwen/Qwen3.5-9B @ ${QWEN_REV} to ${QWEN_DIR}..."
  mkdir -p "${STAGE14_TMP}/hf-cache"
  HF_HOME="${STAGE14_TMP}/hf-cache" TMPDIR="${STAGE14_TMP}" "${BASE_PY}" -c "
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id='Qwen/Qwen3.5-9B',
    revision='${QWEN_REV}',
    local_dir='${QWEN_DIR}',
)
"
  rm -rf "${STAGE14_TMP}/hf-cache"
fi

echo "[restore_vlm_runtime] Complete. Running preflight..."
"${BASE_PY}" "${ROOT_DIR}/repro/stage18f/preflight_b5_rafr.py"
