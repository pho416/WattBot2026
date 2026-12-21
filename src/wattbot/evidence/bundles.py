"""Stage 18C — ECLL Module 3: Relational Evidence Bundles & Opt-in Shadow Bundle-Aware Selection.

Implements the original selection principle:
    U(S) = alpha * C(S) + beta * R(S) + gamma * K(S) - lambda * D(S)

- C(S): Demand coverage across manifest demands (distinct documents may cover different demands).
- R(S): Normalized retrieval relevance from preserved RRF/RankTracker ranks.
- K(S): Relational completeness (entity+metric+unit co-occurrence, table structure integrity,
        same-paragraph stitched neighborhood preservation, multi-operand coverage).
- D(S): Redundancy and off-demand distractor penalty.

Strict ECLL constraints:
- Opt-in / shadow path alongside Packer V2; never silently replaces canonical Packer V2.
- Incomplete metadata NEVER causes evidence rejection or false abstention.
- Different documents may form one compatible bundle; same-document nodes are NOT automatically compatible.
- Unknown relations remain ``unknown``; conflicting facts stay distinguishable (never merged).
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Callable, Iterable, Mapping, Sequence

from wattbot.retrieval.packing.base import content_tokens, normalize_text, token_jaccard
from wattbot.retrieval.lexical.controls import classify_node_kind
from wattbot.retrieval.lexical.sentence_stitching import parse_sentence_node_id

NUM_RE = re.compile(r"(?<![A-Za-z0-9])[+-]?\d+(?:[.,]\d+)?%?(?![A-Za-z0-9])")


@dataclass(frozen=True)
class BundleWeights:
    alpha: float = 0.35  # Demand coverage C(S)
    beta: float = 0.35   # Retrieval relevance R(S)
    gamma: float = 0.25  # Relational completeness K(S)
    lam: float = 0.20    # Redundancy / distractor penalty D(S)
    name: str = "default_balanced"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _demand_terms(manifest: Mapping[str, Any]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for d in manifest.get("demands") or []:
        did = d["demand_id"]
        terms: set[str] = set()
        for key in ("target_entity", "required_metric", "required_unit"):
            val = (d.get(key) or {}).get("value")
            if isinstance(val, list):
                for v in val:
                    terms |= content_tokens(str(v))
            elif isinstance(val, str) and val:
                terms |= content_tokens(val)
        qt = d.get("question_text_retained")
        if isinstance(qt, str) and qt:
            terms |= content_tokens(qt)
        out[did] = terms
    return out


def _relational_features(node: Mapping[str, Any], manifest: Mapping[str, Any]) -> dict[str, Any]:
    text = str(node.get("text") or "")
    nid = str(node.get("node_id") or "")
    raw_kind = str(node.get("kind") or "sentence")
    nkind = classify_node_kind(nid, raw_kind, text)
    toks = content_tokens(text)
    nums = set(NUM_RE.findall(text))
    d0 = (manifest.get("demands") or [{}])[0]
    ents = [str(e) for e in ((d0.get("target_entity") or {}).get("value") or [])]
    unit = (d0.get("required_unit") or {}).get("value")

    has_entity = any(e.casefold() in text.casefold() for e in ents) if ents else None
    has_unit = (str(unit).casefold() in text.casefold()) if (isinstance(unit, str) and unit) else None
    has_num = bool(nums)
    is_table = nkind == "table_structural"
    para_parsed = parse_sentence_node_id(nid)
    para_id = para_parsed[0] if para_parsed else (nid if nkind == "paragraph" else None)

    # Relational completeness indicators (all optional; missing metadata -> unknown, never invalidates!)
    relations_preserved: list[str] = []
    if has_num and has_unit:
        relations_preserved.append("value_unit_pair")
    if has_entity and has_num:
        relations_preserved.append("entity_value_pair")
    if is_table:
        relations_preserved.append("table_structure")
    if node.get("was_stitched"):
        relations_preserved.append("same_paragraph_stitched")

    return {
        "node_id": nid,
        "document_id": str(node.get("document_id") or ""),
        "paragraph_id": para_id,
        "node_kind": nkind,
        "tokens": toks,
        "numbers": nums,
        "has_entity": has_entity,
        "has_unit": has_unit,
        "has_number": has_num,
        "relations_preserved": relations_preserved,
        "relation_status": "observed_local" if relations_preserved else "unknown",
    }


def evaluate_bundle_objective(
    selected_feats: Sequence[Mapping[str, Any]],
    demand_terms: Mapping[str, set[str]],
    rank_of: Mapping[str, int],
    weights: BundleWeights,
    *,
    rrf_k: float = 10.0,
) -> dict[str, float]:
    """Compute U(S) = alpha*C(S) + beta*R(S) + gamma*K(S) - lam*D(S) and its components."""
    if not selected_feats:
        return {"C": 0.0, "R": 0.0, "K": 0.0, "D": 0.0, "U": 0.0}

    # C(S): fraction of manifest demands with >=1 overlapping token (or 1.0 if manifest has no terms)
    all_toks: set[str] = set()
    for f in selected_feats:
        all_toks |= f["tokens"]
    if demand_terms:
        cov = []
        for terms in demand_terms.values():
            if not terms:
                cov.append(0.0)
            else:
                cov.append(min(1.0, len(terms & all_toks) / max(1, min(3, len(terms)))))
        c_val = sum(cov) / len(cov)
    else:
        c_val = 0.0

    # R(S): mean normalized reciprocal-rank relevance
    rel_vals = [1.0 / (1.0 + rank_of.get(f["node_id"], 50) / rrf_k) for f in selected_feats]
    r_val = sum(rel_vals) / len(rel_vals)

    # K(S): relational completeness (distinct relation types + multi-doc / cross-operand coverage)
    rel_types = {rt for f in selected_feats for rt in f["relations_preserved"]}
    docs = {f["document_id"] for f in selected_feats if f["document_id"]}
    k_rel = min(1.0, len(rel_types) / 3.0)
    k_multi = 0.15 if len(docs) >= 2 else 0.0
    k_val = min(1.0, k_rel + k_multi)

    # D(S): redundancy (pairwise same-doc Jaccard overlap) + off-demand distractor fraction
    union_demand = set().union(*demand_terms.values()) if demand_terms else set()
    off_demand = 0
    for f in selected_feats:
        if union_demand and not (f["tokens"] & union_demand):
            off_demand += 1
    off_frac = off_demand / len(selected_feats)

    by_doc: dict[str, list[set[str]]] = defaultdict(list)
    overlap_pairs = 0
    total_pairs = 0
    for f in selected_feats:
        prev = by_doc[f["document_id"]]
        for p in prev:
            total_pairs += 1
            if token_jaccard(f["tokens"], p) >= 0.55:
                overlap_pairs += 1
        prev.append(f["tokens"])
    dup_frac = (overlap_pairs / total_pairs) if total_pairs else 0.0
    d_val = min(1.0, 0.5 * dup_frac + 0.5 * off_frac)

    u_val = weights.alpha * c_val + weights.beta * r_val + weights.gamma * k_val - weights.lam * d_val
    return {
        "C": round(c_val, 5),
        "R": round(r_val, 5),
        "K": round(k_val, 5),
        "D": round(d_val, 5),
        "U": round(u_val, 5),
    }


def select_relational_bundle_shadow(
    *,
    dense_nodes: Sequence[Mapping[str, Any]],
    candidate_nodes: Sequence[Mapping[str, Any]],
    manifest: Mapping[str, Any],
    supplemental_byte_budget: int = 20_000,
    max_supplemental_spans: int = 16,
    weights: BundleWeights = BundleWeights(),
) -> dict[str, Any]:
    """Opt-in shadow bundle-aware supplemental selection under identical byte/span budgets.

    - Dense backbone is preserved untouched.
    - Greedily adds the candidate maximizing marginal U(S) while fitting ``supplemental_byte_budget``
      and ``max_supplemental_spans``.
    - Never rejects candidates due to missing metadata; incomplete metadata stays ``unknown``.
    """
    demand_terms = _demand_terms(manifest)
    dense_ids = {str(n["node_id"]) for n in dense_nodes}
    dense_norms = {normalize_text(str(n.get("text") or "")) for n in dense_nodes}

    pool: list[tuple[Mapping[str, Any], dict[str, Any], int]] = []
    rank_of: dict[str, int] = {}
    seen_ids = set(dense_ids)
    for pos, cand in enumerate(candidate_nodes, 1):
        nid = str(cand["node_id"])
        txt = str(cand.get("text") or "")
        nrm = normalize_text(txt)
        if nid in seen_ids or not nrm or nrm in dense_norms:
            continue
        seen_ids.add(nid)
        rank_of[nid] = int(cand.get("agg_rank") or pos)
        feat = _relational_features(cand, manifest)
        nbytes = len(txt.encode("utf-8")) + 64  # formatting overhead
        pool.append((cand, feat, nbytes))

    selected_feats: list[dict[str, Any]] = []
    selected_nodes: list[Mapping[str, Any]] = []
    used_bytes = 0
    remaining = list(pool)

    while remaining and len(selected_nodes) < max_supplemental_spans:
        base_u = evaluate_bundle_objective(selected_feats, demand_terms, rank_of, weights)["U"] if selected_feats else -1e9
        best_idx = -1
        best_gain = -1e9
        for i, (cand, feat, nbytes) in enumerate(remaining):
            if used_bytes + nbytes > supplemental_byte_budget:
                continue
            cand_u = evaluate_bundle_objective(selected_feats + [feat], demand_terms, rank_of, weights)["U"]
            gain = cand_u - (0.0 if not selected_feats else base_u)
            if gain > best_gain:
                best_gain = gain
                best_idx = i
        if best_idx == -1:
            break
        cand, feat, nbytes = remaining.pop(best_idx)
        selected_nodes.append(cand)
        selected_feats.append(feat)
        used_bytes += nbytes

    final_scores = evaluate_bundle_objective(selected_feats, demand_terms, rank_of, weights)
    # Build explicit relational bundle records (never merges incompatible facts; unknown stays unknown)
    bundle_edges: list[dict[str, Any]] = []
    by_para: dict[str, list[str]] = defaultdict(list)
    for f in selected_feats:
        if f["paragraph_id"]:
            by_para[f["paragraph_id"]].append(f["node_id"])
    for para_id, nids in by_para.items():
        if len(nids) >= 2:
            bundle_edges.append({
                "relation": "same_paragraph_co_bundle",
                "paragraph_id": para_id,
                "node_ids": nids,
                "compatibility_status": "structural_same_paragraph",
            })

    return {
        "schema": "wattbot-stage18c-relational-bundle-v1",
        "mode": "opt_in_shadow",
        "weights": weights.to_dict(),
        "selected_node_ids": [str(n["node_id"]) for n in selected_nodes],
        "selected_count": len(selected_nodes),
        "supplemental_bytes_used": used_bytes,
        "supplemental_byte_budget": supplemental_byte_budget,
        "max_supplemental_spans": max_supplemental_spans,
        "objective": final_scores,
        "relations_preserved": sorted({rt for f in selected_feats for rt in f["relations_preserved"]}),
        "bundle_edges": bundle_edges,
        "selected_documents": sorted({f["document_id"] for f in selected_feats if f["document_id"]}),
        "cross_document_bundle": len({f["document_id"] for f in selected_feats if f["document_id"]}) >= 2,
        "unknown_relation_nodes": [f["node_id"] for f in selected_feats if f["relation_status"] == "unknown"],
        "guarantees": {
            "replaces_canonical_packer_v2": False,
            "rejects_incomplete_metadata": False,
            "forces_abstention": False,
            "merges_conflicting_facts": False,
        },
    }
