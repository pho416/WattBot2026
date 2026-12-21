"""Persist a bm25s index separately from parsing and querying."""
from __future__ import annotations

import json
from importlib.metadata import version
from pathlib import Path
import bm25s

from wattbot.common import atomic_json, digest, file_hash, read_jsonl, write_jsonl

TOKEN_PATTERN = r"(?u)\b\w+\b"


def tokenize(texts: list[str]) -> bm25s.tokenization.Tokenized:
    return bm25s.tokenize(texts, token_pattern=TOKEN_PATTERN, stopwords="english", show_progress=False)


def index_text(chunk: dict) -> str:
    return "\n".join([chunk["title"], " > ".join(chunk["section_path"]), chunk["text"]])


def build_index(chunks_path: Path, output: Path, k1: float = 1.5, b: float = 0.75) -> dict:
    if k1 <= 0 or not 0 <= b <= 1:
        raise ValueError("Require k1 > 0 and 0 <= b <= 1")
    chunks = read_jsonl(chunks_path)
    if not chunks:
        raise ValueError("Cannot index empty corpus")
    if len({c["chunk_id"] for c in chunks}) != len(chunks):
        raise ValueError("Duplicate chunk ids")
    fingerprint = {"chunks_sha256": file_hash(chunks_path), "bm25s": version("bm25s"),
                   "indexer_source_sha256": file_hash(Path(__file__)),
                   "method": "lucene", "k1": k1, "b": b, "token_pattern": TOKEN_PATTERN,
                   "stopwords": "english", "metadata": "title + section_path + text", "schema": 1}
    manifest = output / "manifest.json"
    if manifest.exists():
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        if previous["fingerprint"] == fingerprint:
            return previous | {"cached": True}
        raise ValueError("Index exists with different inputs/config. Choose a new --index directory.")
    output.mkdir(parents=True, exist_ok=True)
    model = bm25s.BM25(k1=k1, b=b, method="lucene", backend="numpy")
    model.index(tokenize([index_text(c) for c in chunks]), show_progress=False)
    model.save(str(output), show_progress=False)
    write_jsonl(output / "chunks.jsonl", chunks)
    result = {"fingerprint": fingerprint, "index_id": digest(fingerprint), "chunks": len(chunks),
              "documents": len({c["doc_id"] for c in chunks})}
    atomic_json(manifest, result)
    return result

