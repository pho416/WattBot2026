"""Stage 16 live request-builder restoration using persistent verified Jina & extraction caches.

Restores ``repro.native_a_vs_bd_c2.eval.Builder`` offline execution after the 2026-11-26 cleanup
removed the duplicate ``runtime3_cache`` copy, by binding (experiment-scoped, in-process only) to
the persistent hash-verified Hub snapshot under ``data/phase2/models/hub`` and dynamic modules under
``data/phase2/models/hf_native/modules``. Canonical files and frozen receipts are untouched.
"""
from __future__ import annotations

from functools import partial
import json
import os
from pathlib import Path
from typing import Any

from wattbot.common import file_hash
from wattbot.contracts import ContractError

ROOT = Path(__file__).resolve().parents[2]
JINA_SNAPSHOT_REL = Path(
    "data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6"
)
JINA_SAFETENSORS_SHA256 = "17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23"
JINA_MODULES_REL = Path("data/phase2/models/hf_native/modules")
DEFAULT_EXTRACTION_CACHE = Path(os.environ.get('WATTBOT_EXTERNAL', str(Path.home() / 'wattbot_external'))) / 'stage13_extraction_cache'


def verify_persistent_jina_assets(root: Path = ROOT) -> tuple[Path, Path]:
    """Authenticate persistent local Jina snapshot & dynamic modules strictly offline."""
    root = Path(root).resolve()
    snapshot = root / JINA_SNAPSHOT_REL
    modules = root / JINA_MODULES_REL
    safetensors = snapshot / "model.safetensors"
    config_path = snapshot / "config.json"
    if not safetensors.is_file() or not config_path.is_file():
        raise ContractError(f"Persistent Jina snapshot incomplete: {snapshot}")
    if file_hash(safetensors) != JINA_SAFETENSORS_SHA256:
        raise ContractError("Persistent Jina model.safetensors SHA-256 mismatch")
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    if cfg.get("hidden_size") != 1024:
        raise ContractError(f"Unexpected Jina hidden_size: {cfg.get('hidden_size')}")
    if not (modules / "transformers_modules" / "jinaai").is_dir():
        raise ContractError(f"Persistent Jina dynamic modules missing: {modules}")
    return snapshot, modules


import shutil
import tempfile


def _materialize_flash_impl_hub(root: Path, modules: Path) -> Path:
    """Create a tiny (~150 KB) temp HF_HUB_CACHE with real .py files for xlm-roberta-flash-implementation.

    The Windows-exported Hub snapshot under ``data/phase2/models/hf_native/hub`` stores relative
    ``../../blobs/...`` text pointers instead of symlinks. We resolve each pointer (or reuse the
    already-materialized dynamic module file) into a temporary Hub cache so Transformers loads
    offline without duplicating the 1.08 GiB ``model.safetensors``.
    """
    src_repo = root / "data/phase2/models/hf_native/hub/models--jinaai--xlm-roberta-flash-implementation"
    rev = "bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3"
    src_snap = src_repo / "snapshots" / rev
    src_mods = modules / "transformers_modules" / "jinaai" / "xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / rev
    if not src_snap.is_dir():
        raise ContractError(f"Missing flash-implementation snapshot: {src_snap}")

    tmp_hub = Path(tempfile.mkdtemp(prefix="wattbot-stage16-hfhub-"))
    dst_repo = tmp_hub / "models--jinaai--xlm-roberta-flash-implementation"
    dst_snap = dst_repo / "snapshots" / rev
    dst_refs = dst_repo / "refs"
    dst_snap.mkdir(parents=True, exist_ok=True)
    dst_refs.mkdir(parents=True, exist_ok=True)
    (dst_refs / "main").write_text(rev, encoding="utf-8")

    for entry in src_snap.iterdir():
        dst = dst_snap / entry.name
        if entry.is_symlink():
            shutil.copy2(entry.resolve(), dst)
            continue
        raw = entry.read_bytes()
        if len(raw) < 256 and raw.startswith(b"../../blobs/"):
            rel = raw.decode("utf-8").strip()
            blob = (src_snap / rel).resolve()
            if blob.is_file():
                shutil.copy2(blob, dst)
                continue
        mod_file = src_mods / entry.name
        if mod_file.is_file():
            shutil.copy2(mod_file, dst)
        else:
            shutil.copy2(entry, dst)
    return tmp_hub


def install_live_builder_restoration(root: Path = ROOT) -> dict[str, Any]:
    """Patch ``repro.stage8f.native_ab_runner`` in-process so ``Builder.open`` uses persistent assets."""
    root = Path(root).resolve()
    snapshot, modules = verify_persistent_jina_assets(root)
    if DEFAULT_EXTRACTION_CACHE.is_dir() and not os.environ.get("WATTBOT_EXTRACTION_CACHE"):
        os.environ["WATTBOT_EXTRACTION_CACHE"] = str(DEFAULT_EXTRACTION_CACHE)

    tmp_hub = _materialize_flash_impl_hub(root, modules)
    import repro.stage8f.native_ab_runner as nab

    env_patch = {
        "HF_HOME": str(root / "data/phase2/models/hf_native"),
        "HF_HUB_CACHE": str(tmp_hub),
        "HF_MODULES_CACHE": str(modules),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "CUDA_VISIBLE_DEVICES": "",
    }

    def _configure(_root: Path) -> tuple[Path, Path]:
        os.environ.update(env_patch)
        return snapshot, root / "data/phase2/models/hf_native"

    def _embedder(_root: Path):
        os.environ.update(env_patch)
        from kohakurag.embeddings import JinaEmbeddingModel
        import torch

        torch.set_num_threads(4)
        model = JinaEmbeddingModel(model_name=str(snapshot), device="cpu")
        model._ensure_model()
        model._model.encode = partial(model._model.encode, batch_size=8)
        if model.dimension != 1024:
            raise ContractError("Restored Jina output dimension differs from KVault (1024)")
        return model

    nab.configure_authenticated_jina_cache = _configure
    nab.authenticated_native_embedder = _embedder
    return {
        "snapshot": str(snapshot),
        "safetensors_sha256": JINA_SAFETENSORS_SHA256,
        "modules_cache": str(modules),
        "extraction_cache": os.environ.get("WATTBOT_EXTRACTION_CACHE", ""),
    }
