"""Explicit, size-bounded model acquisition; inference is always local-only."""
from __future__ import annotations

import fnmatch
import json
import os
from pathlib import Path

from wattbot.common import atomic_json, file_hash

MODELS = {"reranker": "cross-encoder/ms-marco-MiniLM-L6-v2", "embedding": "BAAI/bge-small-en-v1.5"}


def fetch_model(role: str, root: Path, revision: str | None = None) -> dict:
    from huggingface_hub import HfApi, snapshot_download

    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / f"{role}.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if revision and manifest["revision"] != revision:
            raise ValueError("Existing model manifest differs; use another model directory")
        load_asset(root, role)
        return manifest | {"cached": True}
    model_id = MODELS[role]
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    info = HfApi().model_info(model_id, revision=revision, files_metadata=True)
    names = [s.rfilename for s in info.siblings]
    if "model.safetensors" not in names:
        raise ValueError("Expected a safetensors checkpoint; refusing an implicit alternate download")
    selected = [s for s in info.siblings if "/" not in s.rfilename or s.rfilename == "1_Pooling/config.json"]
    selected = [s for s in selected if s.rfilename == "model.safetensors" or
                any(fnmatch.fnmatch(s.rfilename, pat) for pat in ("*.json", "*.txt", "*.model", "LICENSE", "README.md"))]
    total = sum(s.size or 0 for s in selected)
    if total > 250 * 1024 * 1024:
        raise ValueError(f"Refusing {total} byte download above the 250 MiB limit")
    path = Path(snapshot_download(model_id, revision=info.sha, cache_dir=str(root / "hub"),
                                  allow_patterns=[s.rfilename for s in selected], max_workers=2))
    files = {str(p.relative_to(path)).replace("\\", "/"): file_hash(p) for p in path.rglob("*") if p.is_file()}
    manifest = {"role": role, "model_id": model_id, "revision": info.sha,
                "snapshot": str(path.resolve()), "files": files, "download_bytes": total}
    atomic_json(manifest_path, manifest)
    return manifest


def load_asset(root: Path, role: str) -> dict:
    manifest = json.loads((root / f"{role}.json").read_text(encoding="utf-8"))
    path = Path(manifest["snapshot"])
    if not path.exists():
        # Relocating a downloaded artifact to another host does not require re-downloading.
        path = root / "hub" / ("models--" + manifest["model_id"].replace("/", "--")) / "snapshots" / manifest["revision"]
    for name, sha in manifest["files"].items():
        if file_hash(path / name) != sha:
            raise ValueError(f"Model cache failed integrity validation: {name}")
    return manifest | {"snapshot": str(path.resolve())}

