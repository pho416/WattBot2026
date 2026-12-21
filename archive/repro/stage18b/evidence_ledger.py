"""Stage 18B-ECLL2 — Evidence Ledger & Lineage (descriptive, shadow mode).

Built ONLY from existing artifacts: the Stage 18A ``lineage`` record (node IDs, locators, retrieval order, packer
candidate/selected/packed, C2 spans) and the Stage 18B demand manifest. No document text is read, no fact is
extracted, so every fact/scope/relation attribute stays ``unknown`` unless an existing artifact states it.

Reuse decisions (see ECLL reuse report):
  * Source identity fields mirror ``wattbot.evidence.chains.SourceAnchor`` (doc_id, source_sha256, page, node_id);
    a full ``SourceAnchor`` needs quote + char offsets that lineage deliberately does not log, so ``anchor_ref``
    carries the anchor-compatible subset and ``source_anchor_constructible`` says why a full anchor is absent.
  * C2 spans reuse ``wattbot.evidence.same_document_recovery.AuthenticatedTextSpan`` identity (span_id, document_id,
    physical_page, source_sha256, text_sha256) taken from the C2 receipt (whose PDF hash was authenticated there).
  * Node hierarchy / parent IDs follow the ``RankTracker`` ``doc:sec:p:s`` convention.
The ledger never filters evidence, never alters ranking/packing/prompts, never triggers abstention.
"""
from __future__ import annotations

import hashlib
from typing import Any, Mapping, Sequence

LEDGER_SCHEMA = "wattbot-evidence-ledger-v1"
FACT_FIELDS = ("entity", "metric", "raw_value", "normalized_value", "unit", "dataset", "stage", "condition")
SCOPE_DIMS = ("time", "geography", "dataset", "stage", "condition")
LINEAGE_STAGES = ("lexical_hits", "fused_ranking", "packer_candidates", "selected_supplemental", "packed_supplemental", "c2_recovered_spans")


def _eid(*parts: Any) -> str:
    return "ev:" + hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16]


def _unknown_facts() -> dict[str, Any]:
    f = {k: {"state": "unknown", "value": None, "source_span_ref": None} for k in FACT_FIELDS}
    f["qualifiers"] = []
    f["extraction_status"] = "not_attempted"  # an extracted value is never automatically a verified fact
    return f


def _parents(node_id: str) -> list[str]:
    parts = node_id.split(":")
    return [":".join(parts[:cut]) for cut in range(len(parts) - 1, 1, -1)]


def _auth_status(source_sha: Any, c2: bool = False) -> dict[str, Any]:
    if c2:
        return {"status": "c2_authenticated_span", "basis": "C2 receipt: source PDF hash verified against parse manifest"}
    if source_sha:
        return {"status": "source_hash_recorded_unverified", "basis": "node metadata carries source_sha256; span not re-verified here"}
    return {"status": "no_source_hash", "basis": "node metadata lacks source_sha256"}


