"""Command-line entry points for independent pipeline stages."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit")
    audit.add_argument("--metadata", type=Path, default=Path("data/raw/metadata.csv"))
    audit.add_argument("--papers", type=Path, default=Path("data/papers"))
    audit.add_argument("--train", type=Path, default=Path("data/raw/train_QA.csv"))
    audit.add_argument("--test", type=Path, default=Path("data/raw/test_Q.csv"))
    audit.add_argument("--output", type=Path, default=Path("outputs"))
    parse = sub.add_parser("parse")
    parse.add_argument("--metadata", type=Path, default=Path("data/raw/metadata.csv"))
    parse.add_argument("--papers", type=Path, default=Path("data/papers"))
    parse.add_argument("--output", type=Path, default=Path("data/processed"))
    parse.add_argument("--chunk-size", type=int, default=400)
    parse.add_argument("--limit", type=int)
    index = sub.add_parser("index")
    index.add_argument("--chunks", type=Path, default=Path("data/processed/chunks.jsonl"))
    index.add_argument("--index", type=Path, default=Path("indexes/bm25"))
    index.add_argument("--k1", type=float, default=1.5)
    index.add_argument("--b", type=float, default=0.75)
    query = sub.add_parser("query")
    query.add_argument("query")
    query.add_argument("--index", type=Path, default=Path("indexes/bm25"))
    query.add_argument("--top-k", type=int, default=10)
    query.add_argument("--chunks", action="store_true", help="Return chunks without document deduplication")
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--index", type=Path, default=Path("indexes/bm25"))
    evaluate.add_argument("--train", type=Path, default=Path("data/raw/train_QA.csv"))
    evaluate.add_argument("--output", type=Path, default=Path("outputs"))
    evaluate.add_argument("--split", type=Path, default=Path("data/splits/retrieval_seed2026.json"))
    evaluate.add_argument("--partition", choices=["development", "validation", "all"], default="development")
    evaluate.add_argument("--seed", type=int, default=2026)
    report = sub.add_parser("report")
    report.add_argument("--output", type=Path, default=Path("outputs"))
    report.add_argument("--processed", type=Path, default=Path("data/processed"))
    args = vars(p.parse_args())
    command = args.pop("command")
    if command == "audit":
        from .audit import audit as run
    elif command == "parse":
        from .parsing import parse_corpus as run
    elif command == "index":
        from .indexing import build_index
        args["chunks_path"] = args.pop("chunks")
        args["output"] = args.pop("index")
        run = build_index
    elif command == "query":
        from .retrieval import Retriever
        retriever = Retriever(args.pop("index"))
        args["deduplicate"] = not args.pop("chunks")
        run = retriever.search
    elif command == "report":
        from .diagnostics import report as run
    else:
        from .evaluation import evaluate as run
        args["split_path"] = args.pop("split")
    result = run(**args)
    print(json.dumps(result, indent=2, ensure_ascii=True))

