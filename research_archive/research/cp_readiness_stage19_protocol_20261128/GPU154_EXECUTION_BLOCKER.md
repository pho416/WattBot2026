# GPU154 CP integration blocker and continuation

## Observed status

This session's hostname is `gpu154-4029GPTRT2`. In the sandbox `/dev/nvidia*` is not present. A read-only check outside the sandbox sees the host's device nodes and driver 535.161.07, and `nvidia-smi -L` lists seven GPUs but reports `Unknown Error` for PCI `0000:1d:00.0`, device 2. Healthy device 4 reports idle.

The exact existing Qwen environment `/tmp/wattbot-stage14.VJejE4/venv-vlm/bin/python` has torch `2.7.1+cu118` and transformers `5.3.0`. Outside the sandbox, including with `CUDA_VISIBLE_DEVICES=4`, CUDA initialization fails: direct `libcuda.so.1` `cuInit(0)` returns **3** (CUDA initialization error); torch reports no CUDA devices. An `openat/ioctl` trace shows the driver opens `/dev/nvidia2` even with device 4 selected and an ioctl on that device returns `EBUSY`. This is evidence of a host CUDA/device failure; it does not alone prove the faulty GPU is the only cause. Seven devices showing in NVML does not establish compute capability. Repair requires the GPU154 administrator; do not reset devices, reload drivers or disturb other jobs without host-owner judgment.

Local assets:

- The persistent Jina snapshot `data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6` and dynamic module directory pass `verify_persistent_jina_assets`, including the expected weights SHA-256. The old separate runtime3 materialization has been deleted; the Stage 16 restoration uses this authenticated replacement. That restoration explicitly sets `CUDA_VISIBLE_DEVICES=''` and constructs Jina on CPU. Moving Jina to GPU would change the frozen retrieval execution environment and requires an equivalence check; it has not been done.
- Qwen3.5-9B revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` exists under `/tmp/wattbot-stage14.VJejE4/models/R1/` with four weight shards. Its visual Python environment and pinned package versions are present. Presence is not a successful inference test.
- Qwen3-VL-Reranker-2B snapshot `4bd860ac4f15ad1897a214615cccc700f8f71818` exists under `../wattbot_external/stage14_rafr/hf_cache/hub/models--Qwen--Qwen3-VL-Reranker-2B/snapshots/`. Live execution is unverified.
- `/tmp/wattbot-stage14.VJejE4/venv-paddle/bin/python`, `/tmp/wattbot-chartdete-env/bin/python`, and `/tmp/wattbot-chartdete-upstream` are absent. The all-V6 asset check is therefore false. Distinguish those V6 dependencies from the A1-E0/Qwen path actually required by the frozen configuration; do not silently substitute V6.

No model inference or paid call was made in this diagnostic. Frozen 60/60 assembly equivalence remains established by the preceding offline replay. The opt-in Stage 17 CP path is still offline-only: planner generation, the V1 live visual producer, pinned M1 dispatch, safe ledger/checkpoint integration and full live export are not yet implemented and validated. A GPU repair alone will not make it ready for Stage 19. q057 reservation remains untouched.

## Commands for the host administrator and continuation

Run these on GPU154 **outside the device-masking sandbox**, from the repository root. First ask the host administrator to diagnose GPU 2 and the driver; do not issue a reset or reboot as part of this task:

```bash
hostname
nvidia-smi -L
nvidia-smi -i 2 -q
nvidia-smi -i 4 --query-gpu=index,uuid,memory.used,utilization.gpu --format=csv
# Host administrator, if needed: inspect kernel NVIDIA/Xid messages and device health.
```

After host repair, verify actual CUDA initialization and the frozen visual environment, without paid inference:

```bash
CUDA_VISIBLE_DEVICES=4 /tmp/wattbot-stage14.VJejE4/venv-vlm/bin/python -c 'import ctypes,torch; print("cuInit:",ctypes.CDLL("libcuda.so.1").cuInit(0)); print("torch CUDA:",torch.cuda.is_available(),"devices:",torch.cuda.device_count())'
python repro/stage18f/preflight_b5_rafr.py
python -c 'from repro.stage16.builder_restore import verify_persistent_jina_assets; print(verify_persistent_jina_assets())'
```

With healthy devices and a properly restored required visual environment, exercise the current **offline diagnostic only** (the fixture deliberately supplies an empty visual receipt and is not a full visual validation):

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m repro.cp_runtime.run_builder \
  --input tests/fixtures/cp_runtime/synthetic_input.json --out /tmp/cp-gpu154-synthetic-new
python -m pytest -q tests/test_cp_stage17_integration.py tests/test_cp_runtime_assembly.py tests/test_prompt_placement.py tests/test_prv_unified.py tests/test_stage17_unified.py tests/test_stage18d_certificate_visual.py
PYTHONPATH=. python -m repro.cp_runtime.verify_exposed
```

After that, continue implementing the live CP path and test fresh exposed fixtures with genuine Qwen V1/RAFR receipts; verify output identity, no-evidence-eviction, citations, pinned routing, pricing, independent ledger, safe no-retry resumption and strict export. Do not use the empty synthetic receipt as a production fallback. No paid call is authorized by these commands; no reserved data or Stage 19 is needed. Obtain separate budget authorization with an exact purpose and conservative cost before any paid inference.
