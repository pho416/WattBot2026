"""Stage 18B-ECLL1 — Evidence Demand Manifest (descriptive, shadow mode).

Reuse, no second LLM:
  * ``wattbot.visual.rafr.ranker.extract_question_requirements`` (deterministic heuristic extractor) supplies
    entity / measure / unit / year / answer-type candidates for the question and for each planner query.
  * ``wattbot.evidence.question_requirements`` (QuestionRequirementContract & friends) is the *LLM-produced* requirement
    schema; its vocabulary (scope dimensions, answer types) is referenced but the class is not instantiated here
    because that would require a second question-decomposition LLM call.

Every attribute is an ``Attr`` with an explicit state:
  explicit          verbatim question span or task contract (``quote``/``source`` recorded)
  planner_supported present in a Kohaku planner query (query index recorded)
  heuristic         proposed by the deterministic extractor, NOT verified (may be wrong)
  unknown           not determinable; NOT the same as "not required"
  not_required      the task contract establishes it is not required (e.g. answer_unit is_blank => no unit)

The manifest never filters evidence, never changes retrieval, never forces abstention.
"""
from __future__ import annotations

import re
from typing import Any, Sequence

from wattbot.visual.rafr.ranker import extract_question_requirements

MANIFEST_SCHEMA = "wattbot-evidence-demand-manifest-v1"
STATES = ("explicit", "planner_supported", "heuristic", "unknown", "not_required")

_RELATION_CUES = [
    (re.compile(r"(?i)\bhow many times\b|\bfactor\b|\bratio\b"), "ratio"),
    (re.compile(r"(?i)\bdiffer(?:s|ence)?\b|\bdisagree"), "difference"),
    (re.compile(r"(?i)\bhow much (?:more|less)\b|\bmore than\b|\bless than\b"), "comparison"),
    (re.compile(r"(?i)\b(?:total|sum|combined)\b"), "aggregation"),
]
_EVIDENCE_TYPE_CUES = [
    (re.compile(r"(?i)\b(?:figure|fig\.|chart|graph|plot|bar)\b"), "figure"),
    (re.compile(r"(?i)\btable\b"), "table"),
]


def attr(state: str, value: Any = None, **meta: Any) -> dict[str, Any]:
    assert state in STATES
    return {"state": state, "value": value, **meta}


UNKNOWN = lambda note=None: attr("unknown", None, **({"note": note} if note else {}))  # noqa: E731


def _verbatim(term: str, text: str) -> bool:
    return term.casefold() in text.casefold()


def _first_cue(cues, text: str):
    for rx, label in cues:
        m = rx.search(text)
        if m:
            return label, m.group(0)
    return None, None


def _shadow_operand_roles(question: str, answer_unit: str) -> dict[str, Any]:
    """Represent question fragments as unverified role hypotheses, never select facts.

    These are spans, not semantic claims; when ordering is not explicit the order
    remains unknown. No source, number, missing denominator, or answer is supplied.
    """
    match = re.search(r"(?i)\bhow many times\b", question)
    spans: list[str] = []
    order = "unknown"
    if match:
        before, after = question[:match.start()], question[match.end():]
        using = re.match(r"(?is)^\s*using\s+(.+?),\s*$", before)
        if using:
            fragments = re.split(r"(?i)\s+and\s+", using.group(1), maxsplit=1)
            if len(fragments) == 2:
                spans = fragments  # fragment order is not presumed mathematical order
        elif before.strip() and after.strip() and not before.rstrip().endswith(","):
            spans = [before.strip(' ,?'), after.strip(' ,?')]
            order = "question_order_heuristic_not_verified"
    roles = []
    for i, span in enumerate(spans, 1):
        yr = re.findall(r"\b(?:19|20)\d{2}\b", span)
        qualifiers = [m.group(0) for m in re.finditer(
            r"(?i)\b(?:U\.S\.|United States|global|worldwide|projected|measured|train(?:ing|ed)|inference|on-site|off-site|average|as high as|up to)(?!\w)", span)]
        roles.append({"role_id": f"R{i}", "state": "heuristic", "question_span": span.strip(),
                      "role_order": order, "years_explicit_in_span": yr,
                      "qualifiers_explicit_in_span": qualifiers,
                      "metric_cues": [m.group(0) for m in re.finditer(r"(?i)\b(?:water[- ]use effectiveness|water consumed|water|electricity|energy|emissions?)(?!\w)", span)],
                      "metric_scope_state": "unverified_question_fragment",
                      "source_assignment": "unknown", "operand_value": None})
    equivalence = bool(re.search(r"(?i)\bhousehold[- ]years?\b", question) and
                       re.search(r"(?i)\b(?:electricity|energy)\b", question))
    if equivalence and not roles:
        subject = re.search(r"(?i)^\s*(.+?)\s+consumes?\s+how many\b", question)
        unit_span = re.search(r"(?i)\bhousehold[- ]years?\b", question)
        if subject and unit_span:
            roles = [
                {"role_id": "R1", "state": "heuristic", "question_span": subject.group(1),
                 "role_order": "unknown", "years_explicit_in_span": [], "qualifiers_explicit_in_span": [],
                 "metric_cues": [], "metric_scope_state": "unknown",
                 "source_assignment": "unknown", "operand_value": None},
                {"role_id": "R2", "state": "unknown", "question_span": unit_span.group(0),
                 "role_order": "unknown", "years_explicit_in_span": [], "qualifiers_explicit_in_span": [],
                 "metric_cues": [], "metric_scope_state": "unknown",
                 "source_assignment": "unknown", "operand_value": None},
            ]
    return {"state": "heuristic" if roles or equivalence else "unknown", "roles": roles,
            "order_status": order,
            "denominator_status": "unknown_household_energy_rate_required" if equivalence else "unknown",
            "competing_assignments": "not_assessed", "automatic_selection": False}


