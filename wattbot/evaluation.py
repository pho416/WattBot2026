"""Document retrieval metrics; no answer generation or evidence-recall claims."""
from __future__ import annotations

import json
import platform
import random
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from statistics import mean
import numpy as np

from .common import atomic_json, digest, file_hash, read_csv, reference_ids, write_csv
from .retrieval import Retriever

KS = (1, 5, 10, 20)
FLAGS = ("Quote", "Table", "Figure", "Math", "is_NA", "CrossPaper", "Reconcile")


def question_metrics(gold: list[str], predicted: list[str], ks: tuple[int, ...] = KS) -> dict:
    gold_set = set(gold)
    predicted = list(dict.fromkeys(predicted))
    if not gold_set:
        return {"eligible": False}
    ranks = [i + 1 for i, doc in enumerate(predicted) if doc in gold_set]
    result = {"eligible": True, "mrr": 1 / min(ranks) if ranks else 0.0}
    for k in ks:
        hits = len(gold_set.intersection(predicted[:k]))
        result.update({f"recall@{k}": hits / len(gold_set), f"hit_rate@{k}": float(hits > 0),
                       f"all_refs@{k}": float(hits == len(gold_set)), f"precision@{k}": hits / k})
    return result


def aggregate(records: list[dict]) -> dict:
    eligible = [r["metrics"] for r in records if r["metrics"]["eligible"]]
    keys = [key for key in eligible[0] if key != "eligible"] if eligible else []
    latencies = [r["latency_ms"] for r in records]
    return {"questions": len(records), "citation_eligible_questions": len(eligible),
            "no_reference_questions": len(records) - len(eligible),
            **{key: mean(r[key] for r in eligible) for key in keys},
            "latency_ms_mean": mean(latencies) if latencies else None,
            "latency_ms_p50": float(np.percentile(latencies, 50)) if latencies else None,
            "latency_ms_p95": float(np.percentile(latencies, 95)) if latencies else None}


def make_split(rows: list[dict], path: Path, seed: int = 2026, validation_fraction: float = 0.2) -> dict:
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate question ids")
    identity = digest(sorted([r["id"], r["question"], r.get("Cohort", "unknown")] for r in rows))
    if path.exists():
        split = json.loads(path.read_text(encoding="utf-8"))
        if split["question_fingerprint"] != identity or split["seed"] != seed:
            raise ValueError("Existing split differs from dataset/seed; preserve it and use another path")
        return split
    # Label-free deterministic split: never stratify on gold references or evidence.
    rng = random.Random(seed)
    ids = sorted(r["id"] for r in rows)
    rng.shuffle(ids)
    n = max(1, round(len(ids) * validation_fraction))
    split = {"seed": seed, "validation_fraction": validation_fraction, "question_fingerprint": identity,
             "method": "label-free seeded question-id shuffle; document overlap is allowed",
             "validation": sorted(ids[:n]), "development": sorted(ids[n:])}
    atomic_json(path, split)
    return split


