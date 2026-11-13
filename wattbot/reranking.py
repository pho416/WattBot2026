"""Batched library cross-encoder inference, with multiple windows and a retained tail."""
from __future__ import annotations

import time
from pathlib import Path
import numpy as np

from .common import digest
from .neural_assets import load_asset
from .neural_context import passage_windows
from .neural_backend import library_versions, load_neural_model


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

    def rerank(self, query: str, candidates: list[dict], tail_documents: list[dict],
               keep: int = 3) -> tuple[list[dict], dict]:
        start = time.perf_counter()
        windows, parents = [], []
        for chunk in candidates:
            ws = self.windows(chunk)
            windows.extend(ws)
            parents.extend([chunk] * len(ws))
        if not windows:
            return tail_documents, {"pairs": 0, "reranked_documents": 0, "tail_documents": len(tail_documents)}
        query_ids = self.tokenizer.encode(query, add_special_tokens=False)
        effective_query = query if len(query_ids) <= 96 else self.tokenizer.decode(query_ids[:96], skip_special_tokens=True)
        query_count = min(len(query_ids), 96)
        overlong = sum(w["token_count"] + query_count + 3 > self.max_length for w in windows)
        scores = np.asarray(self.model.predict([(effective_query, w["text"]) for w in windows],
                                               batch_size=self.batch_size, show_progress_bar=False)).reshape(-1)
        if len(scores) != len(windows) or not np.isfinite(scores).all():
            raise ValueError("Invalid reranker output")
        ranked = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), windows[i]["window_id"]))
        documents: dict[str, dict] = {}
        for i in ranked:
            parent, window = parents[i], windows[i]
            doc_id = parent["doc_id"]
            evidence = parent | {"score": float(scores[i]), "score_type": "cross_encoder_logit",
                                 "window_id": window["window_id"], "selected_text": window["text"],
                                 "char_start": window["char_start"], "char_end": window["char_end"],
                                 "row_range": window["row_range"]}
            doc = documents.setdefault(doc_id, evidence | {"reranked": True, "passages": []})
            # Keep different chunks when possible, with multiple useful windows available
            # through the selected-text provenance of each supporting passage.
            if len(doc["passages"]) < keep and parent["chunk_id"] not in {p["chunk_id"] for p in doc["passages"]}:
                doc["passages"].append(evidence)
        result = sorted(documents.values(), key=lambda h: (-h["score"], h["doc_id"]))
        result += [h | {"reranked": False, "score_type": "retrieval_tail"} for h in tail_documents if h["doc_id"] not in documents]
        result = [h | {"rank": i + 1} for i, h in enumerate(result)]
        return result, {"pairs": len(windows), "candidate_chunks": len(candidates),
                        "reranked_documents": len(documents), "tail_documents": len(result) - len(documents),
                        "query_was_truncated": len(query_ids) > 96, "overlength_pairs": overlong,
                        "context_and_inference_ms": (time.perf_counter() - start) * 1000,
                        "ranking_coverage": "reranked prefix followed by all non-reranked retrieval documents; score scales not mixed"}
