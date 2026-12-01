"""Reproducible setup/verification of the pinned visual runtime (Qwen3.5-9B, Qwen3-VL-Reranker-2B, venv-vlm).

  python -m repro.cp_runtime.visual_setup status
  python -m repro.cp_runtime.visual_setup install [--python PY] [--skip-venv] [--skip-models]
  python -m repro.cp_runtime.visual_setup verify [--cuda]

Idempotent: valid assets are detected and skipped; downloads resume (huggingface_hub). Paths: see visual_assets.py
(WATTBOT_VLM_ROOT / WATTBOT_VLM_VENV / WATTBOT_QWEN_DIR / WATTBOT_VL_RERANKER_CACHE). Run on a host with network;
verify --cuda must run where NVIDIA devices are visible (not the masked sandbox).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from repro.cp_runtime import visual_assets as va


def _default_python() -> str:
    for cand in (va.REPO.parent / "conda_envs/wattbot2026/bin/python", va.REPO / ".venv/bin/python"):
        if cand.exists():
            return str(cand)
    return sys.executable


def reranker_snapshot() -> Path:
    return va.reranker_cache() / "snapshots" / va.manifest()["models"]["vl_reranker"]["revision"]


def qwen_status() -> dict:
    m = va.manifest()["models"]["qwen_v1_a1e0"]
    d = va.qwen_dir()
    missing = [f for f in m["required_files"] if not (d / f).is_file()]
    shards = []
    idx = d / "model.safetensors.index.json"
    if idx.is_file():
        shards = sorted(set(json.loads(idx.read_text())["weight_map"].values()))
        missing += [s for s in shards if not (d / s).is_file()]
    return {"path": str(d), "ok": not missing and bool(shards), "missing": missing, "shard_count": len(shards)}


def reranker_status() -> dict:
    m = va.manifest()["models"]["vl_reranker"]
    d = reranker_snapshot()
    missing = [f for f in m["required_files"] if not (d / f).exists()]
    return {"path": str(d), "ok": not missing, "missing": missing}


def venv_status() -> dict:
    p = va.vlm_python()
    pk = va.manifest()["packages"]
    if not p.exists():
        return {"path": str(p), "ok": False, "reason": "python missing"}
    r = subprocess.run([str(p), "-c", "import json,torch,transformers;print(json.dumps([torch.__version__,transformers.__version__]))"],
                       capture_output=True, text=True)
    if r.returncode:
        return {"path": str(p), "ok": False, "reason": r.stderr.strip()[-300:]}
    tv, tr = json.loads(r.stdout)
    return {"path": str(p), "ok": tv == pk["expected_torch_version"] and tr == pk["transformers"], "torch": tv, "transformers": tr}


def status() -> dict:
    s = {"root": str(va.vlm_root()), "venv": venv_status(), "qwen": qwen_status(), "reranker": reranker_status()}
    s["ready"] = all(s[k]["ok"] for k in ("venv", "qwen", "reranker"))
    return s


def install(python: str, skip_venv: bool, skip_models: bool) -> None:
    pk, models = va.manifest()["packages"], va.manifest()["models"]
    root = va.vlm_root()
    root.mkdir(parents=True, exist_ok=True)
    scratch = va.venv_dir().parent  # pip scratch lives beside the venv (local disk is much faster than NAS for many small files)
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "tmp").mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(scratch / "tmp"), PIP_CACHE_DIR=str(scratch / "pip-cache"))
    if not skip_venv and not venv_status()["ok"]:
        print("[setup] creating venv-vlm", va.venv_dir(), flush=True)
        subprocess.run([python, "-m", "venv", str(va.venv_dir())], check=True)
        pip = [str(va.vlm_python()), "-m", "pip"]
        subprocess.run(pip + ["install", "--no-cache-dir", "--upgrade", "pip"], check=True, env=env)
        subprocess.run(pip + ["install", "--no-cache-dir", f"torch=={pk['torch']}", f"torchvision=={pk['torchvision']}", "--index-url", pk["index_url_torch"]], check=True, env=env)
        subprocess.run(pip + ["install", "--no-cache-dir", f"transformers=={pk['transformers']}"] + pk["unpinned_by_history"], check=True, env=env)
        if not venv_status()["ok"]:
            raise SystemExit(f"venv-vlm version mismatch after install: {venv_status()}")
    if not skip_models:
        from huggingface_hub import snapshot_download
        q = models["qwen_v1_a1e0"]
        if not qwen_status()["ok"]:
            print("[setup] downloading", q["repo_id"], q["revision"], flush=True)
            snapshot_download(repo_id=q["repo_id"], revision=q["revision"], local_dir=str(va.qwen_dir()))
        r = models["vl_reranker"]
        if not reranker_status()["ok"]:
            print("[setup] downloading", r["repo_id"], r["revision"], flush=True)
            cache = va.reranker_cache().parent  # <cache>/hub
            snapshot_download(repo_id=r["repo_id"], revision=r["revision"], cache_dir=str(cache))
    s = status()
    print(json.dumps(s, indent=1))
    if not s["ready"]:
        raise SystemExit("visual runtime NOT ready; see status above")


def verify(cuda: bool) -> int:
    s = status()
    out = {"status": s}
    if cuda and s["venv"]["ok"]:
        r = subprocess.run([str(va.vlm_python()), "-c", "import json,torch;print(json.dumps({'cuda':torch.cuda.is_available(),'n':torch.cuda.device_count(),'cap':[torch.cuda.get_device_capability(i) for i in range(torch.cuda.device_count())]}))"],
                           capture_output=True, text=True)
        out["cuda"] = json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}
        s["ready"] = s["ready"] and bool(out["cuda"].get("cuda"))
    print(json.dumps(out, indent=1))
    return 0 if s["ready"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    i = sub.add_parser("install")
    i.add_argument("--python", default=_default_python())
    i.add_argument("--skip-venv", action="store_true")
    i.add_argument("--skip-models", action="store_true")
    v = sub.add_parser("verify")
    v.add_argument("--cuda", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps(status(), indent=1))
        return 0
    if a.cmd == "install":
        install(a.python, a.skip_venv, a.skip_models)
        return 0
    return verify(a.cuda)


if __name__ == "__main__":
    raise SystemExit(main())
