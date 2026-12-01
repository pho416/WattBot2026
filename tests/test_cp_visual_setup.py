import json
from repro.cp_runtime import visual_assets as va, visual_setup as vs


def test_manifest_pins_full_revisions():
    m = va.manifest()["models"]
    assert m["qwen_v1_a1e0"]["revision"] == "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
    assert m["vl_reranker"]["revision"] == "4bd860ac4f15ad1897a214615cccc700f8f71818"
    assert va.manifest()["packages"]["transformers"] == "5.3.0"


def test_paths_follow_env_and_status_detects_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("WATTBOT_VLM_ROOT", str(tmp_path))
    monkeypatch.setenv("WATTBOT_VLM_VENV", str(tmp_path / "v"))
    monkeypatch.setenv("WATTBOT_VL_HF_CACHE", str(tmp_path / "hf"))
    assert va.qwen_dir().is_relative_to(tmp_path) and va.vlm_python() == tmp_path / "v/bin/python"
    s = vs.status()
    assert not s["ready"] and not s["qwen"]["ok"] and not s["venv"]["ok"] and not s["reranker"]["ok"]


def test_qwen_status_requires_every_indexed_shard(tmp_path, monkeypatch):
    monkeypatch.setenv("WATTBOT_QWEN_DIR", str(tmp_path))
    (tmp_path / "config.json").write_text("{}")
    (tmp_path / "model.safetensors.index.json").write_text(json.dumps({"weight_map": {"a": "s1", "b": "s2"}}))
    (tmp_path / "s1").write_text("x")
    assert vs.qwen_status()["missing"] == ["s2"] and not vs.qwen_status()["ok"]
    (tmp_path / "s2").write_text("x")
    assert vs.qwen_status()["ok"]