def build_evidence_ledger(*, lineage: Mapping[str, Any], manifest: Mapping[str, Any],
                          lineage_provenance: str) -> dict[str, Any]:
    """Create one ledger from a 18A-style lineage record + demand manifest (pure; no I/O)."""
    lex = lineage.get("lexical") or {}
    per_query = lex.get("per_query") or []
    fused = lex.get("fused_node_ids")
    dense = lineage.get("dense_baseline_node_ids")
    cands = lineage.get("packer_candidate_node_ids")
    selected = lineage.get("selected_supplemental_node_ids")
    packed = lineage.get("packed_supplemental_node_ids")
    d_p = lineage.get("d_p_node_ids") or []
    locators = lineage.get("node_locators") or {}
    planner_queries = (manifest.get("planner") or {}).get("queries") or []
    facet_by_query = {}
    for d in manifest["demands"]:
        if d["kind"] == "planner_facet":
            facet_by_query[d["source"]["query_index"]] = d["demand_id"]

    # query_index in lineage = search call order; map to planner query index by text equality only.
    qmap: dict[int, int | None] = {}
    for i, q in enumerate(per_query):
        qmap[i] = planner_queries.index(q["query"]) if q.get("query") in planner_queries else None

    def rank_in(seq: Sequence[str] | None, nid: str) -> int | None:
        return seq.index(nid) + 1 if seq and nid in seq else None

    order: list[str] = []
    for src in ([h for q in per_query for h in q["hit_node_ids"]], fused or [], cands or [], dense or [], d_p):
        for n in src:
            if n not in order:
                order.append(n)

    entries = []
    ids_in_ledger = {n for n in order}
    for nid in order:
        loc = locators.get(nid, {})
        retrieval = []
        demand_ids: list[str] = []
        history: list[dict[str, Any]] = []
        for i, q in enumerate(per_query):
            if nid in q["hit_node_ids"]:
                pq = qmap[i]
                r = q["hit_node_ids"].index(nid) + 1
                retrieval.append({"channel": "lexical_fusion_search", "search_call_index": i, "planner_query_index": pq,
                                  "query": q["query"], "rank": r})
                history.append({"stage": "lexical_hit", "search_call_index": i, "rank": r})
                if pq is not None and pq in facet_by_query:
                    demand_ids.append(facet_by_query[pq])
        if retrieval:
            demand_ids.insert(0, "D0")
        demand_ids = list(dict.fromkeys(demand_ids))
        fr = rank_in(fused, nid)
        if fr:
            history.append({"stage": "fused_ranking", "rank": fr})
        cr = rank_in(cands, nid)
        if cr:
            history.append({"stage": "packer_candidate", "rank": cr})
        if selected and nid in selected:
            history.append({"stage": "packer_selected", "order": selected.index(nid) + 1})
        if dense and nid in dense:
            history.append({"stage": "dense_baseline_member"})
        if packed and nid in packed:
            history.append({"stage": "packed_into_d_p", "order": d_p.index(nid) + 1 if nid in d_p else None})
        anchor_ok = all(loc.get(k) for k in ("document_id", "page", "source_sha256"))
        unknown_attrs = [f"fact.{k}" for k in FACT_FIELDS] + [f"scope.{k}" for k in SCOPE_DIMS] + ["relation"]
        entries.append({
            "evidence_id": _eid(loc.get("document_id"), nid, loc.get("source_sha256")),
            "kind": "text_node",
            "source": {
                "document_id": loc.get("document_id"), "node_id": nid, "page": loc.get("page"),
                "paragraph_id": loc.get("paragraph_id"), "source_sha256": loc.get("source_sha256"),
                "locator": {"node_id": nid, "paragraph_id": loc.get("paragraph_id"), "attachment_type": loc.get("attachment_type")},
                "raw_span": {"text_sha256": loc.get("text_sha256"), "text_chars": loc.get("text_chars"), "text_stored": False},
            },
            "source_authentication": _auth_status(loc.get("source_sha256")),
            "anchor_ref": ({"doc_id": loc["document_id"], "source_sha256": loc["source_sha256"], "page": loc["page"], "node_id": nid}
                           if anchor_ok else None),
            "source_anchor_constructible": False,
            "source_anchor_missing_reason": "lineage logs no quote/char offsets (no document text by design)",
            "fact": _unknown_facts(),
            "lineage": {
                "demand_ids": demand_ids,
                "demand_association_basis": "retrieval_provenance_only" if demand_ids else "unknown",
                "retrieval": retrieval,
                "fused_rank": fr, "packer_candidate_rank": cr,
                "selected": bool(selected and nid in selected) if selected is not None else None,
                "dense_baseline": bool(dense and nid in dense) if dense is not None else None,
                "packed": bool(packed and nid in packed) if packed is not None else None,
                "in_d_p_context": nid in d_p,
                "parent_node_ids": _parents(nid),
                "parent_evidence_ids": [_eid((locators.get(p) or {}).get("document_id"), p, (locators.get(p) or {}).get("source_sha256"))
                                        for p in _parents(nid) if p in ids_in_ledger],
                "transformation_history": history,
            },
            "verification": {
                "source_span_verification": "not_verified",
                "scope_status": {k: "unknown" for k in SCOPE_DIMS},
                "relation_status": "unknown",
                "unknown_attributes": unknown_attrs,
                "conflicting_evidence_refs": [],
                "conflict_status": "not_assessed",
            },
        })

    c2_entries = []
    for sp in lineage.get("c2_recovered_source_spans") or []:
        c2_entries.append({
            "evidence_id": _eid(sp.get("document_id"), sp.get("source_span_id"), sp.get("source_sha256")),
            "kind": "c2_recovered_source_span",
            "source": {"document_id": sp.get("document_id"), "node_id": None, "page": sp.get("physical_page"),
                       "paragraph_id": None, "source_sha256": sp.get("source_sha256"),
                       "locator": {"source_span_id": sp.get("source_span_id")},
                       "raw_span": {"text_sha256": sp.get("text_sha256"), "text_chars": None, "text_stored": False}},
            "source_authentication": _auth_status(sp.get("source_sha256"), c2=True),
            "anchor_ref": {"doc_id": sp.get("document_id"), "source_sha256": sp.get("source_sha256"), "page": sp.get("physical_page"),
                           "node_id": None, "source_span_id": sp.get("source_span_id")},
            "source_anchor_constructible": False,
            "source_anchor_missing_reason": "C2 receipt provides hashes/ids, not quote/char offsets",
            "fact": _unknown_facts(),
            "lineage": {"demand_ids": [], "demand_association_basis": "unknown",
                        "retrieval": [{"channel": "c2_requirement_term_recovery"}], "fused_rank": None,
                        "packer_candidate_rank": None, "selected": None, "dense_baseline": False, "packed": None,
                        "in_d_p_context": False, "c2_inserted": True, "parent_node_ids": [], "parent_evidence_ids": [],
                        "transformation_history": [{"stage": "c2_recovered_source_span_inserted_into_prompt"}]},
            "verification": {"source_span_verification": "authenticated_by_c2_receipt", "scope_status": {k: "unknown" for k in SCOPE_DIMS},
                             "relation_status": "unknown",
                             "unknown_attributes": [f"fact.{k}" for k in FACT_FIELDS] + [f"scope.{k}" for k in SCOPE_DIMS] + ["relation"],
                             "conflicting_evidence_refs": [], "conflict_status": "not_assessed"},
        })

    missing = list(lineage.get("missing_instrumentation") or [])
    ledger = {
        "schema": LEDGER_SCHEMA, "question_id": manifest["question_id"], "mode": "shadow_descriptive",
        "lineage_provenance": lineage_provenance,
        "entries": entries + c2_entries,
        "demand_ids": [d["demand_id"] for d in manifest["demands"]],
        "missing_artifacts": missing,
        "guarantees": {"filters_evidence": False, "changes_ranking_or_packing": False, "changes_prompts": False,
                       "rejects_answers": False, "fabricated_attributes": False},
    }
    ledger["metrics"] = ledger_metrics(ledger, manifest, lineage)
    return ledger


