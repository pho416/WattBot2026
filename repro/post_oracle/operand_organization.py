"""WP5 — Source-Grounded Operand Organization (Opt-In, Non-Calculating, Ambiguity-Preserving).

Extracts a structured, non-calculating operand summary from visible [ref_id=...] spans ONLY:
  - entity, metric, numerical value, unit, scope, temporal qualifiers, exclusions,
    source identity & exact locator, question-conditioned relation type.
  - NEVER computes or supplies a final answer.
  - NEVER uses gold operands or per-question rules.
  - NEVER reintroduces S1 strict abstention/verification gates.
  - May retain multiple candidate operands, but the default bounded view can omit alternatives.
    Candidate scopes and metric labels are unverified; this component remains on HOLD.
"""
from __future__ import annotations

import copy
import json
import re
from typing import Any, Mapping

from repro.stage14_rafr.rafr_ranker import extract_question_requirements
from repro.stage18b.demand_manifest import _RELATION_CUES, _first_cue

# A native prompt may use unclosed source tags, adjacent tags, or tagged raster
# blocks. Stop at *every* next opening tag, never at whitespace alone.
_BLOCK_RE = re.compile(
    r"\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\r\n]*)?\]([\s\S]*?)"
    r"(?:\[/ref_id=\1\]|(?=\[ref_id=[A-Za-z0-9_.-]+(?:;[^\]\r\n]*)?\]|\n\n(?:Question:|Return STRICT JSON|JSON Answer:)|\Z))"
)
_VAL_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9])(\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"((?:(?:thousand|million|billion)\s+)?(?:MWh|GWh|TWh|kWh|Wh|L/kWh|l/kWh|liters?\s*/\s*kWh|liters?\s+of\s+water\s+per\s+kilowatt[- ]hour|megawatt[- ]hours?|gallons?|MW|GW|kW|tCO2e?|kg\s*CO2e?|years?|%|percent|PUE|WUE|(?:average\s+)?(?:U\.?S\.?\s+)?(?:residential\s+)?households?))(?!\w)",
    re.I,
)
_YEAR_RE = re.compile(r"\b(20\d{2}|199\d)\b")
_SCOPE_RE = re.compile(r"(?i)\b(U\.?S\.?|United States|global|world|worldwide|national|AWS|Amazon|Google|OpenAI|Meta|Microsoft|Wisconsin|on-site|off-site|pre-training|training|inference|residential households?)\b")
_EXCL_RE = re.compile(r"(?i)\b(excluding|not including|without|except|as high as|up to|theoretical(?:ly)?|fine-tuning|BLOOMz)\b")


