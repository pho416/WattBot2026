"""Development-only Phase 2 CLI. Validation is intentionally unavailable here."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from .common import atomic_json, digest, file_hash, read_csv, read_jsonl, reference_ids, write_csv, write_jsonl
from .evaluation import FLAGS, aggregate, question_metrics
from .neural_retrieval import MODES, NeuralRetriever
from .phase2_resources import MemoryMonitor, directory_bytes, hardware


def development_rows(train: Path, split: Path) -> list[dict]:
    split_data = json.loads(split.read_text(encoding="utf-8"))
    ids = set(split_data["development"])
    if ids.intersection(split_data["validation"]):
        raise ValueError("Overlapping split partitions")
    # Discard validation rows before any experiment inspects labels or question text.
    rows = [r for r in read_csv(train) if r["id"] in ids]
    if {r["id"] for r in rows} != ids:
        raise ValueError("Development IDs do not match the preserved split")
    return rows


def compact_hit(hit: dict) -> dict:
    keys = ["rank", "chunk_id", "doc_id", "ref_id", "title", "section_id", "section", "section_path",
            "page_number", "content_type", "score", "score_type", "reranked", "window_id", "char_start", "char_end", "row_range"]
    result = {k: hit[k] for k in keys if k in hit}
    result["text"] = hit.get("selected_text", hit["text"])
    return result


def benchmark(args: argparse.Namespace) -> dict:
    monitor = MemoryMonitor()
    env = hardware()
    if args.mode != "A":
        import torch
        torch.set_num_threads(args.threads)
        torch.manual_seed(2026)
        torch.use_deterministic_algorithms(True)
        env.update(torch_threads=torch.get_num_threads(), cuda_available=torch.cuda.is_available(), torch_build=torch.__version__)
        if args.device == "cuda":
            torch.cuda.reset_peak_memory_stats()
            env["gpu"] = torch.cuda.get_device_name()
    start = time.perf_counter()
    retriever = NeuralRetriever(args.mode, args.bm25, args.assets, args.dense, args.device,
                                args.batch_size, args.depth, args.doc_budget, args.passages,
                                args.rrf_constant, args.body_tokens, args.quantization, args.backend, args.threads)
    startup_seconds = time.perf_counter() - start
    rows = development_rows(args.train, args.split)
    if args.limit:
        rows = rows[:args.limit]
    config = {"retrieval": retriever.fingerprint, "threads": args.threads,
              "split_sha256": file_hash(args.split), "train_sha256": file_hash(args.train),
              "question_ids": [r["id"] for r in rows], "partition": "development", "schema": 1}
    config["run_id"] = digest(config)
    out = args.output / args.mode
    out.mkdir(parents=True, exist_ok=True)
    run_path = out / "configuration.json"
    if run_path.exists() and json.loads(run_path.read_text(encoding="utf-8")) != config:
        raise ValueError("Run directory has a different model/configuration; choose another --output")
    atomic_json(run_path, config)
    # No cached model scores participate in live latency. Resume reuses the original
    # per-query timing, clearly counted as resumed rather than a new measurement.
    retriever.search("energy consumption")
    records, live = [], 0
    query_start = time.perf_counter()
    for i, q in enumerate(rows):
        path = out / "questions" / f'{q["id"]}.json'
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["run_id"] != config["run_id"]:
                raise ValueError("Stale per-question result")
        else:
            begin = time.perf_counter()
            ranked, diagnostics = retriever.search(q["question"])
            latency = (time.perf_counter() - begin) * 1000
            live += 1
            full_ids = [h["doc_id"] for h in ranked]
            gold = reference_ids(q["ref_id"])
            hits = [compact_hit(h) | {"passages": [compact_hit(p) for p in h.get("passages", [h])]} for h in ranked[:20]]
            candidates = diagnostics.get("candidate_document_ids", [])
            record = {"run_id": config["run_id"], "id": q["id"], "query": q["question"],
                      "gold": gold, "predicted": full_ids, "hits": hits, "latency_ms": latency,
                      "cohort": q.get("Cohort", "unknown"), "types": [f for f in FLAGS if q.get(f) == "1"],
                      "metrics": question_metrics(gold, full_ids), "diagnostics": diagnostics,
                      "candidate_gold_fraction": len(set(gold).intersection(candidates)) / len(gold) if gold and candidates else None,
                      "gold_ranks": {g: full_ids.index(g) + 1 if g in full_ids else None for g in gold}}
            atomic_json(path, record)
        records.append(record)
        if (i + 1) % 5 == 0 or i + 1 == len(rows):
            elapsed = time.perf_counter() - query_start
            print(f"{args.mode}: {i+1}/{len(rows)} development queries, {elapsed:.1f}s, last {record['latency_ms']:.0f}ms", flush=True)
    resources = monitor.finish()
    if args.device == "cuda":
        import torch
        resources.update(cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(), cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved())
    else:
        resources.update(cuda_peak_allocated_bytes=None, cuda_peak_reserved_bytes=None)
    result = {"name": MODES[args.mode], "configuration": config,
              "protocol": {"partition": "development", "validation_evaluated": False,
                           "evidence_recall_evaluated": False, "latency": "warm live single-query end-to-end, excluding startup and label/serialization work",
                           "resumed_queries": len(rows) - live, "live_queries_this_session": live,
                           "tail_policy": "reranked prefix, then all remaining retrieval documents; no mixed score scales"},
              "overall": aggregate(records),
              "by_question_type": {f: aggregate([r for r in records if f in r["types"]]) for f in FLAGS},
              "by_cohort": {c: aggregate([r for r in records if r["cohort"] == c]) for c in sorted({r["cohort"] for r in records})},
              "runtime": {"model_and_index_load_seconds": startup_seconds, "this_session_query_loop_seconds": time.perf_counter() - query_start,
                          "summed_live_query_seconds_original_measurements": sum(r["latency_ms"] for r in records) / 1000},
              "hardware": env, "memory": resources,
              "sizes": {"bm25_index_bytes": directory_bytes(args.bm25),
                        "dense_index_bytes": directory_bytes(args.dense) if args.mode in {"C", "D", "E"} else None},
              "coverage": {"ranked_documents_min": min((len(r["predicted"]) for r in records), default=0),
                           "ranked_documents_max": max((len(r["predicted"]) for r in records), default=0),
                           "reranked_documents_mean": sum(r["diagnostics"].get("reranked_documents", 0) for r in records) / len(records),
                           "reranker_pairs_mean": sum(r["diagnostics"].get("pairs", 0) for r in records) / len(records),
                           "overlength_pairs": sum(r["diagnostics"].get("overlength_pairs", 0) for r in records),
                           "candidate_gold_fraction_mean": sum(r["candidate_gold_fraction"] for r in records if r["candidate_gold_fraction"] is not None) / max(1, sum(r["candidate_gold_fraction"] is not None for r in records))}}
    history = out / "execution_sessions.json"
    sessions = json.loads(history.read_text()) if history.exists() else []
    sessions.append({"live_queries": live, "startup_seconds": startup_seconds, "memory": resources})
    atomic_json(history, sessions)
    result["memory"]["peak_rss_bytes_across_sessions"] = max(s["memory"]["peak_rss_bytes_sampled"] for s in sessions)
    atomic_json(out / "metrics.json", result)
    write_jsonl(out / "predictions.jsonl", records)
    flat = [{"id": r["id"], "query": r["query"], "types": ";".join(r["types"]),
             "gold": json.dumps(r["gold"]), "predicted": json.dumps(r["predicted"]),
             "gold_ranks": json.dumps(r["gold_ranks"]), "latency_ms": r["latency_ms"], **r["metrics"]} for r in records]
    fields = list(dict.fromkeys(k for r in flat for k in r))
    write_csv(out / "predictions.csv", flat, fields)
    write_csv(out / "failures.csv", [r for r in flat if r["eligible"] and (r["hit_rate@1"] == 0 or r["recall@20"] < 1)], fields)
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch-model")
    fetch.add_argument("role", choices=["reranker", "embedding"])
    fetch.add_argument("--assets", type=Path, default=Path("data/phase2/models"))
    fetch.add_argument("--revision")
    run = sub.add_parser("benchmark")
    run.add_argument("--mode", required=True, choices=list(MODES))
    run.add_argument("--bm25", type=Path, default=Path("indexes/bm25"))
    run.add_argument("--assets", type=Path, default=Path("data/phase2/models"))
    run.add_argument("--dense", type=Path, default=Path("indexes/phase2/bge"))
    run.add_argument("--train", type=Path, default=Path("data/raw/train_QA.csv"))
    run.add_argument("--split", type=Path, default=Path("data/splits/retrieval_seed2026.json"))
    run.add_argument("--output", type=Path, default=Path("outputs/phase2/runs"))
    run.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    run.add_argument("--threads", type=int, default=4)
    run.add_argument("--batch-size", type=int, default=16)
    run.add_argument("--depth", type=int, default=200)
    run.add_argument("--doc-budget", type=int, default=40)
    run.add_argument("--passages", type=int, default=3)
    run.add_argument("--rrf-constant", type=int, default=60)
    run.add_argument("--body-tokens", type=int, default=320)
    run.add_argument("--quantization", choices=["none", "dynamic-int8"], default="none")
    run.add_argument("--backend", choices=["torch", "onnx"], default="torch")
    run.add_argument("--limit", type=int)
    build = sub.add_parser("build-dense")
    build.add_argument("--chunks", type=Path, default=Path("data/processed/chunks.jsonl"))
    build.add_argument("--assets", type=Path, default=Path("data/phase2/models"))
    build.add_argument("--output", type=Path, default=Path("indexes/phase2/bge"))
    build.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    build.add_argument("--batch-size", type=int, default=32)
    build.add_argument("--threads", type=int, default=4)
    build.add_argument("--limit", type=int)
    build.add_argument("--quantization", choices=["none", "dynamic-int8"], default="none")
    build.add_argument("--backend", choices=["torch", "onnx"], default="torch")
    summarize = sub.add_parser("report")
    summarize.add_argument("--runs", type=Path, default=Path("outputs/phase2/runs"))
    summarize.add_argument("--output", type=Path, default=Path("outputs/phase2"))
    args = p.parse_args()
    if args.command == "fetch-model":
        from .neural_assets import fetch_model
        result = fetch_model(args.role, args.assets, args.revision)
    elif args.command == "benchmark":
        result = benchmark(args)
        result = {"name": result["name"], "overall": result["overall"], "coverage": result["coverage"], "memory": result["memory"]}
    elif args.command == "build-dense":
        from .dense import build_dense
        result = build_dense(args.chunks, args.assets, args.output, args.device, args.batch_size, args.threads, args.limit, args.quantization, args.backend)
    else:
        from .phase2_report import make_report
        result = make_report(args.runs, args.output)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
