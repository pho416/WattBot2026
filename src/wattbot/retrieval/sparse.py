"""Chunk ranking and exact document deduplication by maximum chunk score."""
from __future__ import annotations

import json
from pathlib import Path
import bm25s
import numpy as np

from wattbot.common import read_jsonl
from wattbot.corpus.indexing import TOKEN_PATTERN


class Retriever:
    def __init__(self, index: Path):
        self.manifest = json.loads((index / "manifest.json").read_text(encoding="utf-8"))
        self.chunks = read_jsonl(index / "chunks.jsonl")
        self.model = bm25s.BM25.load(str(index), mmap=True, load_corpus=False)
        self.doc_ids = sorted({c["doc_id"] for c in self.chunks})
        self.doc_positions = {v: i for i, v in enumerate(self.doc_ids)}
        self.chunk_doc = np.array([self.doc_positions[c["doc_id"]] for c in self.chunks])

    def search(self, query: str, top_k: int = 10, deduplicate: bool = True) -> list[dict]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        # Query-local integer IDs do not share the index vocabulary. Resolve strings
        # through the loaded model, including correct handling of out-of-vocabulary terms.
        tokens = bm25s.tokenize([query], token_pattern=TOKEN_PATTERN, stopwords="english",
                               return_ids=False, show_progress=False)[0]
        if not tokens:
            return []
        scores = self.model.get_scores(tokens)
        positive = np.flatnonzero(scores > 0)
        if deduplicate:
            # Score every chunk; a fixed candidate window can hide distinct papers.
            best = np.full(len(self.doc_ids), -1, dtype=int)
            for idx in positive:
                doc = self.chunk_doc[idx]
                if best[doc] == -1 or scores[idx] > scores[best[doc]]:
                    best[doc] = idx
            indices = [int(i) for i in best if i >= 0]
        else:
            indices = positive.tolist()
        indices.sort(key=lambda i: (-float(scores[i]), self.chunks[i]["doc_id"], self.chunks[i]["chunk_id"]))
        return [self.chunks[i] | {"score": float(scores[i]), "rank": rank + 1}
                for rank, i in enumerate(indices[:top_k])]

