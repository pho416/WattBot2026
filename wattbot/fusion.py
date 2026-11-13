"""Small deterministic rank fusion and multi-passage document aggregation."""
from __future__ import annotations

from collections import defaultdict


def reciprocal_rank_fusion(rankings: list[list[dict]], constant: int = 60,
                           weights: list[float] | None = None) -> list[dict]:
    if constant <= 0:
        raise ValueError("RRF constant must be positive")
    weights = weights or [1.0] * len(rankings)
    if len(weights) != len(rankings) or any(w < 0 for w in weights):
        raise ValueError("Require one nonnegative weight per ranking")
    pool: dict[str, dict] = {}
    for source, (ranking, weight) in enumerate(zip(rankings, weights)):
        seen = set()
        for rank, hit in enumerate(ranking, 1):
            key = hit["chunk_id"]
            if key in seen:
                continue
            seen.add(key)
            item = pool.setdefault(key, hit | {"score": 0.0, "source_ranks": {}})
            item["score"] += weight / (constant + rank)
            item["source_ranks"][str(source)] = rank
    ordered = sorted(pool.values(), key=lambda h: (-h["score"], h["doc_id"], h["chunk_id"]))
    return [h | {"rank": i + 1} for i, h in enumerate(ordered)]


def group_documents(hits: list[dict], passages_per_doc: int = 3) -> list[dict]:
    if passages_per_doc <= 0:
        raise ValueError("passages_per_doc must be positive")
    groups = defaultdict(list)
    for hit in hits:
        if len(groups[hit["doc_id"]]) < passages_per_doc and hit["chunk_id"] not in {p["chunk_id"] for p in groups[hit["doc_id"]]}:
            groups[hit["doc_id"]].append(hit)
    return [ps[0] | {"passages": ps, "rank": i + 1} for i, ps in enumerate(groups.values())]


def select_candidate_documents(primary: list[dict], anchors: list[dict], budget: int = 40,
                               anchor_count: int = 20) -> list[str]:
    if budget < anchor_count or anchor_count < 0:
        raise ValueError("Document budget must accommodate all anchors")
    selected = []
    for hit in anchors[:anchor_count] + primary:
        if hit["doc_id"] not in selected:
            selected.append(hit["doc_id"])
        if len(selected) == budget:
            break
    return selected

