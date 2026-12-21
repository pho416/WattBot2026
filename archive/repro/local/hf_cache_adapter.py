"""Hash-checked, local-only materialization for exported HF pointer files.

Some Windows/workspace exports replace Hugging Face snapshot symlinks with tiny
text files containing relative blob paths. Transformers reads those files as
model data. This adapter resolves only verified in-cache pointers and copies
their original bytes into a run-local cache; it never mutates the source cache.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import shutil


_POINTER = re.compile(r"^(?:\.\./)+blobs/([0-9a-f]{40}|[0-9a-f]{64})$")


class CacheAssetError(RuntimeError):
    pass


def _verify_blob(path: Path) -> str:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if path.parent.name == "blobs":
        if len(path.name) == 64 and digest != path.name:
            raise CacheAssetError(f"HF SHA256 blob name mismatch: {path}")
        if len(path.name) == 40:
            git_sha1 = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if git_sha1 != path.name:
                raise CacheAssetError(f"HF Git blob name mismatch: {path}")
    return digest


def resolve_cache_entry(path: Path, cache_root: Path) -> tuple[Path, dict]:
    """Return verified content path and identity for symlink or export pointer."""
    path = Path(path)
    cache_root = Path(cache_root).resolve()
    pointer_kind = "symlink" if path.is_symlink() else "regular_file"
    pointer_text = None
    if path.is_symlink():
        actual = path.resolve(strict=True)
    else:
        raw = path.read_bytes()
        if len(raw) < 256:
            try:
                text = raw.decode("utf-8").strip().replace("\\", "/")
            except UnicodeDecodeError:
                text = ""
            if text.startswith("../"):
                pointer_kind = "exported_relative_pointer"
                pointer_text = text
                if not _POINTER.fullmatch(text):
                    candidate = (path.parent / text).resolve()
                    if not candidate.is_relative_to(cache_root):
                        raise CacheAssetError(f"HF cache entry escapes its cache root: {path}")
                    raise CacheAssetError(f"Unsupported HF relative pointer format: {path}")
                actual = (path.parent / text).resolve()
            else:
                actual = path.resolve()
        else:
            actual = path.resolve()
    if not actual.is_relative_to(cache_root):
        raise CacheAssetError(f"HF cache entry escapes its cache root: {path}")
    if not actual.is_file():
        raise CacheAssetError(f"BLOCKED_BY_MISSING_MODEL_ASSET: {path} -> {actual}")
    digest = _verify_blob(actual)
    pointer_hash = hashlib.sha256(path.read_bytes()).hexdigest() if pointer_kind == "exported_relative_pointer" else None
    return actual, {"pointer_kind": pointer_kind, "pointer_text": pointer_text,
                    "pointer_sha256": pointer_hash, "resolved_path": str(actual),
                    "resolved_sha256": digest, "bytes": actual.stat().st_size}


def materialize_cache_tree(source_root: Path, target_root: Path, cache_root: Path) -> list[dict]:
    """Copy a local HF tree with pointers resolved; preserve the source tree."""
    source_root = Path(source_root).resolve()
    target_root = Path(target_root).resolve()
    cache_root = Path(cache_root).resolve()
    receipts = []
    for path in sorted(source_root.rglob("*")):
        if not path.is_file():
            continue
        actual, identity = resolve_cache_entry(path, cache_root)
        relative = path.relative_to(source_root)
        destination = target_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(actual, destination)
        copied_sha = hashlib.sha256(destination.read_bytes()).hexdigest()
        if copied_sha != identity["resolved_sha256"]:
            raise CacheAssetError(f"Run-local HF materialization hash mismatch: {destination}")
        receipts.append({"source_path": str(path), "relative_path": str(relative),
                         "copy_path": str(destination), **identity,
                         "copy_sha256": copied_sha})
    return receipts
