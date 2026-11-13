"""Phase 2 retrieval alongside the untouched Phase 1 implementation."""
from __future__ import annotations

import time
from pathlib import Path

from .common import file_hash
from .fusion import group_documents, reciprocal_rank_fusion, select_candidate_documents
from .retrieval import Retriever

MODES = {"A": "BM25", "B": "BM25 + MiniLM", "C": "BGE dense", "D": "BM25 + BGE RRF", "E": "Hybrid + MiniLM"}


class NeuralRetriever:
    def __init__(self, mode: str, bm25: Path, assets: Path, dense: Path,
                 device: str = "cpu", batch_size: int = 16, depth: int = 200,
                 doc_budget: int = 40, passages: int = 3, rrf_constant: int = 60,
                 body_tokens: int = 320, quantization: str = "none", backend: str = "torch", threads: int = 4):
        if mode not in MODES or depth <= 0 or doc_budget < 20 or passages <= 0:
            raise ValueError("Invalid mode or candidate budget")
        self.mode, self.depth, self.doc_budget, self.passages = mode, depth, doc_budget, passages
        self.rrf_constant = rrf_constant
        self.bm25 = Retriever(bm25)
        self.dense = self.reranker = None
        if mode in {"C", "D", "E"}:
            from .dense import DenseRetriever
            self.dense = DenseRetriever(dense, assets, device=device, batch_size=batch_size, threads=threads)
            if self.dense.manifest["fingerprint"]["chunks_sha256"] != self.bm25.manifest["fingerprint"]["chunks_sha256"]:
                raise ValueError("Dense and BM25 corpora differ")
        if mode in {"B", "E"}:
            from .reranking import PassageReranker
            self.reranker = PassageReranker(assets, device, batch_size, body_tokens=body_tokens,
                                            quantization=quantization, backend=backend, threads=threads)
        names = ["neural_retrieval.py", "fusion.py"]
        if self.reranker:
            names += ["reranking.py", "neural_context.py", "neural_backend.py"]
        if self.dense:
            names += ["dense.py", "neural_context.py"]
        self.fingerprint = {"mode": mode, "bm25_index_id": self.bm25.manifest["index_id"],
                            "dense": self.dense.manifest["index_id"] if self.dense else None,
                            "reranker": self.reranker.fingerprint if self.reranker else None,
                            "depth": depth, "doc_budget": doc_budget, "passages": passages,
                            "rrf_constant": rrf_constant, "rrf_weights": [1, 1], "device": device,
                            "source_sha256": {n: file_hash(Path(__file__).with_name(n)) for n in sorted(set(names))}}

    def search(self, query: str) -> tuple[list[dict], dict]:
        stages = {}
        start = time.perf_counter()
        # A uses the exact Phase 1 entry point, including its representative-chunk tie policy.
        if self.mode == "A":
            documents = self.bm25.search(query, top_k=len(self.bm25.doc_ids))
            return [d | {"passages": [d], "score_type": "bm25", "reranked": False} for d in documents], {
                "ranked_documents": len(documents), "reranked_documents": 0,
                "tail_documents": len(documents), "pairs": 0, "stages_ms": {"bm25": (time.perf_counter() - start) * 1000}}
        bm_hits = []
        if self.mode != "C":
            bm_hits = self.bm25.search(query, top_k=len(self.bm25.chunks), deduplicate=False)
        bm_docs = group_documents(bm_hits, self.passages)
        stages["bm25"] = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        dense_hits = self.dense.search_chunks(query) if self.dense else []
        dense_docs = group_documents(dense_hits, self.passages)
        stages["dense_query_encoding_and_search"] = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        if self.mode == "B":
            documents = bm_docs
            candidate_ids = select_candidate_documents(documents, [], self.doc_budget, 0)
            candidates = [p for d in documents if d["doc_id"] in candidate_ids for p in d["passages"]]
        elif self.mode == "C":
            documents, candidates, candidate_ids = dense_docs, [], []
        else:
            fused = reciprocal_rank_fusion([bm_hits[:self.depth], dense_hits[:self.depth]], self.rrf_constant)
            documents = group_documents(fused, self.passages)
            seen = {d["doc_id"] for d in documents}
            # Keep a clearly marked tail; only the prefix is ordered by truncated-depth RRF.
            for d in bm_docs + dense_docs:
                if d["doc_id"] not in seen:
                    documents.append(d | {"score_type": "retrieval_tail"})
                    seen.add(d["doc_id"])
            candidate_ids = select_candidate_documents(documents, bm_docs, self.doc_budget, 20)
            maps = [{d["doc_id"]: d["passages"] for d in ds} for ds in (group_documents(fused, self.passages), bm_docs, dense_docs)]
            candidates = []
            for doc_id in candidate_ids:
                chosen = []
                # One seed from each branch before filling remaining slots: retain diversity.
                for pool in [m.get(doc_id, [])[:1] for m in maps] + [m.get(doc_id, []) for m in maps]:
                    for p in pool:
                        if p["chunk_id"] not in {h["chunk_id"] for h in chosen} and len(chosen) < self.passages:
                            chosen.append(p)
                candidates.extend(chosen)
        stages["fusion_and_candidate_selection"] = (time.perf_counter() - start) * 1000
        if self.reranker:
            documents, info = self.reranker.rerank(query, candidates, documents, self.passages)
        else:
            info = {"pairs": 0, "reranked_documents": 0, "tail_documents": len(documents)}
            kind = "cosine" if self.mode == "C" else "rrf"
            documents = [d | {"score_type": d.get("score_type", kind), "reranked": False} for d in documents]
        info.update(candidate_document_ids=candidate_ids, ranked_documents=len(documents), stages_ms=stages)
        return [d | {"rank": i + 1} for i, d in enumerate(documents)], info

