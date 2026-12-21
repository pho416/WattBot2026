"""Supported Sentence Transformers backends; local exports of approved checkpoints."""
from __future__ import annotations

import json
from importlib.metadata import version
from pathlib import Path

from wattbot.common import atomic_json, file_hash


def library_versions() -> dict:
    from importlib.metadata import PackageNotFoundError
    result = {}
    for package in ["sentence-transformers", "transformers", "torch", "onnxruntime", "optimum-onnx", "tokenizers"]:
        try:
            result[package] = version(package)
        except PackageNotFoundError:
            result[package] = None
    return result


def encoder_libraries_match(indexed: dict, backend: str, installed: dict | None = None) -> bool:
    """Require exact versions for active encoders, not unused optional backends."""
    required = {"sentence-transformers", "transformers", "torch", "tokenizers"}
    if backend == "onnx":
        required.update({"onnxruntime", "optimum-onnx"})
    elif backend != "torch":
        raise ValueError("Unknown encoder backend")
    installed = library_versions() if installed is None else installed
    return all(indexed.get(name) is not None and indexed[name] == installed.get(name)
               for name in required)


def load_neural_model(role: str, asset: dict, assets_root: Path, device: str,
                      backend: str = "torch", threads: int = 4):
    from sentence_transformers import CrossEncoder, SentenceTransformer
    cls = CrossEncoder if role == "reranker" else SentenceTransformer
    extra = {"max_length": 512} if role == "reranker" else {}
    if backend == "torch":
        return cls(asset["snapshot"], device=device, local_files_only=True, trust_remote_code=False, **extra)
    if device != "cpu":
        raise ValueError("This ONNX configuration uses CPUExecutionProvider; use --backend torch for CUDA")
    import onnxruntime as ort
    from sentence_transformers.backend import export_optimized_onnx_model
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    kwargs = {"provider": "CPUExecutionProvider", "session_options": options}
    out = assets_root / "exports" / role / asset["revision"]
    manifest_path = out / "export_manifest.json"
    expected = {"model_revision": asset["revision"], "backend": "onnx", "optimization": "O2",
                "quantization": "none", "libraries": library_versions()}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["configuration"] != expected or any(file_hash(out / n) != sha for n, sha in manifest["files"].items()):
            raise ValueError("ONNX export cache differs or is damaged; choose another assets directory")
    else:
        out.mkdir(parents=True, exist_ok=True)
        model = cls(asset["snapshot"], backend="onnx", device="cpu", local_files_only=True,
                    trust_remote_code=False, model_kwargs=kwargs | {"export": True}, **extra)
        model.save_pretrained(str(out))
        export_optimized_onnx_model(model, "O2", str(out), push_to_hub=False)
        del model
        files = {p.relative_to(out).as_posix(): file_hash(p) for p in out.rglob("*") if p.is_file()}
        atomic_json(manifest_path, {"configuration": expected, "files": files})
    model = cls(str(out), backend="onnx", device="cpu", local_files_only=True,
                trust_remote_code=False, model_kwargs=kwargs | {"file_name": "onnx/model_O2.onnx", "export": False}, **extra)
    return model

