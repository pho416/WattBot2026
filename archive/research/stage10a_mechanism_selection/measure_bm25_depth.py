from __future__ import annotations

import csv
import hashlib
import json
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = pathlib.Path(__file__).resolve().parent
PLANNER_DIR = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29/planner"


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from wattbot.sparse import Retriever

    queries: list[tuple[str, int, str]] = []
    for path in sorted(PLANNER_DIR.glob("q*.json")):
        frozen = json.loads(path.read_text(encoding="utf-8-sig"))
        if len(frozen.get("queries", [])) != 3:
            raise RuntimeError(f"Unexpected frozen planner output: {path}")
        queries.extend((frozen["question_id"], i, q) for i, q in enumerate(frozen["queries"]))
    if len({q[0] for q in queries}) != 24 or len(queries) != 72:
        raise RuntimeError("Expected the 24 frozen campaign planner outputs")

    retriever = Retriever(ROOT / "indexes/bm25")
    # Warm mmap pages so reported medians describe the repeated retrieval workload.
    for _, _, query in queries[:3]:
        retriever.search(query, top_k=80, deduplicate=False)

    rows = []
    for question_id, query_index, query in queries:
        for top_k in (80, 100, 120):
            durations = []
            hits = None
            for _ in range(3):
                started = time.perf_counter()
                hits = retriever.search(query, top_k=top_k, deduplicate=False)
                durations.append(time.perf_counter() - started)
            assert hits is not None
            rows.append({
                "question_id": question_id,
                "planner_query_index": query_index,
                "top_k": top_k,
                "positive_candidate_count": len(hits),
                "median_cpu_seconds": f"{statistics.median(durations):.6f}",
                "repeat_seconds": json.dumps([round(x, 6) for x in durations]),
                "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
            })
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "BM25_DEPTH_WORKLOAD.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({
        "questions": 24,
        "planner_queries": 72,
        "repetitions_per_query_depth": 3,
        "latency_sum_of_medians_seconds": {
            str(k): round(sum(float(r["median_cpu_seconds"]) for r in rows if r["top_k"] == k), 6)
            for k in (80, 100, 120)
        },
        "candidate_count_total": {
            str(k): sum(r["positive_candidate_count"] for r in rows if r["top_k"] == k)
            for k in (80, 100, 120)
        },
        "provider_calls": 0,
        "labels_read": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
