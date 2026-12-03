#!/usr/bin/env bash
# OPTIONAL multimodal runtime (RAFR figure reranker + Qwen3.5-9B A1-E0 extraction). Needs an NVIDIA GPU (see README sizes) and ~19 GB of weights.
# Delegates to the repository's installer (pins in repro/cp_runtime/visual_manifest.json). NOT executed on a clean machine by the authors.
set -euo pipefail
cd "$(dirname "$0")/.."
. .venv/bin/activate
export WATTBOT_VLM_ROOT="${WATTBOT_VLM_ROOT:-$(pwd)/../wattbot_external/vlm_runtime}"
python -m repro.cp_runtime.visual_setup install
python -m repro.cp_runtime.visual_setup verify --cuda
echo "export WATTBOT_VLM_ROOT=$WATTBOT_VLM_ROOT   # add to your shell profile"