def ledger_metrics(ledger: Mapping[str, Any], manifest: Mapping[str, Any], lineage: Mapping[str, Any]) -> dict[str, Any]:
    ents = ledger["entries"]
    n = len(ents) or 1
    demands = [d["demand_id"] for d in manifest["demands"]]

    def covered(pred) -> float:
        hit = {d for e in ents if pred(e) for d in e["lineage"]["demand_ids"]}
        return round(len([d for d in demands if d in hit]) / len(demands), 4) if demands else 0.0

    attributed = sum(1 for e in ents if e["anchor_ref"])
    counts = lineage.get("counts") or {}
    observed = {
        "lexical_hits": bool(lineage.get("lexical", {}).get("per_query")),
        "fused_ranking": lineage.get("lexical", {}).get("fused_node_ids") is not None,
        "packer_candidates": lineage.get("packer_candidate_node_ids") is not None,
        "selected_supplemental": lineage.get("selected_supplemental_node_ids") is not None,
        "packed_supplemental": lineage.get("packed_supplemental_node_ids") is not None,
        "c2_recovered_spans": ("c2_recovered_source_spans" in lineage and not any(str(item).startswith("c2_receipt_absent") for item in (lineage.get("missing_instrumentation") or []))),
    }
    unknown_total = sum(len(e["verification"]["unknown_attributes"]) for e in ents)
    attr_total = len(ents) * (len(FACT_FIELDS) + len(SCOPE_DIMS) + 1)
    return {
        "evidence_demand_coverage_pool_based": covered(lambda e: True),
        "evidence_demand_coverage_d_p_context_based": covered(lambda e: e["lineage"]["in_d_p_context"] or e["lineage"].get("c2_inserted")),
        "evidence_demand_coverage_note": "preliminary: retrieval/D_P association by provenance only; NOT Complete Evidence Demand Rate (needs 18C model-visible packing integration and semantic support)",
        "source_attribution_coverage": round(attributed / n, 4) if ents else None,
        "lineage_completeness": round(sum(observed.values()) / len(LINEAGE_STAGES), 4),
        "lineage_stages_observed": observed,
        "unknown_metadata_rate": round(unknown_total / attr_total, 4) if attr_total else None,
        "scope_verification_coverage": round(sum(1 for e in ents if any(v == "verified" for v in e["verification"]["scope_status"].values())) / n, 4) if ents else None,
        "entry_count": len(ents),
        "demand_count": len(demands),
    }


