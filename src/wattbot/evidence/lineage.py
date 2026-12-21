"""Stage 18A — compact, read-only node-ID evidence lineage for unified submission checkpoints.

Pure observation: nothing here reorders, filters, mutates, or re-scores retrieval/packing objects, and no text
is logged (only node IDs, locators and a text hash). ``LineageRecorder`` methods never raise; failures are
recorded under ``missing_instrumentation`` so a lineage fault can never alter model-visible context.
"""
from __future__ import annotations

import hashlib
import json
import re

from wattbot.common import digest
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

    def __init__(self, *, observe_final_evidence: bool = False) -> None:
        self.observe_final_evidence = observe_final_evidence
        self.reset()

    def reset(self) -> None:
        self.lexical: list[dict[str, Any]] = []
        self.fused_calls: list[list[str]] = []
        self.packer_calls: list[dict[str, Any]] = []
        self.locators: dict[str, dict[str, Any]] = {}
        self.errors: list[str] = []
        self.observed_packer_audits: list[dict[str, Any]] = []
        self.observed_stage_receipts: dict[str, Any] = {}

    def _register(self, items: Sequence[Any]) -> None:
        for it in items:
            loc = node_locator(it)
            if self.observe_final_evidence:
                node = getattr(it, "node", it)
                metadata = getattr(node, "metadata", None) or getattr(it, "metadata", None) or {}
                for key in ("source_span_id", "parent_id", "parent_node_id", "table_id", "figure_id", "physical_page"):
                    if isinstance(metadata, Mapping) and isinstance(metadata.get(key), (str, int, float, bool)):
                        loc[key] = metadata[key]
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
            if self.observe_final_evidence:
                keys = ("node_id", "candidate_rank", "decision", "reason", "utility", "retrieval_score", "marginal_coverage", "subquery_rel", "doc_factor", "overlap_factor", "size_factor", "agg_rank", "query_ranks")
                self.observed_packer_audits.extend({k: a[k] for k in keys if k in a} for a in audit if isinstance(a, Mapping))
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

    def observe_stage_receipt(self, stage: str, receipt: Any) -> None:
        """Copy existing metadata fields only; no texts or inferred associations."""
        if not self.observe_final_evidence:
            return
        allowed = {'node_id', 'selected_node_ids', 'expanded_node_ids', 'stitched_node_ids',
                   'added_neighbor_ids', 'anchor_node_id', 'paragraph_id', 'document_id',
                   'page', 'physical_page', 'source_span_id', 'source_sha256', 'text_sha256',
                   'table_id', 'figure_id', 'figure', 'image_sha256', 'region', 'trigger',
                   'selected_source_spans', 'selected', 'recovery', 'rafr', 'visual',
                   'status', 'reason', 'policy', 'schema', 'applied', 'enabled', 'node_kind',
                   'selected_figure', 'triggered', 'visual_perception', 'live_v6_trace',
                   'source', 'sources', 'source_type', 'observation_id', 'figure_candidates',
                   'candidate_count', 'node_ids', 'selected_node_ids'}
        def clean(value: Any, depth: int = 0) -> Any:
            if depth > 8:
                return None
            if isinstance(value, Mapping):
                return {str(k): clean(v, depth + 1) for k, v in value.items() if k in allowed}
            if isinstance(value, (list, tuple)):
                return [clean(v, depth + 1) for v in value]
            if value is None or isinstance(value, (str, int, float, bool)):
                return value
            return None
        try:
            self.observed_stage_receipts[str(stage)] = clean(receipt)
        except Exception as exc:
            self.errors.append(f'observe_stage:{stage}:{exc!r}')

    def final_evidence_manifest(self, request: Mapping[str, Any]) -> dict[str, Any] | None:
        """Observe final literal blocks; unknown upstream-to-block joins stay unknown.

        Offsets are UTF-8 bytes in user message content, not JSON-wire offsets.
        The source tags and recovery/table/visual identifiers are recorded only
        when literally emitted; no matching by same source or similar text.
        """
        if not self.observe_final_evidence:
            return None
        try:
            message = request['messages'][1]['content']
            if not isinstance(message, str):
                raise ValueError('non-text user message')
            cue = 'JSON Answer:'
            if message.count(cue) != 1:
                raise ValueError('ambiguous answer cue')
            end = message.index(cue)
            marker = message.rfind('\n\nReturn STRICT JSON', 0, end)
            context = message.find('\n\nContext:')
            start = context + len('\n\nContext:') if context >= 0 else 0
            boundary = marker if marker >= 0 else end
            if not start <= boundary <= end:
                raise ValueError('ambiguous evidence boundaries')
            tag = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;([^\]\n]*))?\]')
            ranges = [(start, boundary, 'main_context'), (boundary, end, 'post_instruction_pre_answer')]
            blocks = []
            for left, right, segment in ranges:
                region = message[left:right]
                matches = list(tag.finditer(region))
                for i, match in enumerate(matches):
                    a = left + match.start()
                    b = left + (matches[i + 1].start() if i + 1 < len(matches) else len(region))
                    text = message[a:b]
                    attrs = {}
                    for item in (match.group(2) or '').split(';'):
                        if '=' in item:
                            k, v = item.split('=', 1)
                            if k.strip() in ('source_type', 'page', 'figure', 'image_sha256'):
                                attrs[k.strip()] = v.strip()
                    recovery = re.search(r'\(Selective recovery \[([^\]]+)\]: ([^,\n]+), p\.([^\)]+)\)', text)
                    table = re.search(r'Pinned-PDF table grid ([^\s(]+)', text)
                    visual = re.search(r'V1 Comparative Visual Extraction \(([^)]+)\)', text)
                    recovery_receipt = self.observed_stage_receipts.get('cp_recovery') or {}
                    selected_ids = recovery_receipt.get('selected_node_ids') or [] if isinstance(recovery_receipt, Mapping) else []
                    recovered_id = recovery.group(2) if recovery else None
                    bound_node = recovered_id if recovered_id and recovered_id in selected_ids else None
                    blocks.append({
                        'occurrence': len(blocks), 'segment': segment, 'ref_id': match.group(1),
                        'message_utf8_start': len(message[:a].encode('utf-8')),
                        'message_utf8_end': len(message[:b].encode('utf-8')),
                        'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
                        'literal_tag_attributes': attrs,
                        'emitted_recovery': ({'trigger': recovery.group(1), 'node_id': recovery.group(2), 'page': recovery.group(3)} if recovery else None),
                        'emitted_table_id': table.group(1) if table else None,
                        'emitted_visual_id': visual.group(1) if visual else None,
                        'upstream_node_binding': bound_node,
                        'upstream_node_binding_status': ('exact_recovery_marker_and_receipt' if bound_node else 'unknown_no_authenticated_emission_link'),
                        'parent_child_relation': None,
                    })
            if len(tag.findall(message)) != len(blocks) or message.count('[ref_id=') != len(blocks):
                raise ValueError('unrecognized or out-of-segment source tag')
            wire = json.dumps(request, ensure_ascii=False).encode('utf-8')
            fields = ('document_id', 'page', 'paragraph_id', 'source_sha256', 'source_span_id', 'parent_id', 'table_id', 'figure_id')
            upstream_coverage = {k: sum(k in loc for loc in self.locators.values()) for k in fields}
            linked_ids = {b['upstream_node_binding'] for b in blocks if b['upstream_node_binding']}
            coverage = {'upstream_locator_count': len(self.locators),
                        'upstream_fields_observed': upstream_coverage,
                        'missing_in_observed_upstream_locators': {k: len(self.locators) - n for k, n in upstream_coverage.items()},
                        'final_block_count': len(blocks),
                        'authenticated_block_node_bindings': sum(bool(b['upstream_node_binding']) for b in blocks),
                        'upstream_nodes_without_authenticated_final_binding': sorted(set(self.locators) - linked_ids),
                        'unbound_interpretation': 'not observed at serialization; upstream selection and serialization loss cannot be distinguished without an emission receipt'}
            return {'schema': 'wattbot-final-evidence-observer-v1',
                    'request_sha256': digest(request), 'wire_sha256': hashlib.sha256(wire).hexdigest(),
                    'blocks': blocks, 'coverage': coverage, 'packer_audit': list(self.observed_packer_audits),
                    'stage_receipts': dict(self.observed_stage_receipts),
                    'upstream_locators': dict(self.locators), 'observer_errors': list(self.errors),
                    'unknown_relationship_policy': 'no inferred block-node, hierarchy or semantic links'}
        except Exception as exc:
            return {'schema': 'wattbot-final-evidence-observer-v1', 'request_sha256': digest(request),
                    'status': 'observer_failed', 'error': repr(exc)}
