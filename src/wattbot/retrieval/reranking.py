"""Pinned cross-encoder and provenance-preserving passage windows."""
from __future__ import annotations


from pathlib import Path


from wattbot.common import digest
from wattbot.retrieval.neural_assets import load_asset
from wattbot.retrieval.neural_context import passage_windows
from wattbot.retrieval.neural_backend import library_versions, load_neural_model


class PassageReranker:
    def __init__(self, assets: Path, device: str = "cpu", batch_size: int = 16,
                 max_length: int = 512, body_tokens: int = 320, quantization: str = "none",
                 backend: str = "torch", threads: int = 4):
        self.asset = load_asset(assets, "reranker")
        self.batch_size = batch_size
        self.body_tokens = body_tokens
        self.model = load_neural_model("reranker", self.asset, assets, device, backend, threads)
        self.model.max_length = max_length
        if quantization == "dynamic-int8":
            if device != "cpu" or backend != "torch":
                raise ValueError("Dynamic INT8 is a CPU-only backend")
            import torch
            core = self.model.model if hasattr(self.model, "model") else self.model[0].model
            torch.ao.quantization.quantize_dynamic(core, {torch.nn.Linear},
                                                   dtype=torch.qint8, inplace=True)
        self.max_length = max_length
        self.tokenizer = self.model.tokenizer
        self.window_cache: dict[str, list[dict]] = {}
        self.fingerprint = {"model_id": self.asset["model_id"], "revision": self.asset["revision"],
                            "batch_size": batch_size, "max_length": max_length,
                            "body_tokens": body_tokens, "aggregation": "max", "dtype": "float32",
                            "quantization": quantization, "backend": backend,
                            "libraries": library_versions()}

    def windows(self, chunk: dict) -> list[dict]:
        key = digest([chunk["chunk_id"], chunk["text"], chunk["title"], chunk["section_path"]])
        if key not in self.window_cache:
            self.window_cache[key] = passage_windows(chunk, self.tokenizer, self.body_tokens)
        return self.window_cache[key]