def link_conflict(ledger: dict[str, Any], evidence_id_a: str, evidence_id_b: str, *, basis: str) -> None:
    """Record that two entries are asserted to conflict (by an external, named basis). Both entries stay in the
    ledger unmerged; absence of a link means ``not_assessed``, never ``compatible``."""
    by_id = {e["evidence_id"]: e for e in ledger["entries"]}
    for x, y in ((evidence_id_a, evidence_id_b), (evidence_id_b, evidence_id_a)):
        v = by_id[x]["verification"]
        v["conflicting_evidence_refs"].append({"evidence_id": y, "basis": basis})
        v["conflict_status"] = "conflict_asserted"


def lineage_from_historical_trace(row: Mapping[str, Any]) -> dict[str, Any]:
    """Partial lineage from a Stage 18.0 EVIDENCE_TRACE row (fused top-16 per query only; no locators/packer data)."""
    so = row.get("stage_outputs") or {}
    per_query = [{"query_index": i, "query": q["query"], "limit": 16, "hit_node_ids": list(q.get("fused_top16_node_ids") or []),
                  "count": len(q.get("fused_top16_node_ids") or [])} for i, q in enumerate(so.get("lexical_fusion_summary") or [])]
    return {
        "schema": "wattbot-evidence-lineage-v1",
        "planner": {"mode": (so.get("planner") or {}).get("mode"), "queries": (so.get("planner") or {}).get("queries") or []},
        "lexical": {"per_query": per_query, "fused_node_ids": None},
        "dense_baseline_node_ids": None, "packer_candidate_node_ids": None, "selected_supplemental_node_ids": None,
        "packed_supplemental_node_ids": None, "d_p_node_ids": [], "c2_recovered_source_spans": [],
        "node_locators": {},
        "missing_instrumentation": ["historical_trace_has_fused_top16_per_query_only", "fused_aggregate_ranking_absent",
                                    "packer_candidates_selected_packed_absent", "d_p_node_ids_absent", "node_locators_absent",
                                    "c2_receipt_absent(" + str(so.get("c2_status_reconstructed"))[:80] + ")"],
    }


def group_competing_candidates(operands: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Group raw same-unit candidates for shadow review, never assert conflicts or bind roles.

    Distinct scopes, years and unrelated metrics may share a unit; groups are therefore
    only an inspection index. No candidate is discarded or treated as a fact.
    """
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in operands:
        key = " ".join(str(item.get("unit") or "unknown").casefold().split())
        if key in {"liters of water per kilowatt-hour", "liter of water per kilowatt-hour", "liters/kwh", "liter/kwh"}:
            key = "l/kwh"
        elif key in {"megawatt-hours", "megawatt-hour"}:
            key = "mwh"
        groups.setdefault(key, []).append(dict(item))
    return {"mode": "shadow_unassessed_candidates", "groups": [
        {"unit_key": key, "candidates": values, "semantic_relation": "not_assessed",
         "role_assignment": "unknown", "possible_competing_values": len({str(v.get("value")) for v in values}) > 1}
        for key, values in sorted(groups.items())],
        "automatic_selection": False, "conflict_asserted": False}
