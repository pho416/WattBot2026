"""WP2 — Guarded Planner Repair (Conservative, Non-Destructive, Leakage-Guarded).

Preserves valid P0 queries verbatim. Triggers repair ONLY on observable runtime planner failures:
  1. Verbatim fallback (queries == [question])
  2. Invalid / truncated structured planner output (fallback_used=True)
  3. Unresolved explicit multi-document or comparison requirements with only 1 query.

Rejects direct-answer leakage, speculative numeric answers not present in the question, and
question-answer substitution. Merges accepted repaired queries additively alongside existing
support (never deleting valid P0 queries). No question-ID triggers or gold hints.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence


_BOOL_LEAK_RE = re.compile(r"(?i)^\s*(?:true|false|yes|no|correct|incorrect)\s*[:.,\-]")
_NUM_RE = re.compile(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b")
_FORMAT_CONSTRAINED_RE = re.compile(
    r"(?i)\b(?:true or false|answer with a noun phrase|answer yes or no|at most (?:two|three|four) words)\b"
)
_MULTI_DOC_CUE_RE = re.compile(
    r"(?i)\b(?:two documents|two papers|two studies|differ|disagree|how many times|compare|versus|vs\.?|while a later|compared to)\b"
)
_STOPWORDS = {
    "what", "which", "when", "where", "who", "how", "does", "did", "was", "were", "are", "is",
    "the", "and", "for", "that", "this", "with", "from", "into", "about", "their", "there",
    "than", "then", "also", "only", "both", "each", "many", "much", "most", "more", "less",
    "have", "has", "had", "been", "being", "will", "would", "could", "should", "answer",
    "using", "used", "reported", "reports", "state", "across", "between", "within", "figure",
    "figures", "true", "false", "noun", "phrase", "words", "three", "besides", "itself",
    "additional", "levels", "capture", "consumption", "so", "not", "all",
}


def detect_planner_failure(
    *,
    question: str,
    answer_unit: str,
    p0_queries: Sequence[str],
    planner_status: str | None = None,
    fallback_used: bool | None = None,
) -> dict[str, Any]:
    """Identify observable runtime planner failures without touching gold data."""
    qs = [q.strip() for q in p0_queries if str(q).strip()]
    reasons: list[str] = []
    if not qs:
        reasons.append("empty_query_list")
    if fallback_used is True or planner_status == "fallback":
        reasons.append("invalid_or_truncated_output")
    if len(qs) == 1 and qs[0].casefold() == question.strip().casefold():
        reasons.append("verbatim_fallback")

    # Check unresolved explicit multi-doc/comparison requirement when only 1 query exists
    if len(qs) == 1 and _MULTI_DOC_CUE_RE.search(question):
        if "verbatim_fallback" not in reasons:
            reasons.append("unresolved_multi_doc_or_comparison_single_query")

    return {
        "needs_repair": bool(reasons),
        "reasons": reasons,
        "original_query_count": len(qs),
    }


def validate_repaired_query(query: str, question: str) -> tuple[bool, str | None]:
    """Reject direct-answer leakage, speculative numeric answers, and Q-A substitution."""
    q = (query or "").strip()
    if not q or len(q) < 4:
        return False, "empty_or_too_short"
    if _BOOL_LEAK_RE.match(q):
        return False, "boolean_direct_answer_leakage"

    # Reject speculative numeric answers not present in the question
    q_nums = set(_NUM_RE.findall(question))
    cand_nums = set(_NUM_RE.findall(q))
    novel_nums = [n for n in cand_nums if n not in q_nums and not (len(n) == 4 and n.startswith(("19", "20")))]
    if novel_nums:
        return False, f"speculative_numeric_leakage:{','.join(sorted(novel_nums))}"

    # Reject ultra-short direct-answer substitution on format-constrained questions
    if _FORMAT_CONSTRAINED_RE.search(question):
        q_toks = {t.lower() for t in re.findall(r"[A-Za-z0-9]+", question) if len(t) >= 3}
        c_toks = [t.lower() for t in re.findall(r"[A-Za-z0-9]+", q) if len(t) >= 3]
        overlap = sum(1 for t in c_toks if t in q_toks)
        if len(c_toks) <= 3 and overlap == 0:
            return False, "format_constrained_direct_answer_substitution"

    return True, None


def _deterministic_clause_decompose(question: str, answer_unit: str) -> list[str]:
    """Zero-cost deterministic decomposition fallback when no live/cached P1 receipt exists."""
    # Split on clause boundaries (while, whereas, compared to, versus, semicolon, comma-clause)
    clean_q = re.sub(r"(?i)\b(?:true or false|answer with a noun phrase[^.]*\.?)", "", question).strip()
    clauses = re.split(r"(?i)\b(?:while|whereas|compared to|versus|vs\.?|and the)\b|[;]", clean_q)
    out: list[str] = []
    for cl in clauses:
        toks = [t for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-/]*", cl) if t.lower() not in _STOPWORDS and len(t) >= 2]
        if len(toks) >= 3:
            q_str = " ".join(toks[:10])
            if q_str.casefold() != question.strip().casefold() and q_str not in out:
                out.append(q_str)
    # Also build a compact keyword query preserving hyphenated technical terms & unit
    all_toks = [t for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-/]*", clean_q) if t.lower() not in _STOPWORDS and len(t) >= 2]
    if answer_unit and answer_unit.lower() not in ("is_blank", "none", ""):
        if answer_unit.lower() not in {t.lower() for t in all_toks}:
            all_toks.append(answer_unit)
    if len(all_toks) >= 3:
        kw_q = " ".join(all_toks[:12])
        if kw_q not in out and kw_q.casefold() != question.strip().casefold():
            out.append(kw_q)
    return out[:2]


def apply_guarded_planner_repair(
    *,
    qid: str,
    question: str,
    answer_unit: str,
    p0_queries: Sequence[str],
    candidate_repaired_queries: Sequence[str] | None = None,
    planner_status: str | None = None,
    fallback_used: bool | None = None,
    max_total_queries: int = 4,
) -> tuple[list[str], dict[str, Any]]:
    """Conservatively repair observable planner failures while preserving all valid P0 queries."""
    orig = [q.strip() for q in p0_queries if str(q).strip()]
    diag = detect_planner_failure(
        question=question, answer_unit=answer_unit, p0_queries=orig,
        planner_status=planner_status, fallback_used=fallback_used,
    )
    if not diag["needs_repair"]:
        return list(orig), {
            "question_id": qid,
            "repair_triggered": False,
            "reasons": [],
            "source": "preserved_valid_p0",
            "rejected_candidates": [],
            "added_queries": [],
            "final_queries": list(orig),
        }

    # Source of candidate repairs: eligible cached/live P1 receipt if provided, else deterministic clause fallback
    if candidate_repaired_queries:
        raw_cands = list(candidate_repaired_queries)
        cand_source = "eligible_p1_receipt_guarded"
    else:
        raw_cands = _deterministic_clause_decompose(question, answer_unit)
        cand_source = "deterministic_clause_fallback"

    accepted: list[str] = []
    rejected: list[dict[str, str]] = []
    seen = {q.casefold() for q in orig}

    for cq in raw_cands:
        ok, rej_reason = validate_repaired_query(cq, question)
        if not ok:
            rejected.append({"query": cq, "reason": rej_reason or "rejected"})
            continue
        if cq.strip().casefold() not in seen:
            accepted.append(cq.strip())
            seen.add(cq.strip().casefold())

    # If all P1 candidates were rejected due to leakage, fall back to deterministic clause decomposition
    if not accepted and cand_source == "eligible_p1_receipt_guarded":
        for cq in _deterministic_clause_decompose(question, answer_unit):
            ok, _ = validate_repaired_query(cq, question)
            if ok and cq.strip().casefold() not in seen:
                accepted.append(cq.strip())
                seen.add(cq.strip().casefold())
        if accepted:
            cand_source = "p1_rejected_deterministic_fallback"

    # Additive merge: preserve original P0 queries, append accepted repairs up to max_total_queries
    merged = list(orig)
    added: list[str] = []
    for aq in accepted:
        if len(merged) >= max_total_queries:
            break
        merged.append(aq)
        added.append(aq)

    return merged, {
        "question_id": qid,
        "repair_triggered": True,
        "reasons": diag["reasons"],
        "source": cand_source,
        "rejected_candidates": rejected,
        "added_queries": added,
        "final_queries": merged,
    }


def resolve_cp_planner(*, qid, question, answer_unit, model_id, dispatch,
                       candidate_repaired_queries=None):
    """Generate a P0 plan via an injected budgeted dispatch, then guard it.

    Transport and budget errors propagate. This function does not provide a
    provider or a live runtime profile.
    """
    from wattbot_research.cp_p0_contract import PLANNER_PRESETS, build_planner_request, parse_planner_content

    cfg = PLANNER_PRESETS['P0']
    request = build_planner_request(model_id, question, cfg)
    response = dispatch(request)
    if not isinstance(response, dict):
        raise ValueError('planner response must be an object')
    choices = response.get('choices') or []
    if choices:
        choice = choices[0] or {}
        message = choice.get('message') or {}
        parsed = parse_planner_content(message.get('content') or '', question,
                                       choice.get('finish_reason'), cfg)
    else:
        parsed = parse_planner_content('', question, None, cfg)
    queries, receipt = apply_guarded_planner_repair(
        qid=qid, question=question, answer_unit=answer_unit,
        p0_queries=parsed['queries'], candidate_repaired_queries=candidate_repaired_queries,
        planner_status=parsed['planner_status'], fallback_used=parsed['fallback_used'])
    return queries, {'p0': parsed, 'repair': receipt}
