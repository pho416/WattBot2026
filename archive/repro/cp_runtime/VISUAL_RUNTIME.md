# Pinned visual runtime (RAFR reranker, A1-E0 / V1 Qwen3.5-9B): restore after a server reset

Pins live in `visual_manifest.json` (recovered from `repro/stage14/models.json`, `repro/stage18f/preflight_b5_rafr.py`):
Qwen/Qwen3.5-9B @ c202236235762e1c871ad0ccb60c8ee5ba337b9a, Qwen/Qwen3-VL-Reranker-2B @ 4bd860ac4f15ad1897a214615cccc700f8f71818,
torch 2.7.1+cu118, torchvision 0.22.1, transformers 5.3.0 (other packages were unpinned historically).

Paths (all overridable): `WATTBOT_VLM_ROOT` (default `../wattbot_external/vlm_runtime`, weights), `WATTBOT_VLM_VENV` (default `$ROOT/venv-vlm`),
`WATTBOT_QWEN_DIR`, `WATTBOT_VL_RERANKER_CACHE` / `WATTBOT_VL_HF_CACHE`. A pre-existing valid reranker copy in `../wattbot_external/stage14_rafr` is reused.
Tip: put the venv on local disk (`WATTBOT_VLM_VENV=/tmp/wattbot-vlm/venv-vlm`): pip on the NAS is very slow; the venv is cheap to recreate. Keep the 19 GB weights on persistent storage.

```bash
cd WattBot2026
export WATTBOT_VLM_VENV=/tmp/wattbot-vlm/venv-vlm            # must be exported for every later command too
PY=../conda_envs/wattbot2026/bin/python
$PY -m repro.cp_runtime.visual_setup install                 # idempotent; skips what is valid; downloads resume
$PY -m repro.cp_runtime.visual_setup verify --cuda           # run on the host (the sandbox masks NVIDIA devices)
$PY repro/post_oracle/run_wp6_v1_visual.py                   # fresh V1/A1-E0 q410 (+q264,q219,q515) visual extraction on idle GPUs
```
Weights/venvs are never committed.
