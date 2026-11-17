"""Deterministic reciprocal-rank fusion of passage candidates."""
from __future__ import annotations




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



