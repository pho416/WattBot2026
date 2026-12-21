"""Batched BGE document/query encoding and exact normalized FAISS retrieval."""
from __future__ import annotations

import json
import time
from pathlib import Path
import numpy as np

from wattbot.common import atomic_json, digest, file_hash, read_jsonl, write_jsonl
from wattbot.retrieval.neural_assets import load_asset
from wattbot.retrieval.neural_backend import encoder_libraries_match, library_versions, load_neural_model
from wattbot.retrieval.neural_context import WINDOW_SCHEMA, passage_windows
from wattbot.resources import MemoryMonitor, directory_bytes, hardware

QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


def validate_vectors(vectors: np.ndarray, rows: int | None = None) -> None:
    if vectors.ndim != 2 or not np.isfinite(vectors).all() or (rows is not None and len(vectors) != rows):
        raise ValueError("Invalid embedding matrix shape or values")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
        raise ValueError("FAISS cosine search requires unit-normalized vectors")


def save_array(path: Path, array: np.ndarray) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    with temp.open("wb") as f:
        np.save(f, array, allow_pickle=False)
    temp.replace(path)


def build_dense(chunks_path: Path, assets: Path, output: Path, device: str = "cpu",
                batch_size: int = 32, threads: int = 4, limit: int | None = None,
                quantization: str = "none", backend: str = "torch") -> dict:
    import faiss
    import torch
    if batch_size <= 0 or threads <= 0 or (limit is not None and limit <= 0):
        raise ValueError("Batch size, threads and optional limit must be positive")
    torch.set_num_threads(threads)
    torch.manual_seed(2026)
    torch.use_deterministic_algorithms(True)
    faiss.omp_set_num_threads(threads)
    asset = load_asset(assets, "embedding")
    fingerprint = {"chunks_sha256": file_hash(chunks_path), "model_id": asset["model_id"],
                   "revision": asset["revision"], "tokenizer_files": {k: v for k, v in asset["files"].items() if "token" in k or "vocab" in k},
                   "query_instruction": QUERY_INSTRUCTION, "document_instruction": "", "normalization": "L2",
                   "dtype": "float32", "dimensions": 384, "max_length": 512, "body_tokens": 320,
                   "window_schema": WINDOW_SCHEMA, "overlap": 32, "pooling": "model-defined CLS",
                   "libraries": library_versions(), "backend": backend, "quantization": quantization,
                   "batch_size": batch_size, "limit": limit,
                   "source_sha256": {n: file_hash(Path(__file__).with_name(n)) for n in ["dense.py", "neural_context.py", "neural_backend.py"]}}
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["fingerprint"] != fingerprint:
            raise ValueError("Dense index differs from the requested input/config; choose another --output")
        verify_index_files(output, manifest)
        return manifest | {"cached": True}
    configuration = output / "build_configuration.json"
    if configuration.exists() and json.loads(configuration.read_text(encoding="utf-8")) != fingerprint:
        raise ValueError("Partial dense build has different configuration")
    atomic_json(configuration, fingerprint)
    monitor = MemoryMonitor()
    start = time.perf_counter()
    model = load_neural_model("embedding", asset, assets, device, backend, threads)
    model.max_seq_length = 512
    if quantization == "dynamic-int8":
        if backend != "torch" or device != "cpu":
            raise ValueError("Dynamic INT8 requires the CPU Torch backend")
        torch.ao.quantization.quantize_dynamic(model[0].auto_model, {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
    chunks = read_jsonl(chunks_path)[:limit]
    if not chunks or len({c["chunk_id"] for c in chunks}) != len(chunks):
        raise ValueError("Require nonempty corpus with unique chunk IDs")
    windows = [w for c in chunks for w in passage_windows(c, model.tokenizer, 320)]
    if len({w["window_id"] for w in windows}) != len(windows):
        raise ValueError("Duplicate embedding window IDs")
    write_jsonl(output / "mapping.jsonl", windows)
    write_jsonl(output / "chunks.jsonl", chunks)
    model_load_and_window_seconds = time.perf_counter() - start
    shards, shard_size = [], 256
    for a in range(0, len(windows), shard_size):
        part = windows[a:a + shard_size]
        key = digest([fingerprint, [w["window_id"] for w in part]])
        path = output / "shards" / f"{a:07d}-{key[:16]}.npy"
        sidecar = path.with_suffix(".json")
        if path.exists() and sidecar.exists() and json.loads(sidecar.read_text())["sha256"] == file_hash(path):
            vectors = np.load(path, allow_pickle=False)
        else:
            vectors = np.asarray(model.encode_document([w["text"] for w in part], prompt="", batch_size=batch_size,
                                                       normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)
            validate_vectors(vectors, len(part))
            save_array(path, vectors)
            atomic_json(sidecar, {"fingerprint": key, "sha256": file_hash(path)})
        validate_vectors(vectors, len(part))
        shards.append(vectors)
        print(f"BGE: {min(a+shard_size,len(windows))}/{len(windows)} windows, {time.perf_counter()-start:.1f}s", flush=True)
    embeddings = np.concatenate(shards)
    validate_vectors(embeddings, len(windows))
    save_array(output / "embeddings.npy", embeddings)
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(np.ascontiguousarray(embeddings))
    temporary = output / "vectors.faiss.tmp"
    faiss.write_index(index, str(temporary))
    temporary.replace(output / "vectors.faiss")
    elapsed = time.perf_counter() - start
    manifest = {"fingerprint": fingerprint, "index_id": digest(fingerprint), "chunks": len(chunks),
                "documents": len({c["doc_id"] for c in chunks}), "windows": len(windows), "dimensions": embeddings.shape[1],
                "elapsed_seconds": elapsed, "model_load_and_window_seconds": model_load_and_window_seconds,
                "vectors_bytes": embeddings.nbytes, "faiss_file_bytes": (output / "vectors.faiss").stat().st_size,
                "embedding_file_bytes": (output / "embeddings.npy").stat().st_size,
                "size_including_shards_and_metadata_bytes": directory_bytes(output),
                "memory": monitor.finish(), "hardware": hardware(),
                "files": {name: file_hash(output / name) for name in ["vectors.faiss", "embeddings.npy", "mapping.jsonl", "chunks.jsonl"]}}
    atomic_json(manifest_path, manifest)
    return manifest


def verify_index_files(path: Path, manifest: dict) -> None:
    for name, sha in manifest["files"].items():
        if file_hash(path / name) != sha:
            raise ValueError(f"Dense index integrity check failed: {name}")


class DenseRetriever:
    def __init__(self, index: Path, assets: Path, device: str = "cpu", batch_size: int = 16, threads: int = 4):
        import faiss
        faiss.omp_set_num_threads(threads)
        self.manifest = json.loads((index / "manifest.json").read_text(encoding="utf-8"))
        verify_index_files(index, self.manifest)
        self.chunks = {c["chunk_id"]: c for c in read_jsonl(index / "chunks.jsonl")}
        self.windows = read_jsonl(index / "mapping.jsonl")
        self.index = faiss.read_index(str(index / "vectors.faiss"))
        if self.index.ntotal != len(self.windows) or self.index.d != self.manifest["dimensions"]:
            raise ValueError("FAISS row mapping or dimensionality mismatch")
        asset = load_asset(assets, "embedding")
        fp = self.manifest["fingerprint"]
        if asset["revision"] != fp["revision"] or not encoder_libraries_match(fp["libraries"], fp["backend"]):
            raise ValueError("Query encoder model/library versions differ from the indexed corpus")
        self.model = load_neural_model("embedding", asset, assets, device, fp["backend"], threads)
        self.model.max_seq_length = fp["max_length"]
        if fp["quantization"] == "dynamic-int8":
            import torch
            torch.ao.quantization.quantize_dynamic(self.model[0].auto_model, {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
        self.batch_size = batch_size

    def search_chunks(self, query: str) -> list[dict]:
        if not query.strip():
            return []
        vector = np.asarray(self.model.encode_query([query], prompt=self.manifest["fingerprint"]["query_instruction"],
                                                   normalize_embeddings=True, show_progress_bar=False), dtype=np.float32)
        validate_vectors(vector, 1)
        scores, rows = self.index.search(vector, self.index.ntotal)
        ordering = sorted(range(len(rows[0])), key=lambda j: (-float(scores[0, j]), self.windows[int(rows[0, j])]["window_id"]))
        result, seen = [], set()
        for j in ordering:
            window = self.windows[int(rows[0, j])]
            cid = window["chunk_id"]
            if cid in seen:
                continue
            seen.add(cid)
            result.append(self.chunks[cid] | {"score": float(scores[0, j]), "rank": len(result) + 1,
                          "window_id": window["window_id"], "selected_text": window["text"],
                          "char_start": window["char_start"], "char_end": window["char_end"], "row_range": window["row_range"]})
        return result
