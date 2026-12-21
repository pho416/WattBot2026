"""Stage 16: Fusion-Preserving Evidence Selection and Packing (v1).

Experimental, versioned replacement for ``wattbot.retrieval.dense_preserving.bounded_dense_preserving_union``.
Preserves canonical dense snippets byte-for-byte, respects the exact 20,000-byte / 16-span
supplemental budget, and eliminates Step 6's length-biased overlap displacement by combining:
  1. Safe deduplication (boilerplate stubs, exact normalized text, and same-doc overlapping
     spans that introduce no new distinct numerical tokens).
  2. Retrieval-rank & per-sub-query provenance preserved through parent snippet expansion.
  3. Normalized marginal requirement/sub-query coverage (reusing planner sub-queries and C2
     requirement concepts without raw chunk-length bias).
  4. Soft document-diversity and same-doc overlap penalties (no rigid per-doc hard caps).
"""
from __future__ import annotations

from collections import defaultdict
import re
from typing import Any, Callable, Iterable, Mapping, Sequence

from wattbot.contracts import ContractError
from wattbot.retrieval.dense_preserving import source_span_key

PACKER_VERSION = "stage16_fusion_packer_v1"

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "between", "both", "by",
    "can", "could", "did", "do", "does", "during", "each", "for", "from", "had", "has",
    "have", "how", "if", "in", "into", "is", "it", "its", "many", "may", "more", "most",
    "much", "not", "of", "on", "one", "or", "other", "out", "over", "per", "same", "should",
    "some", "such", "than", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "to", "two", "under", "up", "use", "used", "using", "very",
    "was", "we", "were", "what", "when", "where", "which", "while", "who", "why", "will",
    "with", "would",
})
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", re.I)
_NUM_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
_PAGE_STUB_RE = re.compile(r"^(?:page|p\.?|fig\.?|table)\s*\d+\s*$", re.I)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def content_tokens(text: str) -> set[str]:
    out = set()
    for tok in _TOKEN_RE.findall((text or "").lower()):
        if len(tok) >= 2 and tok not in _STOPWORDS:
            out.add(tok)
    return out


def numeric_tokens(text: str) -> set[str]:
    return {m.replace(",", "") for m in _NUM_RE.findall(text or "")}


def is_trivial_stub(text: str) -> bool:
    norm = normalize_text(text)
    if len(norm) < 25:
        return True
    if _PAGE_STUB_RE.match(norm):
        return True
    return False


def snippet_doc_id(item: Any) -> str:
    meta = getattr(item, "metadata", None) or {}
    doc = meta.get("document_id") or meta.get("doc_id")
    if isinstance(doc, str) and doc.strip():
        return doc.strip()
    nid = str(getattr(item, "node_id", "") or "")
    if ":" in nid:
        return nid.split(":", 1)[0]
    return ""


def token_jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def is_redundant_same_doc_overlap(
    cand_norm: str,
    cand_tokens: set[str],
    cand_nums: set[str],
    existing_same_doc: Sequence[tuple[str, set[str], set[str]]],
    *,
    jaccard_threshold: float = 0.72,
) -> tuple[bool, float]:
    """Return (is_safe_to_drop, max_jaccard) against existing spans from the SAME document.

    Never marks a span redundant if it introduces any new distinct numerical token!
    """
    max_j = 0.0
    for ex_norm, ex_toks, ex_nums in existing_same_doc:
        j = token_jaccard(cand_tokens, ex_toks)
        if j > max_j:
            max_j = j
        subsumed = (len(cand_norm) >= 40 and cand_norm in ex_norm) or j >= jaccard_threshold
        if subsumed and cand_nums.issubset(ex_nums):
            return True, max_j
    return False, max_j


