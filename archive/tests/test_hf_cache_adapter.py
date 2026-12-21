from __future__ import annotations

import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "archive" / "repro" / "local"))
from hf_cache_adapter import CacheAssetError, materialize_cache_tree, resolve_cache_entry


def _git_blob_name(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def test_exported_hf_relative_pointer_is_resolved_and_materialized_without_source_mutation(tmp_path):
    cache = tmp_path / "hf_native" / "hub" / "models--example"
    blob_data = b"# existing cached dynamic module\nVALUE = 17\n"
    blob_name = _git_blob_name(blob_data)
    blob = cache / "blobs" / blob_name
    blob.parent.mkdir(parents=True)
    blob.write_bytes(blob_data)
    pointer = cache / "snapshots" / "revision" / "custom_st.py"
    pointer.parent.mkdir(parents=True)
    # This is the actual Hugging Face exported-link format observed locally.
    pointer.write_text(f"../../blobs/{blob_name}", encoding="utf-8")
    before_pointer = hashlib.sha256(pointer.read_bytes()).hexdigest()
    before_blob = hashlib.sha256(blob.read_bytes()).hexdigest()

    resolved, identity = resolve_cache_entry(pointer, cache)
    assert resolved == blob.resolve()
    assert identity["pointer_kind"] == "exported_relative_pointer"
    assert identity["pointer_text"] == f"../../blobs/{blob_name}"
    assert identity["resolved_sha256"] == before_blob

    target = tmp_path / "run_local" / "snapshot"
    receipt = materialize_cache_tree(pointer.parent, target, cache)
    copied = target / "custom_st.py"
    assert copied.read_bytes() == blob_data
    assert receipt[0]["copy_sha256"] == before_blob
    assert hashlib.sha256(pointer.read_bytes()).hexdigest() == before_pointer
    assert hashlib.sha256(blob.read_bytes()).hexdigest() == before_blob


def test_missing_exported_hf_blob_fails_closed(tmp_path):
    cache = tmp_path / "hf_native" / "hub" / "models--example"
    pointer = cache / "snapshots" / "revision" / "custom_st.py"
    pointer.parent.mkdir(parents=True)
    pointer.write_text("../../blobs/" + "a" * 40, encoding="utf-8")
    with pytest.raises(CacheAssetError, match="BLOCKED_BY_MISSING_MODEL_ASSET"):
        resolve_cache_entry(pointer, cache)


def test_exported_pointer_cannot_escape_huggingface_cache_root(tmp_path):
    cache = tmp_path / "hf_native" / "hub" / "models--example"
    pointer = cache / "snapshots" / "revision" / "custom_st.py"
    pointer.parent.mkdir(parents=True)
    pointer.write_text("../../../../outside", encoding="utf-8")
    with pytest.raises(CacheAssetError, match="escapes its cache root"):
        resolve_cache_entry(pointer, cache)
