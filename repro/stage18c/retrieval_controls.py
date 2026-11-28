"""Stage 18C — Independent lexical retrieval controls (depth, RRF cutoff, node-kind-aware admission).

All functions operate read-only over the existing Stage 13 FTS5 index (``lr.Index`` + SQLite ``node_fts``).
Nothing mutates canonical Stage 13/16/17 retrieval or ranking.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence

TABLE_STRUCTURAL_RE = re.compile(
    r"(?i)(?:\btable\s+\d+|\bappendix\s+table|\|\s*[^|\n]+\s*\||\b(?:row|column)\s+header)",
)


def classify_node_kind(node_id: str, raw_kind: str, text: str) -> str:
    """Classify a corpus node into ``table_structural``, ``paragraph``, or ``sentence``."""
    rk = (raw_kind or "").strip().lower()
    if TABLE_STRUCTURAL_RE.search(text or ""):
        return "table_structural"
    if rk == "paragraph" or (":p" in node_id and ":s" not in node_id):
        return "paragraph"
    return "sentence"


@dataclass(frozen=True)
class RetrievalTreatment:
    name: str
    mode: str  # "fusion" | "bm25l_only"
    fusion_list_depth: int = 96
    handoff_limit: int = 16
    rrf_k: int = 60
    kind_aware: bool = False
    min_sentence: int = 0
    min_paragraph: int = 0
    min_table_structural: int = 0
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Independent ablations evaluated before any combination:
TREATMENTS: dict[str, RetrievalTreatment] = {
    "B0_baseline_F1": RetrievalTreatment(
        "B0_baseline_F1", "fusion", fusion_list_depth=96, handoff_limit=16, rrf_k=60,
        kind_aware=False, description="Frozen Stage 16/17 baseline F1 (depth=96, RRF k=60, cutoff=16)",
    ),
    "L1_pure_bm25l_ctrl": RetrievalTreatment(
        "L1_pure_bm25l_ctrl", "bm25l_only", fusion_list_depth=96, handoff_limit=16, rrf_k=60,
        kind_aware=False, description="Known-failing pure BM25L control (verifies q469 short-node displacement guard)",
    ),
    "T1_depth192": RetrievalTreatment(
        "T1_depth192", "fusion", fusion_list_depth=192, handoff_limit=16, rrf_k=60,
        kind_aware=False, description="Independent ablation: retriever depth 96->192, RRF cutoff fixed at 16",
    ),
    "T2_cutoff24": RetrievalTreatment(
        "T2_cutoff24", "fusion", fusion_list_depth=96, handoff_limit=24, rrf_k=60,
        kind_aware=False, description="Independent ablation: RRF handoff cutoff 16->24, depth fixed at 96",
    ),
    "T2_cutoff32": RetrievalTreatment(
        "T2_cutoff32", "fusion", fusion_list_depth=96, handoff_limit=32, rrf_k=60,
        kind_aware=False, description="Independent ablation: RRF handoff cutoff 16->32, depth fixed at 96",
    ),
    "T3_kind_aware_16": RetrievalTreatment(
        "T3_kind_aware_16", "fusion", fusion_list_depth=96, handoff_limit=16, rrf_k=60,
        kind_aware=True, min_sentence=8, min_paragraph=4, min_table_structural=2,
        description="Independent ablation (R1-A wide floors): cutoff=16 (floors: 8 sent, 4 para, 2 table)",
    ),
    "T3b_kind_guard_tbl2": RetrievalTreatment(
        "T3b_kind_guard_tbl2", "fusion", fusion_list_depth=96, handoff_limit=16, rrf_k=60,
        kind_aware=True, min_sentence=0, min_paragraph=0, min_table_structural=2,
        description="Independent ablation (R1-A surgical table floor): top-14 RRF untouched + 2 bounded table/structural slots at cutoff=16",
    ),
    "T4_combined_kind24": RetrievalTreatment(
        "T4_combined_kind24", "fusion", fusion_list_depth=96, handoff_limit=24, rrf_k=60,
        kind_aware=True, min_sentence=12, min_paragraph=6, min_table_structural=3,
        description="Combined R1-A + cutoff=24 (floors: 12 sent, 6 para, 3 table; depth=96)",
    ),
    "T4b_depth192_tbl2": RetrievalTreatment(
        "T4b_depth192_tbl2", "fusion", fusion_list_depth=192, handoff_limit=16, rrf_k=60,
        kind_aware=True, min_sentence=0, min_paragraph=0, min_table_structural=2,
        description="Combined T1 (depth=192) + T3b (surgical 2-slot table floor) at fixed cutoff=16",
    ),
}


def rrf_fuse_ranked(lists: Sequence[Sequence[str]], *, k: int = 60) -> tuple[list[str], dict[str, float]]:
    scores: dict[str, float] = defaultdict(float)
    for lst in lists:
        for rank, nid in enumerate(lst, 1):
            scores[nid] += 1.0 / (k + rank)
    ordered = sorted(scores, key=lambda n: (-scores[n], n))
    return ordered, dict(scores)


def kind_aware_admit(
    ranked_ids: Sequence[str],
    *,
    limit: int,
    kind_of: Mapping[str, str],
    min_sentence: int,
    min_paragraph: int,
    min_table_structural: int,
) -> list[dict[str, Any]]:
    """Bounded node-kind-aware admission from an RRF-ranked candidate list.

    Preserves short sentence nodes (q469 guard), paragraph nodes, and table/structural nodes within
    the exact same ``limit`` budget. Returns ``[{node_id, kind, rrf_rank, admission_reason}]`` in
    rank-preserving order.
    """
    if min_sentence + min_paragraph + min_table_structural > limit:
        raise ValueError("Sum of kind floors exceeds handoff limit")
    floors = {
        "sentence": min_sentence,
        "paragraph": min_paragraph,
        "table_structural": min_table_structural,
    }
    admitted: list[dict[str, Any]] = []
    seen: set[str] = set()
    counts: dict[str, int] = defaultdict(int)
    rank_of = {nid: r for r, nid in enumerate(ranked_ids, 1)}

    # Pass 1: admit top-ranked items for each kind up to its bounded floor (preserves short & structural nodes)
    for target_kind, floor in floors.items():
        if floor <= 0:
            continue
        for nid in ranked_ids:
            if counts[target_kind] >= floor or len(admitted) >= limit:
                break
            if nid in seen:
                continue
            k = kind_of.get(nid, "sentence")
            if k == target_kind:
                seen.add(nid)
                counts[k] += 1
                admitted.append({
                    "node_id": nid,
                    "node_kind": k,
                    "rrf_rank": rank_of[nid],
                    "admission_reason": f"kind_floor:{target_kind}",
                })

    # Pass 2: fill remaining slots strictly by RRF rank
    for nid in ranked_ids:
        if len(admitted) >= limit:
            break
        if nid in seen:
            continue
        seen.add(nid)
        k = kind_of.get(nid, "sentence")
        counts[k] += 1
        admitted.append({
            "node_id": nid,
            "node_kind": k,
            "rrf_rank": rank_of[nid],
            "admission_reason": "rrf_top",
        })

    # Keep original RRF rank order among admitted nodes
    admitted.sort(key=lambda x: x["rrf_rank"])
    return admitted


def run_per_query_retrieval(
    bm25_ids: Sequence[str],
    bm25l_ids: Sequence[str],
    treatment: RetrievalTreatment,
    *,
    kind_of: Mapping[str, str],
) -> list[dict[str, Any]]:
    """Run one treatment on pre-computed BM25 and BM25L ranked lists for a single query."""
    if treatment.mode == "bm25l_only":
        top = list(bm25l_ids[: treatment.handoff_limit])
        return [
            {
                "node_id": nid,
                "node_kind": kind_of.get(nid, "sentence"),
                "rrf_rank": r,
                "admission_reason": "bm25l_only",
                "score": 1.0 / (treatment.rrf_k + r),
            }
            for r, nid in enumerate(top, 1)
        ]

    b_cut = list(bm25_ids[: treatment.fusion_list_depth])
    l_cut = list(bm25l_ids[: treatment.fusion_list_depth])
    fused, scores = rrf_fuse_ranked([b_cut, l_cut], k=treatment.rrf_k)
    if treatment.kind_aware:
        admitted = kind_aware_admit(
            fused,
            limit=treatment.handoff_limit,
            kind_of=kind_of,
            min_sentence=treatment.min_sentence,
            min_paragraph=treatment.min_paragraph,
            min_table_structural=treatment.min_table_structural,
        )
        for item in admitted:
            item["score"] = scores[item["node_id"]]
        return admitted
    return [
        {
            "node_id": nid,
            "node_kind": kind_of.get(nid, "sentence"),
            "rrf_rank": r,
            "admission_reason": "rrf_top",
            "score": scores[nid],
        }
        for r, nid in enumerate(fused[: treatment.handoff_limit], 1)
    ]


def aggregate_cross_query_rrf(
    per_query_hits: Sequence[Sequence[Mapping[str, Any]]],
    *,
    k: int = 60,
) -> list[dict[str, Any]]:
    """Cross-query RRF aggregation matching ``stage8d_hybrid.aggregate_query_rankings``."""
    scores: dict[str, float] = defaultdict(float)
    meta: dict[str, dict[str, Any]] = {}
    for qi, hits in enumerate(per_query_hits):
        for rank, h in enumerate(hits, 1):
            nid = h["node_id"]
            scores[nid] += 1.0 / (k + rank)
            if nid not in meta:
                meta[nid] = {
                    "node_id": nid,
                    "node_kind": h.get("node_kind", "sentence"),
                    "admission_reasons": [],
                    "query_ranks": {},
                }
            meta[nid]["query_ranks"][qi] = rank
            if h.get("admission_reason") not in meta[nid]["admission_reasons"]:
                meta[nid]["admission_reasons"].append(h.get("admission_reason"))
    ordered = sorted(scores, key=lambda n: (-scores[n], n))
    return [
        {
            **meta[nid],
            "agg_rank": r,
            "agg_score": round(scores[nid], 6),
        }
        for r, nid in enumerate(ordered, 1)
    ]
