"""Stage 18A — compact, read-only node-ID evidence lineage for unified submission checkpoints.

Pure observation: nothing here reorders, filters, mutates, or re-scores retrieval/packing objects, and no text
is logged (only node IDs, locators and a text hash). ``LineageRecorder`` methods never raise; failures are
recorded under ``missing_instrumentation`` so a lineage fault can never alter model-visible context.
"""
from __future__ import annotations

import hashlib
from typing import Any, Mapping, Sequence

LINEAGE_SCHEMA = "wattbot-evidence-lineage-v1"


def node_locator(obj: Any) -> dict[str, Any]:
    """Compact source locator for a snippet / lexical hit (no document text)."""
    node = getattr(obj, "node", obj)
    node_id = getattr(node, "node_id", None) or getattr(obj, "node_id", None)
    md = getattr(node, "metadata", None) or getattr(obj, "metadata", None) or {}
    text = getattr(node, "text", None)
    if not isinstance(text, str):
        text = getattr(obj, "text", None)
    loc: dict[str, Any] = {"node_id": node_id}
    for key in ("document_id", "page", "paragraph_id", "source_sha256", "attachment_type", "node_kind"):
        if md.get(key) is not None:
            loc[key] = md.get(key)
    if isinstance(text, str) and text.strip():
        loc["text_sha256"] = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()
        loc["text_chars"] = len(text)
    return loc


def _ids(items: Sequence[Any]) -> list[str]:
    out: list[str] = []
    for it in items:
        nid = getattr(getattr(it, "node", it), "node_id", None) or getattr(it, "node_id", None)
        if nid:
            out.append(str(nid))
    return out


