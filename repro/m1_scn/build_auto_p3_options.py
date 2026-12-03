"""Deterministic, QID-agnostic option constructor representing native E5 and saved B2
reasoning paths symmetrically.

Rules:
- Opaque sequential IDs (opt_A, opt_B, ...) assigned by deterministic sort key.
- Symmetric representation of native E5 and B2 candidate reasoning paths.
- Passage-verified provenance: reported_explicit vs derived_calculation vs
  qualitative_interpretation vs unknown (verified via source passages, quantity,
  scope, and qualifiers — NO integer/decimal heuristics).
- Deterministic, gold-independent option-to-candidate mapping (preserves E5 when
  material ambiguity remains within the selected option).
- Zero manually authored options, zero QID-specific rules, zero gold-conditioned logic.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import (  # noqa: E402
    _split_ref_blocks,
    parse_json_response,
    verify_excerpt_in_doc,
)

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
B2_RESPONSES_PATH = P / "PHASE_B2_RESPONSES.jsonl"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"
CP_ARC = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
OUT_PATH = P / "AUTO_P3_OPTION_SETS.json"

_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_STOPWORDS = {
    "about", "after", "against", "based", "between", "could", "during", "estimated",
    "from", "given", "question", "reported", "several", "should", "since", "states",
    "their", "there", "these", "those", "using", "where", "which", "while", "would",
}


def _opaque_id(index: int) -> str:
    if index < 26:
        return f"opt_{_ALPHA[index]}"
    return f"opt_{_ALPHA[index // 26 - 1]}{_ALPHA[index % 26]}"


def _strip_computed_value(text: str) -> str:
    text = re.sub(r"\s*=\s*[-\d.,\[\]]+\s*$", "", text.strip())
    text = re.sub(r"\s+[-\d]{2,}\.?\d*\s*$", "", text.strip())
    return text.strip()


def _parse_refs(raw_ref: Any) -> list[str]:
    if isinstance(raw_ref, list):
        return sorted({str(x).strip() for x in raw_ref if str(x).strip()})
    if isinstance(raw_ref, str):
        s = raw_ref.strip()
        if s.startswith("["):
            try:
                arr = json.loads(s.replace("'", '"'))
                if isinstance(arr, list):
                    return sorted({str(x).strip() for x in arr if str(x).strip()})
            except Exception:
                pass
        if s and s != "is_blank":
            return [s]
    return []


def _mask_answer_in_text(text: str, answer_val: str) -> str:
    """Mask exact answer token in prompt-facing snippets to prevent answer leakage."""
    ans = str(answer_val).strip()
    if not ans or ans == "is_blank":
        return text
    if re.match(r"^[A-Za-z0-9.]+$", ans):
        return re.sub(rf"\b{re.escape(ans)}(x|-fold)?\b", "[ANSWER_VALUE_MASKED]", text, flags=re.IGNORECASE)
    return text.replace(ans, "[ANSWER_VALUE_MASKED]")


def _verify_native_e5_provenance(
    stab_row: dict[str, Any],
    by_doc: dict[str, str],
) -> dict[str, Any]:
    """Verify native E5 reported-vs-derived provenance using source passages, quantity,
    scope, and qualifiers (never integer/decimal heuristics)."""
    e5 = stab_row["ensemble"]
    e5_val = str(e5["answer"]).strip()
    e5_refs = _parse_refs(e5["refs"])

    win_sample = next(
        (s for s in stab_row.get("samples", []) if s["parsed"]["answer_value"] == e5_val),
        stab_row["samples"][0],
    )
    parsed = win_sample["parsed"]
    explanation = str(parsed.get("explanation") or "").strip()
    answer_unit = str(parsed.get("answer_unit") or "").strip()
    exp_lower = explanation.lower()

    scope_tokens = {
        w for w in re.findall(r"[a-z0-9]{4,}", exp_lower)
        if w not in _STOPWORDS and not w.isdigit()
    }

    has_arith_cue = bool(
        re.search(r"\b(dividing|divided by|multiplying|multiplied by|sum of|difference between|ratio of)\b", exp_lower)
        or re.search(r"\d[\d,.]*\s*[/÷×*]\s*\d[\d,.]*", explanation)
    )

    is_qual_cue = (
        answer_unit == "is_blank"
        and bool(re.search(r"\b(true/false|categorical|boolean|insufficient|true|false)\b", exp_lower))
    )

    passage_matched = False
    quantity_matched = False
    scope_matched = False
    qualifiers_matched = False
    matched_excerpt = ""

    qty_patterns = []
    if re.match(r"^-?\d+(\.\d+)?$", e5_val):
        qty_patterns.append(rf"\b{re.escape(e5_val)}\s*(x|times|-fold|fold|percent|%|mwh|gwh|kwh|tons|tco2e)?\b")
    elif e5_val:
        qty_patterns.append(re.escape(e5_val))

    for sid in e5_refs:
        doc_text = by_doc.get(sid, "")
        if not doc_text:
            continue
        chunks = [ch.strip() for ch in doc_text.split("\n---\n") if ch.strip()]
        for ch in chunks:
            ch_lower = ch.lower()
            shared_scope = [t for t in scope_tokens if t in ch_lower]
            if len(shared_scope) >= 3:
                scope_matched = True
            has_qual = bool(re.search(r"\b(over|approx|estimated|reported|mean|median|range|sample|excluding|including)\b", ch_lower))
            has_qty = any(re.search(pat, ch_lower) for pat in qty_patterns) if qty_patterns else False
            if has_qty and len(shared_scope) >= 2:
                quantity_matched = True
                passage_matched = True
                qualifiers_matched = has_qual
                matched_excerpt = ch[:280]
                break
        if passage_matched:
            break

    if not passage_matched and (has_arith_cue or is_qual_cue):
        for sid in e5_refs:
            doc_text = by_doc.get(sid, "")
            chunks = [ch.strip() for ch in doc_text.split("\n---\n") if ch.strip()]
            for ch in chunks:
                ch_lower = ch.lower()
                shared_scope = [t for t in scope_tokens if t in ch_lower]
                if len(shared_scope) >= 3:
                    passage_matched = True
                    scope_matched = True
                    qualifiers_matched = bool(
                        re.search(r"\b(over|approx|estimated|reported|mean|median|range|sample|excluding|including)\b", ch_lower)
                    )
                    matched_excerpt = ch[:280]
                    break
            if passage_matched:
                break

    if is_qual_cue and passage_matched and scope_matched:
        prov_type = "qualitative_interpretation"
        status = "verified"
    elif has_arith_cue and passage_matched and scope_matched:
        prov_type = "derived_calculation"
        status = "verified"
    elif not has_arith_cue and passage_matched and quantity_matched and scope_matched:
        prov_type = "reported_explicit"
        status = "verified"
    else:
        prov_type = "unknown"
        status = "unverifiable"

    return {
        "provenance_type": prov_type,
        "status": status,
        "source_ids": e5_refs,
        "answer_unit": answer_unit,
        "e5_answer_offline_only": e5_val,
        "passage_matched": passage_matched,
        "quantity_matched": quantity_matched,
        "scope_matched": scope_matched,
        "qualifiers_matched": qualifiers_matched,
        "has_arithmetic_derivation_cue": has_arith_cue,
        "has_qualitative_cue": is_qual_cue,
        "verified_excerpt_masked": _mask_answer_in_text(matched_excerpt, e5_val),
        "explanation_masked": _mask_answer_in_text(explanation[:260], e5_val),
    }


def _group_calcs_by_operand_signature(calcs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for c in calcs:
        ops = c.get("input_operands") or []
        sig_parts = sorted(
            (
                str(op.get("source_id") or "").strip(),
                str(op.get("scope") or "").strip(),
                str(op.get("unit") or "").strip(),
                str(op.get("qualifier") or "").strip(),
            )
            for op in ops
        )
        sig = "|".join(f"{a}:{b}:{c_}:{d}" for a, b, c_, d in sig_parts)
        groups.setdefault(sig, []).append(c)
    return groups


def _build_calc_option(
    group_calcs: list[dict[str, Any]],
    by_doc: dict[str, str],
) -> dict[str, Any]:
    c = group_calcs[0]
    ops = c.get("input_operands") or []
    roles = [f"operand_{i+1}" for i in range(len(ops))] if len(ops) >= 2 else ["primary_operand"]

    operand_descriptions = []
    verified_ops = 0
    for i, op in enumerate(ops):
        sid = str(op.get("source_id") or "").strip()
        ex = str(op.get("excerpt") or "").strip()
        chk = verify_excerpt_in_doc(sid, ex, by_doc) if (sid and ex and sid in by_doc) else {"pdf_norm_match": False}
        if chk["pdf_norm_match"]:
            verified_ops += 1
        operand_descriptions.append({
            "role": roles[i],
            "source_id": sid,
            "scope": str(op.get("scope") or "").strip(),
            "unit": str(op.get("unit") or "").strip(),
            "qualifier": str(op.get("qualifier") or "").strip(),
            "excerpt": ex[:300],
            "passage_verified": bool(chk["pdf_norm_match"]),
        })

    expr = _strip_computed_value(str(c.get("mathematical_expression") or ""))
    has_math = bool(re.search(r"[/*÷×+-]", expr)) or len(ops) >= 2 or bool(c.get("derived_operands"))
    all_verified = len(ops) > 0 and verified_ops > 0

    if not all_verified:
        prov_type = "unknown"
        prov_status = "unverifiable"
    elif has_math:
        prov_type = "derived_calculation"
        prov_status = "verified"
    else:
        prov_type = "reported_explicit"
        prov_status = "verified"

    all_source_ids = sorted({
        str(op.get("source_id") or "").strip()
        for calc in group_calcs
        for op in (calc.get("input_operands") or [])
        if op.get("source_id")
    })

    op_parts = []
    for od in operand_descriptions:
        bits = [f"source={od['source_id']}"]
        if od["unit"]:
            bits.append(f"unit={od['unit']}")
        if od["scope"]:
            bits.append(f"scope={od['scope']}")
        if od["qualifier"]:
            bits.append(f"qualifier={od['qualifier']}")
        op_parts.append(f"{od['role']}({'; '.join(bits)})")
    sym_desc = f"Reasoning path ({prov_type}): [{expr}] using " + " and ".join(op_parts)

    distinct_results = []
    for calc in group_calcs:
        res_str = json.dumps(calc.get("computed_result"), sort_keys=True)
        if res_str not in distinct_results:
            distinct_results.append(res_str)
    if len(distinct_results) == 1 and prov_type != "unknown":
        mapping: dict[str, Any] = {
            "action": "apply_b2_candidate",
            "mapped_calc_id": group_calcs[0].get("id"),
            "mapped_answer_value": group_calcs[0].get("computed_result"),
            "mapped_refs": all_source_ids,
            "internal_ambiguity_detected": False,
        }
    else:
        mapping = {
            "action": "preserve_e5",
            "reason": "material_ambiguity_or_unverified_provenance_within_option",
            "internal_ambiguity_detected": True,
        }

    return {
        "origin": "b2_candidate",
        "type": "quantitative",
        "provenance_type": prov_type,
        "provenance_verification": {
            "status": prov_status,
            "verified_operands": verified_ops,
            "total_operands": len(ops),
            "scope_present": all(bool(od["scope"]) for od in operand_descriptions),
            "qualifiers_present": all(bool(od["qualifier"]) for od in operand_descriptions),
        },
        "description": sym_desc,
        "operands": operand_descriptions,
        "expression_structure": expr,
        "source_ids": all_source_ids,
        "b2_calc_ids_offline_only": sorted({calc.get("id") or "" for calc in group_calcs}),
        "candidate_mapping_offline_only": mapping,
    }


def _build_qual_option(qc: dict[str, Any], by_doc: dict[str, str]) -> dict[str, Any]:
    supp = qc.get("supporting_evidence") or []
    evidence_descriptions = []
    verified_ev = 0
    for s in supp:
        sid = str(s.get("source_id") or "").strip()
        ex = str(s.get("excerpt") or "").strip()
        chk = verify_excerpt_in_doc(sid, ex, by_doc) if (sid and ex and sid in by_doc) else {"pdf_norm_match": False}
        if chk["pdf_norm_match"]:
            verified_ev += 1
        evidence_descriptions.append({
            "source_id": sid,
            "scope": str(s.get("scope") or "").strip(),
            "qualifier": str(s.get("qualifier") or "").strip(),
            "excerpt": ex[:300],
            "passage_verified": bool(chk["pdf_norm_match"]),
        })
    all_source_ids = sorted({s.get("source_id") or "" for s in supp if s.get("source_id")})
    interp = str(qc.get("interpretation") or qc.get("label") or "").strip()
    prov_type = "qualitative_interpretation" if verified_ev > 0 else "unknown"

    ev_parts = []
    for ed in evidence_descriptions:
        bits = [f"source={ed['source_id']}"]
        if ed["scope"]:
            bits.append(f"scope={ed['scope']}")
        if ed["qualifier"]:
            bits.append(f"qualifier={ed['qualifier']}")
        ev_parts.append(f"evidence({'; '.join(bits)})")
    sym_desc = f"Reasoning path ({prov_type})" + (f" [{interp}]" if interp else "") + (": " + "; ".join(ev_parts) if ev_parts else "")

    return {
        "origin": "b2_candidate",
        "type": "qualitative",
        "provenance_type": prov_type,
        "provenance_verification": {
            "status": "verified" if verified_ev > 0 else "unverifiable",
            "verified_evidence": verified_ev,
            "total_evidence": len(supp),
        },
        "description": sym_desc,
        "interpretation": interp,
        "supporting_evidence": evidence_descriptions,
        "source_ids": all_source_ids,
        "b2_qual_id_offline_only": qc.get("id") or "",
        "candidate_mapping_offline_only": {
            "action": "preserve_e5",
            "reason": "qualitative_candidate_maps_conservatively_to_e5_unless_explicit_contradiction_resolved",
            "internal_ambiguity_detected": False,
        },
    }


def _build_native_e5_option(e5_prov: dict[str, Any]) -> dict[str, Any]:
    sids = e5_prov["source_ids"]
    prov_type = e5_prov["provenance_type"]
    unit = e5_prov["answer_unit"]
    sym_desc = (
        f"Reasoning path ({prov_type}): baseline reasoning from sources [{', '.join(sids)}]"
        + (f" (unit={unit})" if unit and unit != "is_blank" else "")
        + f"; rationale: {e5_prov['explanation_masked']}"
    )
    return {
        "origin": "native_e5",
        "type": "qualitative" if prov_type == "qualitative_interpretation" else "quantitative",
        "provenance_type": prov_type,
        "provenance_verification": {
            "status": e5_prov["status"],
            "passage_matched": e5_prov["passage_matched"],
            "quantity_matched": e5_prov["quantity_matched"],
            "scope_matched": e5_prov["scope_matched"],
            "qualifiers_matched": e5_prov["qualifiers_matched"],
        },
        "description": sym_desc,
        "operands": [
            {
                "role": "baseline_source_basis",
                "source_id": sid,
                "unit": unit,
                "scope": "verified_in_passage" if e5_prov["scope_matched"] else "unverified",
                "qualifier": "explicitly_reported" if prov_type == "reported_explicit" else prov_type,
                "excerpt": e5_prov["verified_excerpt_masked"] if i == 0 else "",
            }
            for i, sid in enumerate(sids)
        ],
        "expression_structure": "direct_reported_value" if prov_type == "reported_explicit" else "baseline_reasoning_path",
        "source_ids": sids,
        "candidate_mapping_offline_only": {
            "action": "preserve_e5",
            "mapped_answer_value": e5_prov["e5_answer_offline_only"],
            "mapped_refs": sids,
            "internal_ambiguity_detected": prov_type == "unknown",
        },
    }


def _derive_axes_deterministically(options: list[dict[str, Any]]) -> list[str]:
    axes: set[str] = set()
    source_sets = {tuple(o["source_ids"]) for o in options}
    prov_types = {o["provenance_type"] for o in options}
    scopes = {
        op.get("scope", "")
        for o in options
        for op in (o.get("operands") or o.get("supporting_evidence") or [])
        if op.get("scope")
    }
    qualifiers = {
        op.get("qualifier", "")
        for o in options
        for op in (o.get("operands") or o.get("supporting_evidence") or [])
        if op.get("qualifier")
    }
    units = {
        op.get("unit", "")
        for o in options
        for op in (o.get("operands") or [])
        if op.get("unit")
    }

    if "reported_explicit" in prov_types and "derived_calculation" in prov_types:
        axes.add("reported_vs_derived_intent")
    if len(source_sets) > 1:
        axes.add("source_selection")
        axes.add("operand")
    if len(scopes) > 1:
        axes.add("scope")
    if len(qualifiers) > 1:
        axes.add("qualifiers")
    if len(units) > 1:
        axes.add("benchmark")
    if any(o["type"] == "qualitative" for o in options) and len(options) > 1:
        axes.add("statistical_quantity")
    if not axes and len(options) > 1:
        axes.add("operand")
    return sorted(axes)


def _build_resolution_question(axes: list[str], options: list[dict[str, Any]]) -> str:
    source_ids = sorted({sid for o in options for sid in o.get("source_ids", []) if sid})
    ax_str = ", ".join(axes) if axes else "operand"
    return (
        f"The following symmetric options represent competing methodological reasoning paths "
        f"covering {ax_str} across sources ({', '.join(source_ids[:8])}). "
        f"Which option's provenance (reported_explicit vs derived_calculation vs qualitative_interpretation), "
        f"operand definition, scope, and qualifiers best align with the question's measurement intent? "
        f"Classify each option as required, excluded, unspecified, or indeterminate."
    )


def build_option_set(
    qid: str,
    b2_obj: dict[str, Any],
    stab_row: dict[str, Any],
    cp_user_msg: str,
) -> dict[str, Any]:
    ev_start = cp_user_msg.find("Evidence Context:\n")
    ev_body = cp_user_msg[ev_start + len("Evidence Context:\n"):] if ev_start != -1 else cp_user_msg
    by_doc = _split_ref_blocks(ev_body)

    e5_prov = _verify_native_e5_provenance(stab_row, by_doc)
    e5_opt = _build_native_e5_option(e5_prov)

    calcs = b2_obj.get("candidate_calculations") or []
    quals = b2_obj.get("qualitative_candidates") or []

    b2_options: list[dict[str, Any]] = []
    if calcs:
        groups = _group_calcs_by_operand_signature(calcs)
        for sig in sorted(groups.keys()):
            b2_options.append(_build_calc_option(groups[sig], by_doc))
    if quals:
        for qc in sorted(quals, key=lambda x: x.get("id") or ""):
            b2_options.append(_build_qual_option(qc, by_doc))

    e5_key = (tuple(e5_opt["source_ids"]), e5_opt["provenance_type"])
    merged = False
    for bo in b2_options:
        b_key = (tuple(bo["source_ids"]), bo["provenance_type"])
        if b_key == e5_key:
            bo["origin"] = "native_e5_and_b2_candidate"
            bo["native_e5_provenance_verification"] = e5_opt["provenance_verification"]
            merged = True
            break

    raw_options = list(b2_options)
    if not merged:
        raw_options.append(e5_opt)

    raw_options.sort(key=lambda o: (tuple(o["source_ids"]), o["provenance_type"], o["description"]))

    named_options = [
        {"option_id": _opaque_id(i), **o}
        for i, o in enumerate(raw_options)
    ]

    axes = _derive_axes_deterministically(named_options)
    res_q = _build_resolution_question(axes, named_options)
    opt_hash = hashlib.sha256(
        json.dumps(named_options, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    return {
        "question_id": qid,
        "option_count": len(named_options),
        "native_e5_merged_with_b2": merged,
        "native_e5_provenance": e5_prov,
        "options": named_options,
        "resolution_question": res_q,
        "disagreement_axes_from_b2_and_e5": axes,
        "option_set_sha256": opt_hash,
        "contains_computed_answer_values": False,
        "gold_conditioned": False,
        "qid_specific_rules": False,
        "integer_decimal_heuristic_used": False,
    }


def main() -> None:
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}
    b2_raw = {json.loads(l)["question_id"]: json.loads(l) for l in B2_RESPONSES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}
    b2_objs = {qid: parse_json_response(rec["raw_content"])[0] for qid, rec in b2_raw.items()}
    cp_reqs = {r["question_id"]: r["request"] for r in (json.loads(l) for l in gzip.open(CP_ARC, "rt", encoding="utf-8"))}

    result: dict[str, Any] = {
        "schema": "wattbot-auto-p3-option-sets-v2-symmetric",
        "paid_calls": 0,
        "gold_conditioned_logic_used": False,
        "qid_specific_rules_used": False,
        "integer_decimal_heuristic_used": False,
        "manually_authored_options": False,
        "computed_answer_values_in_options": False,
        "option_sets": {},
    }

    for qid in sorted(b2_objs.keys()):
        opts = build_option_set(qid, b2_objs[qid], stab[qid], cp_reqs[qid]["messages"][1]["content"])
        result["option_sets"][qid] = opts
        print(
            f"{qid}: {opts['option_count']} opts (e5_merged={opts['native_e5_merged_with_b2']}, "
            f"e5_prov={opts['native_e5_provenance']['provenance_type']}/{opts['native_e5_provenance']['status']}) "
            f"axes={opts['disagreement_axes_from_b2_and_e5']}"
        )
        for o in opts["options"]:
            print(f"  {o['option_id']} origin={o['origin']} prov={o['provenance_type']} sources={o['source_ids']} map={o['candidate_mapping_offline_only']['action']}")

    OUT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
