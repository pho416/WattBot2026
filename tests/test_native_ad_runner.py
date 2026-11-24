from pathlib import Path

from repro.stage8f.native_ab_runner import verified_jina_materialization


def test_resolves_only_hash_verified_local_jina_materialization():
    root = Path(__file__).resolve().parents[1]
    snapshot, runtime_cache = verified_jina_materialization(root)
    assert snapshot.is_dir()
    assert (snapshot / "config.json").is_file()
    assert (runtime_cache / "hub").is_dir()
    assert (runtime_cache / "modules").is_dir()

