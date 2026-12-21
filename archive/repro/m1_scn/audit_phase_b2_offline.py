"""Separate offline audit for Phase B2 saved responses (0 paid calls, preserves original evaluation).

Audits:
1. q009: General equation parser (LHS = RHS, ranges, unit-annotated derived expressions),
   unit compatibility vs gold, and corrected 3-way classification.
2. q029: Semantic scope compatibility beyond excerpt string presence.
3. q004: Reported-versus-derived operand provenance & rounding vs Score.py tolerance.
4. q086: Replay of wattbot.submission.serialization.serialize_answer for booleans + semantic support.
5. Three-level candidate coverage: scorer-correct, arithmetic-valid, fully source/scope-supported.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import Score as sc  # noqa: E402
from repro.m1_scn.evaluate_phase_b2 import (  # noqa: E402
    UnsupportedExpressionError,
    _decimal_close,
    _split_ref_blocks,
    eval_decimal_expr,
    parse_json_response,
    verify_excerpt_in_doc,
)
from wattbot.submission.serialization import serialize_answer  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"

_UNIT_TOKEN_RE = re.compile(
    r"\b(?:MWh|GWh|kWh/MWh|kWh/GWh|kWh/household-year|kWh|households|household-years|metric tons CO2e|tCO2e)\b",
    re.IGNORECASE,
)


def _strip_known_units(expr: str) -> str:
    """Strip known physical unit tokens from derived expressions without stripping unknown identifiers."""
    return re.sub(r"\s+", " ", _UNIT_TOKEN_RE.sub("", expr)).strip()


def verify_general_equation(expr: Any, comp_res: Any, *, allow_known_unit_tokens: bool = False) -> dict[str, Any]:
    """Evaluate general equations ('LHS = RHS'), ranges ('lo to hi'), and plain arithmetic in exact Decimal."""
    if not expr or comp_res is None:
        return {"status": "missing", "arith_ok": False, "decimal_eval": None, "error": None}

    raw = str(expr).strip()
    work = _strip_known_units(raw) if allow_known_unit_tokens else raw

    try:
        # 1) Range expression: "expr_lo to expr_hi" (or comma-separated pair)
        if isinstance(comp_res, list) and len(comp_res) == 2:
            if re.search(r"\bto\b", work, re.IGNORECASE):
                parts = [p.strip() for p in re.split(r"\bto\b", work, maxsplit=1, flags=re.IGNORECASE)]
            elif "," in work and not re.match(r"^[\d,.\s+\-*/()]+$", work):
                parts = [p.strip() for p in work.strip("[]() ").split(",")]
            else:
                parts = [p.strip() for p in work.strip("[]() ").split(",")] if "," in work else [work]

            if len(parts) == 2:
                d_lo = eval_decimal_expr(parts[0])
                d_hi = eval_decimal_expr(parts[1])
                lo_s, hi_s = Decimal(str(comp_res[0])), Decimal(str(comp_res[1]))
                ok = _decimal_close(d_lo, lo_s) and _decimal_close(d_hi, hi_s)
                return {
                    "status": "valid" if ok else "incorrect_arithmetic",
                    "arith_ok": ok,
                    "decimal_eval": f"[{d_lo},{d_hi}]",
                    "error": None if ok else f"Expected [{d_lo},{d_hi}] vs stated {comp_res}",
                }

        # 2) Equation form: "LHS = RHS"
        if "=" in work:
            lhs, rhs = [p.strip() for p in work.split("=", maxsplit=1)]
            d_lhs = eval_decimal_expr(lhs)
            d_rhs = eval_decimal_expr(rhs)
            stated = Decimal(str(comp_res))
            lhs_matches_rhs = _decimal_close(d_lhs, d_rhs)
            rhs_matches_stated = _decimal_close(d_rhs, stated)
            lhs_matches_stated = _decimal_close(d_lhs, stated)
            ok = lhs_matches_rhs and rhs_matches_stated and lhs_matches_stated
            return {
                "status": "valid" if ok else "incorrect_arithmetic",
                "arith_ok": ok,
                "decimal_eval": str(d_lhs),
                "error": None if ok else f"Equation mismatch: LHS={d_lhs}, RHS={d_rhs}, stated={stated}",
            }

        # 3) Standard arithmetic expression
        dv = eval_decimal_expr(work)
        stated = Decimal(str(comp_res))
        ok = _decimal_close(dv, stated)
        return {
            "status": "valid" if ok else "incorrect_arithmetic",
            "arith_ok": ok,
            "decimal_eval": str(dv),
            "error": None if ok else f"Expected {dv} vs stated {stated}",
        }
    except UnsupportedExpressionError as exc:
        return {"status": "unsupported_expression", "arith_ok": False, "decimal_eval": None, "error": str(exc)}
    except (ZeroDivisionError, ArithmeticError, ValueError, TypeError) as exc:
        return {"status": "incorrect_arithmetic", "arith_ok": False, "decimal_eval": None, "error": str(exc)}


def audit_q009(resp_obj: dict[str, Any], req_msg: str, gold_row: dict[str, Any]) -> dict[str, Any]:
    by_doc = _split_ref_blocks(req_msg)
    gold_unit = str(gold_row.get("answer_unit") or "")
    gold_canon_unit = sc.canon_unit(gold_unit)

    calc_audits = []
    any_scorer_correct = False
    any_arith_valid = False
    any_source_and_scope_supported = False

    for c in resp_obj.get("candidate_calculations") or []:
        operands = c.get("input_operands") or []
        derived = c.get("derived_operands") or []
        derived_checks = [verify_general_equation(d.get("expression"), d.get("value"), allow_known_unit_tokens=True) for d in derived]
        derived_ok = all(chk["arith_ok"] for chk in derived_checks)
        expr_chk = verify_general_equation(c.get("mathematical_expression"), c.get("computed_result"))
        arith_valid = derived_ok and expr_chk["arith_ok"]

        op_checks = [verify_excerpt_in_doc(op.get("source_id"), op.get("excerpt"), by_doc) for op in operands]
        all_grounded = bool(operands) and all(chk["pdf_norm_match"] for chk in op_checks)

        cand_unit = str(c.get("answer_unit") or "")
        cand_canon_unit = sc.canon_unit(cand_unit)
        strict_unit_match = cand_canon_unit == gold_canon_unit
        semantic_unit_compatible = (
            strict_unit_match
            or (cand_unit.lower().strip() == "u.s. household-years" and gold_unit.lower().strip() == "household-years")
        )

        comp_res = c.get("computed_result")
        pred_val_str = f"[{comp_res[0]},{comp_res[1]}]" if isinstance(comp_res, list) else str(comp_res)
        cited_refs = sorted({op.get("source_id") for op in operands if op.get("source_id") in by_doc})
        bits = sc.row_bits(gold_row, {"answer_value": pred_val_str, "answer_unit": gold_unit, "ref_id": json.dumps(cited_refs)})
        _, _, f1 = sc.ref_prf(gold_row["ref_id"], json.dumps(cited_refs))
        val_ok = bool(bits["val"])

        # Scope check: GPT-3 training energy / U.S. residential household annual electricity
        scope_compatible = semantic_unit_compatible and ("gpt-3" in str(c.get("interpretation_label", "")).lower()) and (
            "household" in str(c.get("interpretation_label", "")).lower()
        )
        fully_supported = val_ok and arith_valid and all_grounded and scope_compatible

        any_scorer_correct = any_scorer_correct or val_ok
        any_arith_valid = any_arith_valid or arith_valid
        any_source_and_scope_supported = any_source_and_scope_supported or fully_supported

        calc_audits.append({
            "id": c.get("id"),
            "general_equation_status": expr_chk["status"],
            "general_decimal_eval": expr_chk["decimal_eval"],
            "derived_all_valid": derived_ok,
            "arithmetic_valid": arith_valid,
            "all_operands_grounded": all_grounded,
            "candidate_unit": cand_unit,
            "gold_unit": gold_unit,
            "strict_score_py_canon_unit_match": strict_unit_match,
            "semantic_unit_compatible": semantic_unit_compatible,
            "scorer_val_correct": val_ok,
            "scorer_citation_f1": round(float(f1), 4),
            "fully_source_and_scope_supported": fully_supported,
        })

    corrected_classification = (
        "At least one scorer-correct, source-supported candidate generated."
        if any_source_and_scope_supported
        else (
            "Complete calculations generated, but no scorer-correct candidate."
            if calc_audits
            else "Required operands recovered, but no complete calculation."
        )
    )
    return {
        "question_id": "q009",
        "original_classification_bug": "Original evaluate_phase_b2 reported Complete calculations without scorer-correct even though scorer_val_correct=True, because strict ast.parse rejected '= 119.3' and unit tokens in derived expressions.",
        "corrected_classification": corrected_classification,
        "coverage_levels": {
            "scorer_correct": any_scorer_correct,
            "arithmetic_valid": any_arith_valid,
            "fully_source_and_scope_supported": any_source_and_scope_supported,
        },
        "candidates": calc_audits,
    }


def audit_q029(resp_obj: dict[str, Any], req_msg: str, gold_row: dict[str, Any]) -> dict[str, Any]:
    by_doc = _split_ref_blocks(req_msg)
    cand_audits = []
    any_scorer = False
    any_arith = False
    any_full = False

    for c in resp_obj.get("candidate_calculations") or []:
        operands = c.get("input_operands") or []
        op_checks = [verify_excerpt_in_doc(op.get("source_id"), op.get("excerpt"), by_doc) for op in operands]
        all_grounded = bool(operands) and all(chk["pdf_norm_match"] for chk in op_checks)
        expr_chk = verify_general_equation(c.get("mathematical_expression"), c.get("computed_result"))

        num_op = operands[0] if len(operands) >= 1 else {}
        den_op = operands[1] if len(operands) >= 2 else {}
        num_scope = str(num_op.get("scope") or "").lower()
        den_scope = str(den_op.get("scope") or "").lower()

        # Semantic scope check:
        # Question asks for U.S. electricity generation water intensity (off-site) / AWS WUE (on-site).
        numerator_is_us_elec_generation = "u.s. electricity generation" in num_scope
        denominator_is_aws_wue = "aws" in den_scope and str(den_op.get("source_id")) == "amazon2023"
        scope_notes = str(c.get("scope_compatibility_notes") or "")
        # AWS reports global WUE (not U.S.-only); that limitation is inherent to the question's own premise ("the water-use effectiveness Amazon reports for AWS data centers").
        inherent_premise_caveat_documented = "global" in scope_notes.lower()
        semantically_scope_compatible = numerator_is_us_elec_generation and denominator_is_aws_wue and inherent_premise_caveat_documented

        cited_refs = sorted({op.get("source_id") for op in operands if op.get("source_id") in by_doc})
        bits = sc.row_bits(gold_row, {"answer_value": str(c.get("computed_result")), "answer_unit": str(c.get("answer_unit") or ""), "ref_id": json.dumps(cited_refs)})
        val_ok = bool(bits["val"])
        fully_supported = val_ok and expr_chk["arith_ok"] and all_grounded and semantically_scope_compatible

        any_scorer = any_scorer or val_ok
        any_arith = any_arith or expr_chk["arith_ok"]
        any_full = any_full or fully_supported

        cand_audits.append({
            "id": c.get("id"),
            "arithmetic_valid": expr_chk["arith_ok"],
            "all_operands_grounded": all_grounded,
            "numerator_scope": num_op.get("scope"),
            "denominator_scope": den_op.get("scope"),
            "numerator_is_us_electricity_generation": numerator_is_us_elec_generation,
            "denominator_is_aws_wue": denominator_is_aws_wue,
            "inherent_global_aws_wue_caveat_documented": inherent_premise_caveat_documented,
            "semantically_scope_compatible": semantically_scope_compatible,
            "scorer_val_correct": val_ok,
            "fully_source_and_scope_supported": fully_supported,
        })

    return {
        "question_id": "q029",
        "coverage_levels": {
            "scorer_correct": any_scorer,
            "arithmetic_valid": any_arith,
            "fully_source_and_scope_supported": any_full,
        },
        "candidates": cand_audits,
    }


def audit_q004(resp_obj: dict[str, Any], req_msg: str, gold_row: dict[str, Any]) -> dict[str, Any]:
    by_doc = _split_ref_blocks(req_msg)
    cand_audits = []
    any_scorer = False
    any_arith = False
    any_full = False

    for c in resp_obj.get("candidate_calculations") or []:
        operands = c.get("input_operands") or []
        derived = c.get("derived_operands") or []
        op_checks = [verify_excerpt_in_doc(op.get("source_id"), op.get("excerpt"), by_doc) for op in operands]
        all_grounded = bool(operands) and all(chk["pdf_norm_match"] for chk in op_checks)
        expr_chk = verify_general_equation(c.get("mathematical_expression"), c.get("computed_result"))

        is_derived_numerator = bool(derived) or ("sum" in str(c.get("id", "")).lower())
        uses_reported_11390 = any(str(op.get("value")) in ("11390", "11,390") for op in operands)
        uses_reported_284_basis = any(str(op.get("value")) == "284" for op in operands)
        uses_corrected_3_2 = any(str(op.get("value")) == "3.2" for op in operands)

        cited_refs = sorted({op.get("source_id") for op in operands if op.get("source_id") in by_doc})
        bits = sc.row_bits(gold_row, {"answer_value": str(c.get("computed_result")), "answer_unit": str(c.get("answer_unit") or ""), "ref_id": json.dumps(cited_refs)})
        val_ok = bool(bits["val"])

        # Diagnostic check: rounded integer 40 vs unrounded 40.1056338...
        rounded_val = str(round(float(c.get("computed_result")))) if c.get("computed_result") is not None else "is_blank"
        rounded_bits = sc.row_bits(gold_row, {"answer_value": rounded_val, "answer_unit": str(c.get("answer_unit") or ""), "ref_id": json.dumps(cited_refs)})

        scope_compatible = uses_reported_284_basis and not uses_corrected_3_2
        fully_supported = val_ok and expr_chk["arith_ok"] and all_grounded and scope_compatible

        any_scorer = any_scorer or val_ok
        any_arith = any_arith or expr_chk["arith_ok"]
        any_full = any_full or fully_supported

        cand_audits.append({
            "id": c.get("id"),
            "provenance_mode": "derived_numerator_sum_plus_reported_denominator" if is_derived_numerator else "both_reported",
            "uses_reported_11390": uses_reported_11390,
            "uses_reported_284_basis": uses_reported_284_basis,
            "uses_corrected_3_2_overestimate_mismatch": uses_corrected_3_2,
            "arithmetic_valid": expr_chk["arith_ok"],
            "all_operands_grounded": all_grounded,
            "semantically_scope_compatible": scope_compatible,
            "raw_computed_result": c.get("computed_result"),
            "scorer_val_correct_raw": val_ok,
            "diagnostic_rounded_int_would_pass_scorer": bool(rounded_bits["val"]),
            "fully_source_and_scope_supported": fully_supported,
        })

    return {
        "question_id": "q004",
        "coverage_levels": {
            "scorer_correct": any_scorer,
            "arithmetic_valid": any_arith,
            "fully_source_and_scope_supported": any_full,
        },
        "candidates": cand_audits,
    }


def audit_q086(resp_obj: dict[str, Any], req_msg: str, gold_row: dict[str, Any]) -> dict[str, Any]:
    by_doc = _split_ref_blocks(req_msg)
    q_ns = SimpleNamespace(question=str(gold_row.get("question") or ""), answer_unit=str(gold_row.get("answer_unit") or "is_blank"))

    qual_audits = []
    any_raw_scorer = False
    any_serialized_scorer = False
    any_full_after_serialization = False

    for qc in resp_obj.get("qualitative_candidates") or []:
        supp = qc.get("supporting_evidence") or []
        ev_checks = [verify_excerpt_in_doc(s.get("source_id"), s.get("excerpt"), by_doc) for s in supp]
        all_grounded = bool(supp) and all(chk["pdf_norm_match"] for chk in ev_checks)
        cited_refs = sorted({s.get("source_id") for s in supp if s.get("source_id") in by_doc})

        raw_claim = str(qc.get("claim_value") or "is_blank")
        raw_bits = sc.row_bits(gold_row, {"answer_value": raw_claim, "answer_unit": gold_row["answer_unit"], "ref_id": json.dumps(cited_refs)})
        _, _, f1 = sc.ref_prf(gold_row["ref_id"], json.dumps(cited_refs))
        raw_score = round(0.75 * float(raw_bits["val"]) + 0.20 * float(f1) + 0.05 * float(raw_bits["na"]), 4)

        # Replay existing lossless boolean serialization from wattbot.submission.serialization
        replayed = serialize_answer(
            q_ns,
            {
                "answer_type": "boolean",
                "submission": {
                    "id": "q086",
                    "answer_value": raw_claim,
                    "answer_unit": gold_row["answer_unit"],
                    "ref_id": json.dumps(cited_refs),
                },
                "facts": [{"original_quote": s.get("excerpt") or ""} for s in supp],
            },
        )
        ser_val = replayed["submission"]["answer_value"]
        ser_bits = sc.row_bits(gold_row, {"answer_value": ser_val, "answer_unit": gold_row["answer_unit"], "ref_id": json.dumps(cited_refs)})
        ser_score = round(0.75 * float(ser_bits["val"]) + 0.20 * float(f1) + 0.05 * float(ser_bits["na"]), 4)

        # Semantic support evaluated separately from serialization:
        # Does the candidate directly resolve the True/False proposition with grounded power-range evidence?
        is_direct_boolean_verdict = raw_claim.strip().casefold() in {"true", "false"}
        semantically_supported_verdict = all_grounded and is_direct_boolean_verdict and ("0.04 mw" in str(qc.get("reasoning_basis", "")).lower())

        raw_ok = bool(raw_bits["val"])
        ser_ok = bool(ser_bits["val"])
        any_raw_scorer = any_raw_scorer or raw_ok
        any_serialized_scorer = any_serialized_scorer or ser_ok
        any_full_after_serialization = any_full_after_serialization or (ser_ok and all_grounded and semantically_supported_verdict)

        qual_audits.append({
            "id": qc.get("id"),
            "raw_claim_value": raw_claim,
            "serialized_value_via_serialize_answer": ser_val,
            "serialization_applied": ser_val != raw_claim,
            "all_evidence_grounded": all_grounded,
            "semantically_supported_direct_verdict": semantically_supported_verdict,
            "raw_scorer_val_correct": raw_ok,
            "serialized_scorer_val_correct": ser_ok,
            "scorer_citation_f1": round(float(f1), 4),
            "raw_official_score": raw_score,
            "serialized_official_score": ser_score,
        })

    return {
        "question_id": "q086",
        "coverage_levels_raw": {
            "scorer_correct": any_raw_scorer,
            "arithmetic_valid": None,
            "fully_source_and_scope_supported": False,
        },
        "coverage_levels_with_existing_boolean_serialization_replay": {
            "scorer_correct": any_serialized_scorer,
            "arithmetic_valid": None,
            "fully_source_and_scope_supported": any_full_after_serialization,
        },
        "candidates": qual_audits,
    }


def main() -> None:
    manifest = json.loads((P / "PHASE_B2_MANIFEST.json").read_text(encoding="utf-8"))
    arc_path = ROOT / manifest["request_archive_path"]
    assert hashlib.sha256(arc_path.read_bytes()).hexdigest() == manifest["request_archive_sha256"]

    reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(arc_path, "rt", encoding="utf-8"))}
    resps = {json.loads(l)["question_id"]: json.loads(l) for l in (P / "PHASE_B2_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))

    parsed = {}
    for row in manifest["requests"]:
        qid = row["question_id"]
        rr = resps[qid]
        assert (rr.get("request_sha256") or rr.get("canonical_sha256")) == row["canonical_sha256"]
        assert rr["wire_sha256"] == row["wire_sha256"]
        obj, _ = parse_json_response(rr["raw_content"])
        parsed[qid] = obj

    audit = {
        "schema": "wattbot-phase-b2-offline-audit-v1",
        "paid_calls": 0,
        "original_evaluation_preserved": str((P / "PHASE_B2_EVALUATION_RESULTS.json").relative_to(ROOT)),
        "audits": {
            "q009": audit_q009(parsed["q009"], reqs["q009"]["request"]["messages"][1]["content"], gold["q009"]),
            "q029": audit_q029(parsed["q029"], reqs["q029"]["request"]["messages"][1]["content"], gold["q029"]),
            "q004": audit_q004(parsed["q004"], reqs["q004"]["request"]["messages"][1]["content"], gold["q004"]),
            "q086": audit_q086(parsed["q086"], reqs["q086"]["request"]["messages"][1]["content"], gold["q086"]),
        },
    }
    out_path = P / "PHASE_B2_OFFLINE_AUDIT.json"
    out_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
