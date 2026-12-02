"""Stage 16 V2: Fusion-Preserving Packer V2 and Safe Experiment-Scoped Dense Deduplication.

Independently configurable components:
  1. ``safe_dedupe_dense_snippets`` / ``safe_dedupe_serialized_context``:
     Removes exact normalized-text duplicates ONLY within the same document (``ref_id``),
     preserving first-occurrence order, table headers, experimental conditions, and merging
     provenance (``merged_node_ids``). Never merges distinct source identities.
  2. ``fusion_preserving_select_and_pack_v2``:
     - Hard dedup restricted strictly to trivial stubs, exact normalized text, or strict
       same-document substring containment (``cand_norm in ex_norm``). Partial overlaps use
       soft utility damping only.
     - Delayed & softer same-document diversity damping (no penalty for 1st/2nd supplemental
       span of a document; unique-span dense counting).
     - Mild byte-aware marginal utility normalization so 5-7 KB off-gold tables do not
       exhaust the 20 KB supplemental budget on incidental keyword overlap.
     - Retrieval rank + requirement coverage prioritized over incidental document diversity.
"""
from __future__ import annotations

from collections import defaultdict
import copy
import re
from typing import Any, Callable, Iterable, Sequence

from repro.stage16.fusion_packer import (
    RankTracker,
    content_tokens,
    is_trivial_stub,
    normalize_text,
    snippet_doc_id,
    token_jaccard,
)
from wattbot.contracts import ContractError
from wattbot.stage8d_hybrid import source_span_key

PACKER_V2_VERSION = "stage16_fusion_packer_v2"


def safe_dedupe_dense_snippets(snippets: Sequence[Any]) -> tuple[list[Any], dict[str, Any]]:
    """Exact-text deduplication within the same document_id, preserving first-occurrence order.

    Merges duplicate ``node_id`` provenance into ``metadata['merged_node_ids']`` on the kept
    copy so no source or node identity is silently discarded.
    """
    kept: list[Any] = []
    index_by_key: dict[tuple[str, str], int] = {}
    removed_count = 0
    removed_bytes = 0
    merged_map: dict[str, list[str]] = defaultdict(list)

    for item in snippets:
        doc = snippet_doc_id(item)
        txt = getattr(item, "text", "") or ""
        nrm = normalize_text(txt)
        nid = str(getattr(item, "node_id", "") or "")
        key = (doc, nrm)
        if nrm and key in index_by_key:
            keep_idx = index_by_key[key]
            keep_nid = str(getattr(kept[keep_idx], "node_id", "") or "")
            if nid and nid != keep_nid:
                merged_map[keep_nid].append(nid)
            removed_count += 1
            removed_bytes += len(txt.encode("utf-8"))
            continue
        cloned = copy.copy(item)
        if hasattr(cloned, "metadata") and isinstance(cloned.metadata, dict):
            cloned.metadata = dict(cloned.metadata)
        index_by_key[key] = len(kept)
        kept.append(cloned)

    for item in kept:
        nid = str(getattr(item, "node_id", "") or "")
        if nid in merged_map and hasattr(item, "metadata") and isinstance(item.metadata, dict):
            item.metadata["merged_node_ids"] = merged_map[nid]

    return kept, {
        "input_count": len(snippets),
        "kept_count": len(kept),
        "removed_exact_dups": removed_count,
        "removed_bytes": removed_bytes,
        "merged_provenance_groups": len(merged_map),
    }


