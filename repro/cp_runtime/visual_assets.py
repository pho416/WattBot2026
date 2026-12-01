"""Configurable locations of the pinned visual runtime (no hardcoded /tmp experiment paths).

Root: $WATTBOT_VLM_ROOT, else <repo>/../wattbot_external/vlm_runtime. Contents are recreatable with
``python -m repro.cp_runtime.visual_setup install``. Stdlib only (imported inside venv-vlm too).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST_PATH = Path(__file__).with_name("visual_manifest.json")


def manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text())


def vlm_root() -> Path:
    env = os.environ.get("WATTBOT_VLM_ROOT")
    return Path(env) if env else REPO.parent / "wattbot_external" / "vlm_runtime"


def venv_dir() -> Path:
    return Path(os.environ.get("WATTBOT_VLM_VENV") or vlm_root() / "venv-vlm")


def vlm_python() -> Path:
    return venv_dir() / "bin" / "python"


def qwen_dir() -> Path:
    m = manifest()["models"]["qwen_v1_a1e0"]
    return Path(os.environ.get("WATTBOT_QWEN_DIR") or vlm_root() / m["subdir"])


def reranker_cache() -> Path:
    """HF hub-style directory models--Qwen--Qwen3-VL-Reranker-2B."""
    env = os.environ.get("WATTBOT_VL_RERANKER_CACHE")
    if env:
        return Path(env)
    name = "models--Qwen--Qwen3-VL-Reranker-2B"
    if os.environ.get("WATTBOT_VL_HF_CACHE"):
        return Path(os.environ["WATTBOT_VL_HF_CACHE"]) / "hub" / name
    legacy = REPO.parent / "wattbot_external/stage14_rafr/hf_cache/hub" / name  # persistent pre-reset copy; reuse, no duplicate
    if (legacy / "snapshots" / manifest()["models"]["vl_reranker"]["revision"] / "model.safetensors").exists():
        return legacy
    return vlm_root() / manifest()["models"]["vl_reranker"]["subdir"] / "hub" / name
