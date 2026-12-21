#!/usr/bin/env bash
# One-shot, read-only status of the visual restore. Never touches the downloads. Defaults: everything under /tmp/wattbot-vlm.
export WATTBOT_VLM_ROOT="${WATTBOT_VLM_ROOT:-/tmp/wattbot-vlm}"; VENV="${WATTBOT_VLM_VENV:-$WATTBOT_VLM_ROOT/venv-vlm}"
REPO="${WATTBOT_REPO:-/mmlab_students/storageStudents/nguyenvd/utrg-tribc}"; LOGS="${WATTBOT_VLM_LOGS:-/tmp/claude-1013}"
echo "== $(date '+%F %T') =="
du -sb --apparent-size "$WATTBOT_VLM_ROOT/models" 2>/dev/null | awk '{printf "Qwen3.5-9B weights: %.2f / 19.31 GB (%.1f%%)\n",$1/1e9,100*$1/19306310880}'
find "$WATTBOT_VLM_ROOT/models" -name '*.incomplete' -printf '   partial %s B\n' 2>/dev/null
echo "-- venv: $(du -sh "$VENV" 2>/dev/null | cut -f1)"; "$VENV/bin/python" -c "import torch,transformers;print('   torch',torch.__version__,'transformers',transformers.__version__)" 2>&1 | tail -1
echo "-- processes:"; pgrep -af 'visual_setup install|pip install' | cut -c1-120
echo "-- latest logs:"; for f in "$LOGS"/vlm_models2.log "$LOGS"/vlm_venv.log; do echo "  [$f]"; tail -c 300 "$f" 2>/dev/null | tr '\r' '\n' | tail -2; done
echo "-- shared usage: $(du -sh --apparent-size "$REPO" 2>/dev/null | cut -f1) (quota unknown)"; echo "-- local disk:"; df -h / | tail -1
echo "-- errors:"; grep -i -E 'quota|no space|errno 28|errno 122|Traceback' "$LOGS"/vlm_*.log 2>/dev/null | tail -5