def safe_dedupe_serialized_body(body: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Deduplicate exact normalized-text blocks within the same ``[ref_id=...]`` in a native body.

    Preserves exact prompt header, first-occurrence block ordering, all distinct ``[ref_id=...]``
    sources, figure/table blocks, and the trailing Answer Contract marker byte-for-byte.
    """
    txt = body["messages"][1]["content"]
    m = re.search(r"(Context:\s*\n)(.*?)(\n\nReturn STRICT JSON.*|\Z)", txt, re.S)
    if not m:
        return copy.deepcopy(body), {"removed_exact_dups": 0, "removed_bytes": 0, "input_blocks": 0, "kept_blocks": 0}

    prefix, ctx, suffix = txt[:m.start(2)], m.group(2), m.group(3)
    raw_blocks = [b.strip() for b in re.split(r"\n---\n", ctx) if b.strip()]
    kept_blocks: list[str] = []
    seen_keys: set[tuple[str, str]] = set()
    removed = 0
    removed_bytes = 0

    for b in raw_blocks:
        rm = re.match(r"\[ref_id=([A-Za-z0-9_-]+)\]\s*(.*)", b, re.S)
        ref = rm.group(1) if rm else "__NO_REF__"
        content = rm.group(2).strip() if rm else b
        nrm = normalize_text(content)
        key = (ref, nrm)
        if nrm and key in seen_keys:
            removed += 1
            removed_bytes += len(b.encode("utf-8")) + 5
            continue
        if nrm:
            seen_keys.add(key)
        kept_blocks.append(b)

    new_body = copy.deepcopy(body)
    new_body["messages"][1]["content"] = prefix + "\n---\n".join(kept_blocks) + suffix
    return new_body, {
        "input_blocks": len(raw_blocks),
        "kept_blocks": len(kept_blocks),
        "removed_exact_dups": removed,
        "removed_bytes": removed_bytes,
    }


def is_strictly_contained_same_doc(
    cand_norm: str,
    cand_tokens: set[str],
    existing_same_doc: Sequence[tuple[str, set[str]]],
) -> tuple[bool, float]:
    """Return (is_strictly_contained, max_jaccard) against existing spans from the SAME document.

    Hard-drops ONLY strict substring containment (``len >= 40 and cand_norm in ex_norm``);
    partial overlaps are never hard-dropped and only receive soft utility damping.
    """
    max_j = 0.0
    for ex_norm, ex_toks in existing_same_doc:
        j = token_jaccard(cand_tokens, ex_toks)
        if j > max_j:
            max_j = j
        if len(cand_norm) >= 40 and cand_norm in ex_norm:
            return True, max_j
    return False, max_j


def query_top1_hits(rank_tracker: RankTracker) -> list[str]:
    """The actual rank-1 lexical hit of every planner query.

    ``RankTracker`` propagates each hit's rank onto its ancestor nodes, so several nodes can carry rank 1 for one query; the
    hit itself is the deepest of them (the ancestors form a single chain). Returned in query order.
    """
    best: dict[int, str] = {}
    for nid, per_query in rank_tracker.query_ranks.items():
        for qi, rank in per_query.items():
            if rank == 1 and (qi not in best or nid.count(":") > best[qi].count(":")):
                best[qi] = nid
    return [best[qi] for qi in sorted(best)]


def fusion_preserving_select_and_pack_v2(
    dense_snippets: Sequence[Any],
    candidates: Sequence[Any],
    queries: Sequence[str],
    *,
    request_bytes: Callable[[Sequence[Any]], int],
    supplemental_byte_budget: int,
    max_supplemental_spans: int = 16,
    rank_tracker: RankTracker | None = None,
    c2_requirement_terms: Iterable[str] | None = None,
    dense_doc_alpha: float = 0.06,
    supp_doc_alpha: float = 0.25,
    supp_doc_grace: int = 1,
    overlap_penalty_beta: float = 0.50,
    marginal_weight: float = 0.55,
    subquery_rel_weight: float = 0.30,
    size_norm_pivot_chars: float = 1200.0,
    size_norm_scale_chars: float = 5000.0,
    rrf_k: float = 10.0,
    query_top1_admission: bool = False,
) -> tuple[list[Any], dict[str, Any]]:
    """Stage 16 Packer V2: byte-aware, requirement-first, delayed same-doc diversity.

    ``query_top1_admission`` (opt-in, default off; production behaviour is unchanged when False): the normal utility selection runs
    untouched; afterwards each planner query's actual rank-1 lexical hit that is still missing is inserted at the end of the
    supplemental block, displacing the last-picked unprotected span only when the span cap is full. Every existing duplicate /
    containment / byte-budget check is re-applied to the final selection, so unchanged questions keep their exact selection.
    """
    if supplemental_byte_budget < 0 or max_supplemental_spans < 0:
        raise ContractError("Supplemental evidence budgets must be nonnegative")

    dense = list(dense_snippets)
    base_bytes = request_bytes(dense)
    selected = list(dense)

    known_ids = {getattr(item, "node_id", None) for item in dense}
    span_keys = {key for item in dense if (key := source_span_key(item)) is not None}
    seen_doc_norms: set[tuple[str, str]] = set()
    dense_unique_doc_counts: dict[str, int] = defaultdict(int)
    supp_doc_counts: dict[str, int] = defaultdict(int)
    same_doc_index: dict[str, list[tuple[str, set[str]]]] = defaultdict(list)

    # Index UNIQUE dense spans (so exact dense duplicates do not distort dense_doc_counts)
    covered_tokens: set[str] = set()
    for item in dense:
        txt = getattr(item, "text", "") or ""
        nrm = normalize_text(txt)
        doc = snippet_doc_id(item)
        if nrm and (doc, nrm) in seen_doc_norms:
            continue
        if nrm:
            seen_doc_norms.add((doc, nrm))
        toks = content_tokens(txt)
        if doc:
            dense_unique_doc_counts[doc] += 1
            same_doc_index[doc].append((nrm, toks))
        covered_tokens |= toks

    # Build sub-query requirement sets
    subquery_token_sets: list[set[str]] = []
    for q in queries:
        qt = content_tokens(q)
        if qt:
            subquery_token_sets.append(qt)
    if c2_requirement_terms:
        c2_toks = {t.lower().strip() for t in c2_requirement_terms if t and len(t.strip()) >= 2}
        if c2_toks:
            subquery_token_sets.append(c2_toks)

    audit: list[dict[str, Any]] = []
    pool: list[dict[str, Any]] = []
    seen_cand_ids: set[str] = set()
    dedup_stats = {"trivial_stub": 0, "exact_text": 0, "duplicate_span_key": 0, "strict_containment": 0}

    for pos, item in enumerate(candidates, 1):
        nid = getattr(item, "node_id", None)
        if nid in seen_cand_ids or nid in known_ids:
            continue
        seen_cand_ids.add(nid)
        txt = getattr(item, "text", "") or ""
        nrm = normalize_text(txt)
        doc = snippet_doc_id(item)
        key = source_span_key(item)

        if key is not None and key in span_keys:
            dedup_stats["duplicate_span_key"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "duplicate_authenticated_source_span"})
            continue
        if is_trivial_stub(txt):
            dedup_stats["trivial_stub"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "trivial_boilerplate_stub"})
            continue
        if (doc, nrm) in seen_doc_norms:
            dedup_stats["exact_text"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "duplicate_exact_normalized_text"})
            continue

        toks = content_tokens(txt)
        contained, _ = is_strictly_contained_same_doc(nrm, toks, same_doc_index.get(doc, ()))
        if contained:
            dedup_stats["strict_containment"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "strict_same_doc_substring_containment"})
            continue

        agg_rank, q_ranks = rank_tracker.rank_features(nid or "", pos) if rank_tracker else (pos, {})
        ret_score = 1.0 / (rrf_k + float(agg_rank))
        if q_ranks:
            ret_score += 0.5 * sum(1.0 / (rrf_k + float(r)) for r in q_ranks.values())

        # Mild byte-aware normalization: zero penalty <= 1200 chars, gentle damping for 5-7 KB blocks
        excess_chars = max(0.0, float(len(txt)) - size_norm_pivot_chars)
        size_factor = 1.0 / (1.0 + excess_chars / size_norm_scale_chars)

        pool.append({
            "node_id": nid,
            "pos": pos,
            "item": item,
            "norm": nrm,
            "tokens": toks,
            "doc": doc,
            "chars": len(txt),
            "span_key": key,
            "agg_rank": agg_rank,
            "query_ranks": q_ranks,
            "ret_score": ret_score,
            "size_factor": size_factor,
        })

    added = 0
    remaining = list(pool)
    while remaining and added < max_supplemental_spans:
        sq_uncovered: list[tuple[set[str], float]] = []
        for qt in subquery_token_sets:
            uncov = qt - covered_tokens
            sq_uncovered.append((uncov, len(uncov) / max(1, len(qt))))

        best_idx = -1
        best_util = -1.0
        best_meta: dict[str, Any] = {}
        drop_indices: list[tuple[int, str]] = []

        for i, cand in enumerate(remaining):
            if (cand["doc"], cand["norm"]) in seen_doc_norms:
                drop_indices.append((i, "duplicate_exact_normalized_text"))
                continue
            if cand["span_key"] is not None and cand["span_key"] in span_keys:
                drop_indices.append((i, "duplicate_authenticated_source_span"))
                continue
            contained, max_j = is_strictly_contained_same_doc(
                cand["norm"], cand["tokens"], same_doc_index.get(cand["doc"], ())
            )
            if contained:
                drop_indices.append((i, "strict_same_doc_substring_containment"))
                continue

            marg = 0.0
            sq_rel = 0.0
            if sq_uncovered:
                for (uncov_set, uncov_frac), qt in zip(sq_uncovered, subquery_token_sets):
                    sq_rel += len(cand["tokens"] & qt) / len(qt)
                    if uncov_set:
                        gain = len(cand["tokens"] & uncov_set) / len(uncov_set)
                        marg += gain * (0.5 + 0.5 * uncov_frac)
                marg /= len(sq_uncovered)
                sq_rel /= len(sq_uncovered)

            # Delayed & softer same-document diversity damping:
            # No supplemental penalty for the first (1 + grace) spans of a document!
            d_cnt = dense_unique_doc_counts.get(cand["doc"], 0)
            s_cnt = supp_doc_counts.get(cand["doc"], 0)
            eff_supp = max(0, s_cnt - supp_doc_grace)
            doc_factor = max(0.40, 1.0 / (1.0 + dense_doc_alpha * float(d_cnt) + supp_doc_alpha * float(eff_supp)))
            overlap_factor = max(0.35, 1.0 - overlap_penalty_beta * max_j)
            util = (
                (cand["ret_score"] + marginal_weight * marg + subquery_rel_weight * sq_rel)
                * doc_factor
                * overlap_factor
                * cand["size_factor"]
            )

            if util > best_util + 1e-12 or (abs(util - best_util) <= 1e-12 and (best_idx < 0 or cand["pos"] < remaining[best_idx]["pos"])):
                best_util = util
                best_idx = i
                best_meta = {
                    "utility": round(util, 6),
                    "retrieval_score": round(cand["ret_score"], 6),
                    "marginal_coverage": round(marg, 6),
                    "subquery_rel": round(sq_rel, 6),
                    "doc_factor": round(doc_factor, 4),
                    "overlap_factor": round(overlap_factor, 4),
                    "size_factor": round(cand["size_factor"], 4),
                    "agg_rank": cand["agg_rank"],
                    "query_ranks": cand["query_ranks"],
                }

        if drop_indices:
            for idx_drop, reason in reversed(drop_indices):
                dropped = remaining.pop(idx_drop)
                dedup_stats["strict_containment" if "containment" in reason else "exact_text"] += 1
                audit.append({"node_id": dropped["node_id"], "candidate_rank": dropped["pos"],
                              "decision": "omitted", "reason": reason})
            continue

        if best_idx < 0:
            break

        chosen = remaining.pop(best_idx)
        proposal = selected + [chosen["item"]]
        try:
            size = request_bytes(proposal)
        except Exception:
            audit.append({
                "node_id": chosen["node_id"],
                "candidate_rank": chosen["pos"],
                "decision": "omitted",
                "reason": "route_byte_bound",
                **best_meta,
            })
            continue
        if size - base_bytes > supplemental_byte_budget:
            audit.append({
                "node_id": chosen["node_id"],
                "candidate_rank": chosen["pos"],
                "decision": "omitted",
                "reason": "supplemental_byte_budget",
                "incremental_request_bytes": size - base_bytes,
                **best_meta,
            })
            continue

        selected = proposal
        added += 1
        seen_doc_norms.add((chosen["doc"], chosen["norm"]))
        if chosen["span_key"] is not None:
            span_keys.add(chosen["span_key"])
        if chosen["doc"]:
            supp_doc_counts[chosen["doc"]] += 1
            same_doc_index[chosen["doc"]].append((chosen["norm"], chosen["tokens"]))
        covered_tokens |= chosen["tokens"]
        audit.append({
            "node_id": chosen["node_id"],
            "candidate_rank": chosen["pos"],
            "decision": "included",
            "reason": "stage16_v2_marginal_utility",
            "incremental_request_bytes": size - base_bytes,
            **best_meta,
        })

    for rem in remaining:
        audit.append({
            "node_id": rem["node_id"],
            "candidate_rank": rem["pos"],
            "decision": "omitted",
            "reason": "supplemental_span_limit",
            "agg_rank": rem["agg_rank"],
        })

    if query_top1_admission and rank_tracker is not None:
        protected_ids = query_top1_hits(rank_tracker)
        pool_by_id = {c["node_id"]: c for c in pool}
        omit = lambda cand, reason, **extra: audit.append({"node_id": cand["node_id"], "candidate_rank": cand["pos"], "decision": "omitted", "reason": reason, **extra})  # noqa: E731
        for fid in dict.fromkeys(protected_ids):
            cand = pool_by_id.get(fid)
            if cand is None or any(getattr(x, "node_id", None) == fid for x in selected):
                continue
            audit[:] = [a for a in audit if not (a["node_id"] == fid and a["decision"] == "omitted")]
            cur_norms = {(snippet_doc_id(x), normalize_text(getattr(x, "text", "") or "")) for x in selected}
            cur_keys = {k for x in selected if (k := source_span_key(x)) is not None}
            if (cand["doc"], cand["norm"]) in cur_norms or (cand["span_key"] is not None and cand["span_key"] in cur_keys):
                omit(cand, "duplicate_exact_normalized_text"); continue
            same_doc = [(normalize_text(getattr(x, "text", "") or ""), content_tokens(getattr(x, "text", "") or "")) for x in selected if snippet_doc_id(x) == cand["doc"]]
            if is_strictly_contained_same_doc(cand["norm"], cand["tokens"], same_doc)[0]:
                omit(cand, "strict_same_doc_substring_containment"); continue
            victim = None
            if added >= max_supplemental_spans:
                victims = [x for x in selected[len(dense):] if getattr(x, "node_id", None) not in protected_ids]
                if not victims:
                    omit(cand, "supplemental_span_limit"); continue
                victim = victims[-1]
            proposal = [x for x in selected if x is not victim] + [cand["item"]]
            try:
                size = request_bytes(proposal)
            except Exception:
                omit(cand, "route_byte_bound"); continue
            if size - base_bytes > supplemental_byte_budget:
                omit(cand, "supplemental_byte_budget", incremental_request_bytes=size - base_bytes); continue
            if victim is not None:
                for a in audit:
                    if a["node_id"] == getattr(victim, "node_id", None) and a["decision"] == "included":
                        a["decision"], a["reason"] = "omitted", "displaced_by_query_top1_admission"
            else:
                added += 1
            selected = proposal
            audit.append({"node_id": fid, "candidate_rank": cand["pos"], "decision": "included", "reason": "query_top1_admission",
                          "incremental_request_bytes": size - base_bytes, "agg_rank": cand["agg_rank"], "query_ranks": cand["query_ranks"],
                          "displaced": getattr(victim, "node_id", None)})

    final_bytes = request_bytes(selected)
    return selected, {
        "packer_version": PACKER_V2_VERSION,
        "baseline_request_bytes": base_bytes,
        "final_request_bytes": final_bytes,
        "supplemental_request_bytes": final_bytes - base_bytes,
        "supplemental_byte_budget": supplemental_byte_budget,
        "supplemental_span_limit": max_supplemental_spans,
        "included_count": added,
        "dedup_stats": dedup_stats,
        "audit": audit,
    }