class RankTracker:
    """Captures per-query lexical ranks and aggregated ranks for Stage 16 packing.

    Propagates best child ranks onto parent nodes created by ``matches_to_snippets(parent_depth=1)``
    using Kohaku's ``doc:sec:p:s`` node-ID hierarchy (parent of ``a:b:c:d`` is ``a:b:c``).
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.query_ranks: dict[str, dict[int, int]] = defaultdict(dict)
        self.agg_rank: dict[str, int] = {}
        self._query_counter = 0

    def record_query_hits(self, hits: Sequence[Any]) -> None:
        qi = self._query_counter
        self._query_counter += 1
        for rank, hit in enumerate(hits, 1):
            nid = getattr(getattr(hit, "node", hit), "node_id", None)
            if not nid:
                continue
            self._set_best_query_rank(nid, qi, rank)
            # Propagate best child rank to parent section/page node IDs
            parts = nid.split(":")
            for cut in range(len(parts) - 1, 1, -1):
                parent_id = ":".join(parts[:cut])
                self._set_best_query_rank(parent_id, qi, rank)

    def _set_best_query_rank(self, nid: str, qi: int, rank: int) -> None:
        prev = self.query_ranks[nid].get(qi)
        if prev is None or rank < prev:
            self.query_ranks[nid][qi] = rank

    def record_aggregated(self, matches: Sequence[Any]) -> None:
        for rank, m in enumerate(matches, 1):
            nid = getattr(getattr(m, "node", m), "node_id", None)
            if not nid:
                continue
            if nid not in self.agg_rank or rank < self.agg_rank[nid]:
                self.agg_rank[nid] = rank
            parts = nid.split(":")
            for cut in range(len(parts) - 1, 1, -1):
                parent_id = ":".join(parts[:cut])
                if parent_id not in self.agg_rank or rank < self.agg_rank[parent_id]:
                    self.agg_rank[parent_id] = rank

    def rank_features(self, node_id: str, fallback_rank: int) -> tuple[int, dict[int, int]]:
        agg = self.agg_rank.get(node_id, fallback_rank)
        qmap = dict(self.query_ranks.get(node_id, {}))
        return agg, qmap


def fusion_preserving_select_and_pack(
    dense_snippets: Sequence[Any],
    candidates: Sequence[Any],
    queries: Sequence[str],
    *,
    request_bytes: Callable[[Sequence[Any]], int],
    supplemental_byte_budget: int,
    max_supplemental_spans: int = 16,
    rank_tracker: RankTracker | None = None,
    c2_requirement_terms: Iterable[str] | None = None,
    doc_diversity_alpha: float = 0.35,
    overlap_penalty_beta: float = 0.60,
    marginal_weight: float = 0.50,
    rrf_k: float = 10.0,
) -> tuple[list[Any], dict[str, Any]]:
    """Select and pack supplemental evidence under fixed byte/span budgets using marginal utility.

    - Preserves ``dense_snippets`` byte-for-byte untouched.
    - Deduplicates trivial stubs, exact normalized text, and safe same-doc overlapping spans
      (preserving any span that contributes distinct numerical tokens).
    - Combines preserved retrieval rank (aggregated + per-sub-query), normalized marginal coverage
      of uncovered planner sub-queries/C2 requirements, and soft document-diversity & overlap
      penalties.
    """
    if supplemental_byte_budget < 0 or max_supplemental_spans < 0:
        raise ContractError("Supplemental evidence budgets must be nonnegative")

    dense = list(dense_snippets)
    base_bytes = request_bytes(dense)
    selected = list(dense)

    known_ids = {getattr(item, "node_id", None) for item in dense}
    span_keys = {key for item in dense if (key := source_span_key(item)) is not None}
    seen_norms: set[str] = set()
    dense_doc_counts: dict[str, int] = defaultdict(int)
    supp_doc_counts: dict[str, int] = defaultdict(int)
    same_doc_index: dict[str, list[tuple[str, set[str], set[str]]]] = defaultdict(list)

    # Index dense backbone (untouched) for dedup, diversity, and baseline requirement coverage
    covered_tokens: set[str] = set()
    for item in dense:
        txt = getattr(item, "text", "") or ""
        nrm = normalize_text(txt)
        toks = content_tokens(txt)
        nums = numeric_tokens(txt)
        doc = snippet_doc_id(item)
        if nrm:
            seen_norms.add(nrm)
        if doc:
            dense_doc_counts[doc] += 1
            same_doc_index[doc].append((nrm, toks, nums))
        covered_tokens |= toks

    # Build sub-query requirement sets (planner sub-queries + optional C2 requirement terms)
    subquery_token_sets: list[set[str]] = []
    for q in queries:
        qt = content_tokens(q)
        if qt:
            subquery_token_sets.append(qt)
    if c2_requirement_terms:
        c2_toks = {t.lower().strip() for t in c2_requirement_terms if t and len(t.strip()) >= 2}
        if c2_toks:
            subquery_token_sets.append(c2_toks)

    # Pre-filter candidates (preserving retrieval rank metadata)
    audit: list[dict[str, Any]] = []
    pool: list[dict[str, Any]] = []
    seen_cand_ids: set[str] = set()
    dedup_stats = {"trivial_stub": 0, "exact_text": 0, "duplicate_span_key": 0, "same_doc_overlap": 0}

    for pos, item in enumerate(candidates, 1):
        nid = getattr(item, "node_id", None)
        if nid in seen_cand_ids or nid in known_ids:
            continue
        seen_cand_ids.add(nid)
        txt = getattr(item, "text", "") or ""
        nrm = normalize_text(txt)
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
        if nrm in seen_norms:
            dedup_stats["exact_text"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "duplicate_exact_normalized_text"})
            continue

        toks = content_tokens(txt)
        nums = numeric_tokens(txt)
        doc = snippet_doc_id(item)
        redundant_ov, _ = is_redundant_same_doc_overlap(nrm, toks, nums, same_doc_index.get(doc, ()))
        if redundant_ov:
            dedup_stats["same_doc_overlap"] += 1
            audit.append({"node_id": nid, "candidate_rank": pos, "decision": "omitted",
                          "reason": "redundant_same_doc_overlap_no_new_numbers"})
            continue

        agg_rank, q_ranks = rank_tracker.rank_features(nid or "", pos) if rank_tracker else (pos, {})
        # Retrieval rank utility: rewards both overall fusion rank and top per-sub-query rank
        ret_score = 1.0 / (rrf_k + float(agg_rank))
        if q_ranks:
            ret_score += 0.5 * sum(1.0 / (rrf_k + float(r)) for r in q_ranks.values())
        pool.append({
            "node_id": nid,
            "pos": pos,
            "item": item,
            "norm": nrm,
            "tokens": toks,
            "nums": nums,
            "doc": doc,
            "span_key": key,
            "agg_rank": agg_rank,
            "query_ranks": q_ranks,
            "ret_score": ret_score,
        })

    # Iterative greedy marginal-utility packing under exact 20,000 B / 16-span budget
    added = 0
    remaining = list(pool)
    while remaining and added < max_supplemental_spans:
        # Compute per-subquery remaining uncovered weight
        sq_uncovered: list[tuple[set[str], float]] = []
        for qt in subquery_token_sets:
            uncov = qt - covered_tokens
            sq_uncovered.append((uncov, len(uncov) / max(1, len(qt))))

        best_idx = -1
        best_util = -1.0
        best_meta: dict[str, Any] = {}
        drop_indices: list[tuple[int, str]] = []

        for i, cand in enumerate(remaining):
            # Re-check dynamic exact/overlap dedup against newly added supplemental spans
            if cand["norm"] in seen_norms:
                drop_indices.append((i, "duplicate_exact_normalized_text"))
                continue
            if cand["span_key"] is not None and cand["span_key"] in span_keys:
                drop_indices.append((i, "duplicate_authenticated_source_span"))
                continue
            is_ov, max_j = is_redundant_same_doc_overlap(
                cand["norm"], cand["tokens"], cand["nums"], same_doc_index.get(cand["doc"], ())
            )
            if is_ov:
                drop_indices.append((i, "redundant_same_doc_overlap_no_new_numbers"))
                continue

            # Normalized marginal requirement coverage + baseline sub-query relevance (length-invariant!)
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

            # Soft document-diversity factor: mild damping for dense saturation (0.08/span),
            # stronger diminishing return for repeated supplemental picks from the same doc (0.35/span),
            # floored at 0.35 so primary multi-span target documents are never starved.
            d_cnt = dense_doc_counts.get(cand["doc"], 0)
            s_cnt = supp_doc_counts.get(cand["doc"], 0)
            doc_factor = max(0.35, 1.0 / (1.0 + 0.08 * float(d_cnt) + doc_diversity_alpha * float(s_cnt)))
            # Soft same-doc partial overlap penalty
            overlap_factor = max(0.25, 1.0 - overlap_penalty_beta * max_j)
            util = (cand["ret_score"] + marginal_weight * marg + 0.25 * sq_rel) * doc_factor * overlap_factor

            if util > best_util + 1e-12 or (abs(util - best_util) <= 1e-12 and (best_idx < 0 or cand["pos"] < remaining[best_idx]["pos"])):
                best_util = util
                best_idx = i
                best_meta = {
                    "utility": round(util, 6),
                    "retrieval_score": round(cand["ret_score"], 6),
                    "marginal_coverage": round(marg, 6),
                    "doc_factor": round(doc_factor, 4),
                    "overlap_factor": round(overlap_factor, 4),
                    "agg_rank": cand["agg_rank"],
                    "query_ranks": cand["query_ranks"],
                }

        if drop_indices:
            for idx_drop, reason in reversed(drop_indices):
                dropped = remaining.pop(idx_drop)
                dedup_stats["same_doc_overlap" if "overlap" in reason else "exact_text"] += 1
                audit.append({"node_id": dropped["node_id"], "candidate_rank": dropped["pos"],
                              "decision": "omitted", "reason": reason})
            continue

        if best_idx < 0:
            break

        chosen = remaining.pop(best_idx)
        proposal = selected + [chosen["item"]]
        size = request_bytes(proposal)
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
        seen_norms.add(chosen["norm"])
        if chosen["span_key"] is not None:
            span_keys.add(chosen["span_key"])
        if chosen["doc"]:
            supp_doc_counts[chosen["doc"]] += 1
            same_doc_index[chosen["doc"]].append((chosen["norm"], chosen["tokens"], chosen["nums"]))
        covered_tokens |= chosen["tokens"]
        audit.append({
            "node_id": chosen["node_id"],
            "candidate_rank": chosen["pos"],
            "decision": "included",
            "reason": "stage16_marginal_utility",
            "incremental_request_bytes": size - base_bytes,
            **best_meta,
        })

    # Log any leftover candidates omitted due to span limit
    for rem in remaining:
        audit.append({
            "node_id": rem["node_id"],
            "candidate_rank": rem["pos"],
            "decision": "omitted",
            "reason": "supplemental_span_limit",
            "agg_rank": rem["agg_rank"],
        })

    final_bytes = request_bytes(selected)
    return selected, {
        "packer_version": PACKER_VERSION,
        "baseline_request_bytes": base_bytes,
        "final_request_bytes": final_bytes,
        "supplemental_request_bytes": final_bytes - base_bytes,
        "supplemental_byte_budget": supplemental_byte_budget,
        "supplemental_span_limit": max_supplemental_spans,
        "included_count": added,
        "dedup_stats": dedup_stats,
        "audit": audit,
    }