class LineageRecorder:
    """Per-question observer; ``reset()`` at question start, ``build()`` at checkpoint time."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.lexical: list[dict[str, Any]] = []
        self.fused_calls: list[list[str]] = []
        self.packer_calls: list[dict[str, Any]] = []
        self.locators: dict[str, dict[str, Any]] = {}
        self.errors: list[str] = []

    def _register(self, items: Sequence[Any]) -> None:
        for it in items:
            loc = node_locator(it)
            nid = loc.get("node_id")
            if nid and nid not in self.locators:
                self.locators[str(nid)] = {k: v for k, v in loc.items() if k != "node_id"}

    def record_search(self, query: str, limit: Any, hits: Sequence[Any]) -> None:
        try:
            self._register(hits)
            self.lexical.append({"query": query, "limit": limit, "hit_node_ids": _ids(hits)})
        except Exception as exc:  # noqa: BLE001 - observation must never break the pipeline
            self.errors.append(f"lexical:{exc!r}")

    def record_fused(self, matches: Sequence[Any]) -> None:
        try:
            self._register(matches)
            self.fused_calls.append(_ids(matches))
        except Exception as exc:  # noqa: BLE001
            self.errors.append(f"fused:{exc!r}")

    def record_packer(self, dense: Sequence[Any], candidates: Sequence[Any], selected: Any, report: Any) -> None:
        try:
            self._register(dense)
            self._register(candidates)
            audit = list((report or {}).get("audit") or []) if isinstance(report, Mapping) else []
            included = [a.get("node_id") for a in audit if a.get("decision") == "included"]
            omitted_reasons: dict[str, int] = {}
            for a in audit:
                if a.get("decision") == "omitted":
                    r = str(a.get("reason"))
                    omitted_reasons[r] = omitted_reasons.get(r, 0) + 1
            self.packer_calls.append({
                "dense_node_ids": _ids(dense),
                "candidate_node_ids": _ids(candidates),
                "selected_node_ids": [str(i) for i in included if i],
                "omitted_reason_counts": omitted_reasons,
                "returned_node_ids": _ids(selected) if isinstance(selected, Sequence) else None,
                "packer_version": (report or {}).get("packer_version") if isinstance(report, Mapping) else None,
                "baseline_request_bytes": (report or {}).get("baseline_request_bytes") if isinstance(report, Mapping) else None,
                "final_request_bytes": (report or {}).get("final_request_bytes") if isinstance(report, Mapping) else None,
            })
        except Exception as exc:  # noqa: BLE001
            self.errors.append(f"packer:{exc!r}")

    def build(
        self,
        *,
        planner_mode: str,
        queries: Sequence[str],
        a_native_snippets: Sequence[Any] | None,
        d_p_snippets: Sequence[Any],
        c2_receipt: Mapping[str, Any] | None,
        packer_expected: bool,
    ) -> dict[str, Any]:
        missing: list[str] = []
        try:
            self._register(d_p_snippets)
            if a_native_snippets is not None:
                self._register(a_native_snippets)
            d_p_ids = _ids(d_p_snippets)
            a_ids = _ids(a_native_snippets) if a_native_snippets is not None else None

            fused = self.fused_calls[-1] if self.fused_calls else None
            if not self.lexical:
                missing.append("lexical_hits_not_observed")
            if fused is None:
                missing.append("fused_ranking_not_observed")
            packer = self.packer_calls[-1] if self.packer_calls else None
            if packer is None:
                missing.append("packer_v2_not_observed" if packer_expected else "packer_v2_disabled_no_audit")
            if a_ids is None:
                missing.append("dense_baseline_A_native_not_available")
            if c2_receipt is None:
                missing.append("c2_receipt_absent")

            a_set = set(a_ids) if a_ids is not None else set()
            packed = [n for n in d_p_ids if n not in a_set] if a_ids is not None else None
            selected = packer["selected_node_ids"] if packer else None
            candidates = packer["candidate_node_ids"] if packer else None
            c2_spans = [
                {k: s.get(k) for k in ("document_id", "physical_page", "source_span_id", "source_sha256", "text_sha256")}
                for s in ((c2_receipt or {}).get("selected_source_spans") or [])
            ]
            visible = set(d_p_ids)
            consistency = {
                "selected_subset_of_candidates": (set(selected) <= set(candidates)) if packer else None,
                "packed_equals_selected_ordered": (packed == selected) if (packer and packed is not None) else None,
                "packed_subset_of_selected": (set(packed) <= set(selected)) if (packer and packed is not None) else None,
            }
            used = set(d_p_ids) | set(fused or []) | set(candidates or [])
            for q in self.lexical:
                used |= set(q["hit_node_ids"])
            return {
                "schema": LINEAGE_SCHEMA,
                "planner": {"mode": planner_mode, "query_count": len(queries), "queries": list(queries)},
                "lexical": {
                    "per_query": [{"query_index": i, **q, "count": len(q["hit_node_ids"])} for i, q in enumerate(self.lexical)],
                    "fused_node_ids": fused,
                    "fused_call_count": len(self.fused_calls),
                },
                "dense_baseline_node_ids": a_ids,
                "packer_candidate_node_ids": candidates,
                "selected_supplemental_node_ids": selected,
                "packer_omitted_reason_counts": packer["omitted_reason_counts"] if packer else None,
                "packer_call_count": len(self.packer_calls),
                "d_p_node_ids": d_p_ids,
                "packed_supplemental_node_ids": packed,
                "c2_recovered_source_spans": c2_spans,
                "counts": {
                    "lexical_hits_per_query": [len(q["hit_node_ids"]) for q in self.lexical],
                    "fused": len(fused) if fused is not None else None,
                    "packer_candidates": len(candidates) if candidates is not None else None,
                    "selected_supplemental": len(selected) if selected is not None else None,
                    "dense_baseline": len(a_ids) if a_ids is not None else None,
                    "d_p": len(d_p_ids),
                    "packed_supplemental": len(packed) if packed is not None else None,
                    "c2_recovered_spans": len(c2_spans),
                    "model_visible_d_p_nodes": len(visible),
                },
                "packer_bytes": {k: packer[k] for k in ("packer_version", "baseline_request_bytes", "final_request_bytes")} if packer else None,
                "consistency": consistency,
                "node_locators": {n: self.locators[n] for n in sorted(used) if n in self.locators},
                "locators_missing_for": sorted(n for n in used if n not in self.locators),
                "missing_instrumentation": missing + self.errors,
            }
        except Exception as exc:  # noqa: BLE001
            return {"schema": LINEAGE_SCHEMA, "missing_instrumentation": missing + self.errors + [f"build:{exc!r}"]}