def evaluate(index: Path, train: Path, output: Path, split_path: Path,
             partition: str = "development", seed: int = 2026) -> dict:
    rows = read_csv(train)
    split = make_split(rows, split_path, seed)
    if partition != "all":
        selected = set(split[partition])
        rows = [r for r in rows if r["id"] in selected]
    retriever = Retriever(index)
    output.mkdir(parents=True, exist_ok=True)
    # Freeze the model *before* consulting labels. Validation is a one-model holdout.
    lock = split_path.with_name("validation_model_lock.json")
    if partition in {"validation", "all"}:
        model_id = retriever.manifest["index_id"]
        frozen = {"index_id": model_id, "split_sha256": file_hash(split_path),
                  "retrieval_source_sha256": file_hash(Path(__file__).with_name("retrieval.py")),
                  "indexing_source_sha256": file_hash(Path(__file__).with_name("indexing.py"))}
        if lock.exists() and json.loads(lock.read_text(encoding="utf-8")) != frozen:
            raise ValueError("Validation is locked to a different model/split. Tune only on development.")
        atomic_json(lock, frozen)
    # Warm vocabulary/scoring caches outside the timed loop. No labels used.
    retriever.search("energy consumption", top_k=1)
    records = []
    for q in rows:
        start = time.perf_counter()
        ranked = retriever.search(q["question"], top_k=max(20, len(retriever.doc_ids)))
        latency = (time.perf_counter() - start) * 1000
        gold = reference_ids(q["ref_id"])
        full_ranking = [h["doc_id"] for h in ranked]
        hits = ranked[:20]
        predicted = [h["doc_id"] for h in hits]
        records.append({"id": q["id"], "question": q["question"], "gold": gold,
                        "predicted": predicted, "hits": hits, "latency_ms": latency,
                        "partition": "validation" if q["id"] in split["validation"] else "development",
                        "cohort": q.get("Cohort", "unknown"), "types": [k for k in FLAGS if q.get(k) == "1"],
                        "metrics": question_metrics(gold, full_ranking),
                        "gold_ranks": {doc: full_ranking.index(doc) + 1 if doc in full_ranking else None for doc in gold},
                        "unindexed_gold": sorted(set(gold) - set(retriever.doc_ids))})
    result = {"protocol": {"partition": partition, "split_seed": seed, "split_sha256": file_hash(split_path),
                           "train_sha256": file_hash(train), "index": retriever.manifest,
                           "untuned_baseline": True, "evidence_recall_evaluated": False,
                           "recall_definition": "macro mean of |gold intersection top-k unique docs| / |gold|",
                           "hit_rate_definition": "at least one gold document in top-k",
                           "precision_definition": "|gold intersection top-k| / k (missing slots count as nonrelevant)",
                           "mrr_definition": "reciprocal rank of first gold document across all positively scoring indexed documents",
                           "no_reference_policy": "excluded from citation metrics; counted and timed; retrieval cannot test abstention",
                           "latency": "warm single-query CPU including tokenization, scoring, exact doc dedup and result materialization; excludes index load",
                           "validation_policy": "one frozen untuned model; full-set diagnostics must not guide tuning against this holdout",
                           "python": platform.python_version(),
                           "packages": {p: version(p) for p in ("bm25s", "numpy", "pymupdf", "pymupdf4llm")}},
              "overall": aggregate(records),
              "by_partition": {p: aggregate([r for r in records if r["partition"] == p])
                               for p in ("development", "validation")},
              "by_question_type": {t: aggregate([r for r in records if t in r["types"]]) for t in FLAGS},
              "by_partition_and_type": {p: {t: aggregate([r for r in records if r["partition"] == p and t in r["types"]])
                                             for t in FLAGS} for p in ("development", "validation")},
              "by_cohort": {c: aggregate([r for r in records if r["cohort"] == c])
                            for c in sorted({r["cohort"] for r in records})},
              "gold_coverage": {"questions_with_unindexed_refs": sum(bool(r["unindexed_gold"]) for r in records),
                                "unindexed_ref_ids": dict(Counter(d for r in records for d in r["unindexed_gold"]))}}
    atomic_json(output / "bm25_metrics.json", result)
    predictions, failures = [], []
    for r in records:
        flat = {"id": r["id"], "question": r["question"], "partition": r["partition"], "Cohort": r["cohort"],
                "question_types": ";".join(r["types"]), "gold_ref_ids": json.dumps(r["gold"]),
                "predicted_ref_ids": json.dumps(r["predicted"]), "latency_ms": r["latency_ms"],
                "gold_ranks": json.dumps(r["gold_ranks"]),
                "retrieved_chunks": json.dumps(r["hits"], ensure_ascii=False), **r["metrics"]}
        predictions.append(flat)
        if r["metrics"]["eligible"] and (r["metrics"]["hit_rate@1"] == 0 or r["metrics"]["recall@20"] < 1):
            failures.append({k: v for k, v in flat.items() if k != "retrieved_chunks"} |
                            {"failure_type": "candidate_miss_at20" if r["metrics"]["hit_rate@20"] == 0
                             else "incomplete_refs_at20" if r["metrics"]["recall@20"] < 1 else "ranking_miss_at1",
                             **{f"missing_at_{k}": json.dumps(sorted(set(r["gold"]) - set(r["predicted"][:k]))) for k in KS},
                             "unindexed_gold": json.dumps(r["unindexed_gold"])})
    fields = list(dict.fromkeys(k for p in predictions for k in p))
    write_csv(output / "bm25_predictions.csv", predictions, fields)
    failure_fields = [k for k in fields if k != "retrieved_chunks"] + ["failure_type"] + [f"missing_at_{k}" for k in KS] + ["unindexed_gold"]
    write_csv(output / "retrieval_failures.csv", failures, failure_fields)
    # Deterministic examples: one success, one miss, one multi-reference question.
    examples = []
    predicates = [lambda r: r["metrics"].get("recall@1") == 1,
                  lambda r: r["metrics"].get("recall@20", 1) < 1,
                  lambda r: len(r["gold"]) > 1]
    for predicate in predicates:
        candidate = next((r for r in records if predicate(r) and r["id"] not in {e["id"] for e in examples}), None)
        if candidate is None:
            candidate = next((r for r in records if r["id"] not in {e["id"] for e in examples}), None)
        if candidate:
            examples.append({k: candidate[k] for k in ("id", "question", "gold", "partition", "metrics")} |
                            {"retrieved_chunks": candidate["hits"][:3]})
    atomic_json(output / "retrieval_examples.json", examples)
    lines = ["# BM25 retrieval examples", "", "Deterministically selected success, miss, and multi-reference cases. No answer generation.", ""]
    for e in examples:
        lines += [f'## {e["id"]} ({e["partition"]})', "", e["question"], "", f'Gold: {e["gold"]}', ""]
        for h in e["retrieved_chunks"]:
            lines += [f'### Rank {h["rank"]}: {h["doc_id"]}, page {h["page_number"]}, score {h["score"]:.4f}',
                      f'Chunk: {h["chunk_id"]}; section: {h["section"]}', "", h["text"], ""]
    (output / "retrieval_examples.md").write_text("\n".join(lines), encoding="utf-8")
    return result