def _demand(demand_id: str, *, kind: str, text: str, answer_unit: str, source: dict[str, Any], planner_query: bool,
            role: str) -> dict[str, Any]:
    req = extract_question_requirements(text, answer_unit if kind == "question" else "")
    ents = [e for e in req.entities if _verbatim(e, text)]
    src_state = "planner_supported" if planner_query else "explicit"
    ent_attr = (attr(src_state, ents, extractor="rafr.extract_question_requirements", quote_verified=True)
                if ents else UNKNOWN("no entity extracted"))
    metric_attr = (attr("planner_supported" if planner_query else "heuristic", list(req.measures),
                        extractor="rafr.extract_question_requirements", verified=False)
                   if req.measures else UNKNOWN("no measure extracted"))
    unit_raw = (answer_unit or "").strip()
    if kind == "question":
        unit_attr = (attr("not_required", None, basis="answer_unit is blank/is_blank in task contract")
                     if unit_raw.casefold() in {"", "is_blank", "none"} else
                     attr("explicit", unit_raw, source="task_contract.answer_unit"))
    else:
        unit_attr = UNKNOWN("facet-level unit not derivable from query text")
    scope: dict[str, Any] = {
        "time": attr(src_state, list(req.years), quote_verified=True) if req.years else UNKNOWN(),
        "geography": (attr(src_state, [g.group(0)], quote_verified=True) if (g := re.search(r"(?i)\b(?:U\.S\.(?!\w)|United States\b)", text)) else UNKNOWN("not asserted; absence in question is not proof geography is irrelevant")),
        "dataset": UNKNOWN(),
        "stage": UNKNOWN(),
        "condition": UNKNOWN(),
    }
    rel_label, rel_quote = _first_cue(_RELATION_CUES, text)
    relation_attr = attr(src_state, rel_label, quote=rel_quote) if rel_label else UNKNOWN()
    et_label, et_quote = _first_cue(_EVIDENCE_TYPE_CUES, text)
    evidence_type = attr("explicit" if not planner_query else "planner_supported", et_label, quote=et_quote) if et_label else UNKNOWN()
    resolved = bool(ents or req.measures)
    return {
        "demand_id": demand_id,
        "kind": kind,
        "resolution": "resolved_heuristic" if resolved else "unresolved",
        "question_text_retained": text if not resolved or kind == "question" else None,
        "source": source,
        "target_entity": ent_attr,
        "required_metric": metric_attr,
        "required_scope": scope,
        "required_unit": unit_attr,
        "required_relation": relation_attr,
        "expected_evidence_type": evidence_type,
        "answer_role": attr("heuristic" if kind == "question" else "unknown", role, basis="extractor.answer_type") if kind == "question"
        else UNKNOWN("facet role (operand/final) not determinable without an LLM"),
        "required": True if kind == "question" else "unknown",
    }


def build_demand_manifest(*, qid: str, question: str, answer_unit: str, planner_queries: Sequence[str],
                          planner_status: str | None, planner_provenance: str) -> dict[str, Any]:
    """Build the descriptive manifest from the question and (cached or live) planner output.

    ``planner_status``: 'success'|'fallback'|None. None (cached receipts without telemetry) is recorded as
    ``planner_status_unknown`` and its queries are still used as retrieval probes, never as proof of decomposition.
    A literal ``[question]`` plan (fallback or legitimate single query) yields no extra facets.
    """
    q_req = extract_question_requirements(question, answer_unit)
    demands = [_demand("D0", kind="question", text=question, answer_unit=answer_unit,
                       source={"type": "question"}, planner_query=False, role=q_req.answer_type)]
    facet_queries = [(i, q) for i, q in enumerate(planner_queries) if q.strip() and q.strip() != question.strip()]
    for n, (i, q) in enumerate(facet_queries, 1):
        demands.append(_demand(f"D{n}", kind="planner_facet", text=q, answer_unit="", source={"type": "planner_query", "query_index": i},
                               planner_query=True, role="unknown"))
    notes = []
    if planner_status is None:
        notes.append("planner_status_unknown: cached planner receipt lacks status/finish_reason telemetry")
    if len(planner_queries) == 1 and planner_queries[0].strip() == question.strip():
        notes.append("single literal-question plan: no planner facets; cannot distinguish legitimate single query from fallback without telemetry"
                     if planner_status is None else f"single literal-question plan with planner_status={planner_status}")
    return {
        "schema": MANIFEST_SCHEMA, "question_id": qid, "mode": "shadow_descriptive",
        "planner": {"status": planner_status, "provenance": planner_provenance, "queries": list(planner_queries)},
        "demands": demands,
        "shadow_operand_roles": _shadow_operand_roles(question, answer_unit),
        "demand_query_links": [{"demand_id": d["demand_id"], "query_indices": ([d["source"]["query_index"]] if d["kind"] == "planner_facet"
                                                                                   else list(range(len(planner_queries))))}
                               for d in demands],
        "notes": notes,
        "guarantees": {"filters_evidence": False, "changes_retrieval": False, "forces_abstention": False,
                       "invented_attributes": False},
    }