def extract_source_grounded_operands(
    request_body: Mapping[str, Any],
    *,
    question: str,
    answer_unit: str,
    max_operands: int | None = 8,
) -> dict[str, Any]:
    """Extract non-calculating candidates from visible blocks, without verified role binding."""
    req = extract_question_requirements(question, answer_unit)
    rel_label, rel_quote = _first_cue(_RELATION_CUES, question)
    msg = request_body["messages"][1]["content"]

    q_ents = [e.lower() for e in req.entities if len(e) >= 3]
    _stop = {"what", "which", "when", "where", "how", "does", "the", "and", "for", "that", "this", "with", "from", "using", "reported", "many", "times", "more", "than"}
    q_terms = list(dict.fromkeys(
        [t.lower() for t in req.distinctive_terms if len(t) >= 3]
        + [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", question) if t.lower() not in _stop]
    ))

    candidates: list[dict[str, Any]] = []
    for block_idx, m in enumerate(_BLOCK_RE.finditer(msg)):
        doc_id = m.group(1)
        body = m.group(2)
        # Consecutive source lines can split an operand from its qualifier or
        # unit. Three-line windows preserve original characters and source tag.
        lines = list(re.finditer(r"[^\n]+", body))
        windows = ((lines[i].start(), lines[min(i + 2, len(lines) - 1)].end())
                   for i in range(len(lines)))
        for window_start, window_end in windows:
            raw = body[window_start:window_end]
            leading = len(raw) - len(raw.lstrip())
            s = raw.strip()
            if len(s) < 20 or len(s) > 700:
                continue
            slow = s.lower()
            term_hits = sum(1 for t in q_terms if t in slow) + sum(2 for e in q_ents if e in slow)
            if term_hits < 2:
                continue
            values = list(_VAL_UNIT_RE.finditer(s))
            for vi, vm in enumerate(values):
                val, unit = vm.group(1), vm.group(2)
                # Keep a short, exact context around this value, partitioned at
                # midpoints between neighboring value/unit mentions. These are
                # lexical cues only, not validated semantic bindings.
                left = max(0, vm.start() - 256)
                right = min(len(s), vm.end() + 256)
                if vi:
                    left = max(left, (values[vi - 1].end() + vm.start()) // 2)
                if vi + 1 < len(values):
                    right = min(right, (vm.end() + values[vi + 1].start()) // 2)
                local = s[left:right]
                yrs = sorted(set(_YEAR_RE.findall(local)))
                scopes = sorted(set(sm.group(1) for sm in _SCOPE_RE.finditer(local)))
                excls = sorted(set(em.group(1) for em in _EXCL_RE.finditer(local)))
                matched_ents = [e for e in req.entities if e.lower() in slow]
                candidates.append({
                    "score": term_hits + len(scopes) * 0.5 + (1.0 if yrs else 0.0),
                    "entity": matched_ents or ["unspecified_in_span"],
                    "metric": list(req.measures[:2]) or ["question_metric"],
                    "metric_basis": "question_heuristic_not_source_verified",
                    "role_assignment": "unknown",
                    "value": val,
                    "unit": unit,
                    "scope": scopes or ["unspecified"],
                    "temporal_qualifiers": yrs or ["unspecified"],
                    "exclusions_or_caveats": excls,
                    "scope_and_qualifier_basis": "local_value_context_cues_not_bound_or_verified",
                    "local_value_context": local,
                    "source_ref_id": doc_id,
                    "locator": f"{doc_id}:block_{block_idx}",
                    "verbatim_quote": s,
                    "prompt_value_offset": m.start(2) + window_start + leading + vm.start(1),
                })

    # Coalescing overlapping windows by exact occurrence preserves separate
    # same-valued facts with potentially different years and scopes.
    seen: set[tuple[str, int]] = set()
    selected: list[dict[str, Any]] = []
    for c in sorted(candidates, key=lambda x: (-x["score"], x["source_ref_id"], x["value"])):
        k = (c["source_ref_id"], c["prompt_value_offset"])
        if k in seen:
            continue
        seen.add(k)
        c_out = {kk: vv for kk, vv in c.items() if kk != "score"}
        selected.append(c_out)
        if max_operands is not None and len(selected) >= max_operands:
            break

    distinct_docs = sorted({o["source_ref_id"] for o in selected})
    ambiguous = len(distinct_docs) > 2 or len(selected) > 3
    return {
        "schema": "wattbot-post-oracle-operand-organization-v1",
        "question_relation_type": rel_label or "unspecified",
        "relation_cue_quote": rel_quote,
        "requested_answer_unit": answer_unit,
        "operand_count": len(selected),
        "candidate_count_before_limit": len({(c["source_ref_id"], c["prompt_value_offset"]) for c in candidates}),
        "truncated": max_operands is not None and len({(c["source_ref_id"], c["prompt_value_offset"]) for c in candidates}) > len(selected),
        "distinct_source_docs": distinct_docs,
        "ambiguous_or_multi_source_explicit": ambiguous,
        "calculated_final_answer_included": False,
        "operands": selected,
    }


def apply_operand_organization(
    request_body: Mapping[str, Any],
    *,
    question: str,
    answer_unit: str,
    max_operands: int = 8,
    max_bytes: int = 3_200,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Append a bounded, non-calculating source-grounded operand table only for relational numeric questions."""
    rel_label, _ = _first_cue(_RELATION_CUES, question)
    req = copy.deepcopy(dict(request_body))
    if not rel_label:
        return req, {"triggered": False, "reason": "no_explicit_numeric_relation_cue", "changed": False}

    org = extract_source_grounded_operands(request_body, question=question, answer_unit=answer_unit, max_operands=max_operands)
    if org["operand_count"] < 2:
        return req, {"triggered": False, "reason": "fewer_than_2_grounded_operands", "changed": False, **org}

    block = (
        "[SOURCE-GROUNDED CANDIDATE OPERANDS (NON-CALCULATING; ALL VISIBLE SOURCES PRESERVED)]\n"
        f"Relation type: {org['question_relation_type']} | Requested unit: {answer_unit} | Ambiguous/multi-source: {org['ambiguous_or_multi_source_explicit']}\n"
        + json.dumps(org["operands"], ensure_ascii=False)
        + "\n[/SOURCE-GROUNDED CANDIDATE OPERANDS]"
    )
    if len(block.encode("utf-8")) > max_bytes:
        # Trim operands until within strict separate byte budget
        ops = list(org["operands"])
        while ops and len(block.encode("utf-8")) > max_bytes:
            ops.pop()
            block = (
                "[SOURCE-GROUNDED CANDIDATE OPERANDS (NON-CALCULATING; ALL VISIBLE SOURCES PRESERVED)]\n"
                f"Relation type: {org['question_relation_type']} | Requested unit: {answer_unit} | Ambiguous/multi-source: {org['ambiguous_or_multi_source_explicit']}\n"
                + json.dumps(ops, ensure_ascii=False)
                + "\n[/SOURCE-GROUNDED CANDIDATE OPERANDS]"
            )
        org["operands"] = ops
        org["operand_count"] = len(ops)

    req["messages"][1]["content"] = req["messages"][1]["content"] + "\n\n" + block
    return req, {
        "triggered": True,
        "changed": True,
        "added_bytes": len(block.encode("utf-8")),
        "original_evidence_preserved": True,
        **{k: v for k, v in org.items() if k != "operands"},
    }


def allocate_shadow_candidates(operands, roles, *, max_items, max_bytes, strategy="global"):
    """Compare bounded review candidates without assigning operands or changing prompts.

    `operands` are already ordered by the existing extractor. A role-aware pass
    reserves opportunities by lexical overlap with question fragments, and fills
    remaining capacity in original order. Ambiguous role scores remain unassigned;
    selection is merely an inspection allocation, not semantic verification.
    """
    if strategy not in {"global", "role_aware"} or max_items < 0 or max_bytes < 2:
        raise ValueError("invalid shadow allocation")
    import re
    from collections import deque
    stop = {"the", "for", "and", "are", "was", "what", "how", "many", "times", "more", "than", "that", "this", "using", "reported", "roughly", "average", "per", "data", "centers"}
    def tokens(t):
        normalized = re.sub(r"\bu\.s\.?(?!\w)", "us", str(t).casefold())
        normalized = re.sub(r"\bgpt[- ]?(\d+[a-z]?)\b", r"gpt\1", normalized)
        vals = set()
        for v in re.findall(r"[a-z0-9]+", normalized):
            if (len(v) <= 2 and v != "us") or v in stop:
                continue
            if v in {"trained", "training", "trains"}:
                v = "train"
            elif v in {"generating", "generation", "generated", "generates"}:
                v = "generat"
            elif v in {"consumed", "consumption", "consumes", "consuming"}:
                v = "consum"
            elif len(v) > 4 and v.endswith("s"):
                v = v[:-1]
            vals.add(v)
        return vals
    role_toks = [tokens(r.get("question_span", "")) for r in roles]
    # Role weights are diagnostic only and are not attached as verified roles.
    scores = []
    for c in operands:
        ct = tokens(c.get("local_value_context") or c.get("verbatim_quote") or "")
        scores.append([len(rt & ct) for rt in role_toks])
    ranked = []
    if strategy == "role_aware" and role_toks:
        queues = []
        for j in range(len(role_toks)):
            order = sorted((i for i in range(len(operands)) if scores[i][j] > 0), key=lambda i: (-scores[i][j], i))
            # Prefer distinct source/value/unit combinations before repeated
            # mentions; retained full pool preserves all occurrences and scope.
            first, repeated, seen_keys = [], [], set()
            for i in order:
                key = (operands[i].get("source_ref_id"), operands[i].get("value"), operands[i].get("unit"))
                (repeated if key in seen_keys else first).append(i)
                seen_keys.add(key)
            queues.append(deque(first + repeated))
        # Round-robin roles; all matches remain tentative and may overlap.
        while any(queues):
            for queue in queues:
                if queue:
                    ranked.append(queue.popleft())
    ranked.extend(range(len(operands)))
    selected = []; seen = set(); used = len(b"[]")
    for idx in ranked:
        if idx in seen:
            continue
        seen.add(idx)
        candidate = dict(operands[idx])
        candidate["shadow_role_scores"] = scores[idx]
        candidate["shadow_role_status"] = "unassigned"
        if len(selected) >= max_items:
            break
        size = len(json.dumps(selected + [candidate], ensure_ascii=False, sort_keys=True).encode("utf-8"))
        if size > max_bytes:
            continue
        used = size
        selected.append(candidate)
    return {"strategy": strategy, "max_items": max_items, "max_bytes": max_bytes,
            "serialized_candidate_bytes": used, "candidates": selected,
            "automatic_selection": False, "semantic_role_assignment": False}
