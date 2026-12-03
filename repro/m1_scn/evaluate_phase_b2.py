"""Offline Phase B2 Evaluator: Decimal arithmetic, source grounding vs scope compatibility, Score.py, & target classification.

Enforces freeze-before-gold ordering: verifies candidate archive hashes BEFORE reading gold_exposed_60.json.
Never modifies CP, never performs runtime selection, and makes 0 paid calls.
"""
from __future__ import annotations

import ast
import gzip
import hashlib
import json
import operator
import re
import sys
import unicodedata
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import Score as sc  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class UnsupportedExpressionError(ValueError):
    """Raised when a candidate expression uses syntax/nodes outside supported Decimal arithmetic."""


def parse_json_response(raw_content: str) -> tuple[dict[str, Any], bool]:
    """Parse JSON from raw model output, stripping markdown fences only in memory."""
    text = raw_content.strip()
    if not text.startswith("```"):
        try:
            return json.loads(text), False
        except json.JSONDecodeError:
            pass
    m = re.match(r"^```(?:json|JSON)?\s*\n([\s\S]*?)\n```\s*$", text)
    if m:
        return json.loads(m.group(1).strip()), True
    # Fallback: strip outer fence lines if trailing newline differs
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            return json.loads("\n".join(lines[1:-1]).strip()), True
    return json.loads(text), False


def eval_decimal_expr(expr: str) -> Decimal:
    """Safely evaluate basic arithmetic expression in exact Decimal (no eval)."""
    cleaned = str(expr).strip().replace(",", "").replace("×", "*").replace("−", "-").replace("–", "-")
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise UnsupportedExpressionError(f"SyntaxError in expression: {exc.msg}") from exc

    def _ev(node: ast.AST) -> Decimal:
        if isinstance(node, ast.Expression):
            return _ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return Decimal(str(node.value))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_ev(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left, right = _ev(node.left), _ev(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ZeroDivisionError("division by zero in candidate expression")
            return _BIN_OPS[type(node.op)](left, right)
        raise UnsupportedExpressionError(f"Unsupported AST node in Decimal expression: {type(node).__name__}")

    return _ev(tree)


def verify_decimal_calculation(expr: Any, comp_res: Any) -> dict[str, Any]:
    """Distinguish valid arithmetic, incorrect arithmetic, unsupported expressions, and missing fields."""
    if not expr or comp_res is None:
        return {
            "status": "missing",
            "arith_ok": False,
            "unsupported": False,
            "incorrect_arithmetic": False,
            "decimal_eval": None,
            "error": None,
        }
    try:
        if isinstance(comp_res, list) and len(comp_res) == 2 and isinstance(expr, str) and "," in expr:
            parts = [p.strip() for p in expr.strip("[]() ").split(",")]
            if len(parts) != 2:
                raise UnsupportedExpressionError("Expected two comma-separated expressions for [low, high]")
            d_lo, d_hi = eval_decimal_expr(parts[0]), eval_decimal_expr(parts[1])
            ok = _decimal_close(d_lo, Decimal(str(comp_res[0]))) and _decimal_close(d_hi, Decimal(str(comp_res[1])))
            return {
                "status": "valid" if ok else "incorrect_arithmetic",
                "arith_ok": ok,
                "unsupported": False,
                "incorrect_arithmetic": not ok,
                "decimal_eval": f"[{d_lo},{d_hi}]",
                "error": None if ok else f"Expected [{d_lo},{d_hi}] vs stated {comp_res}",
            }
        dv = eval_decimal_expr(str(expr))
        if isinstance(comp_res, list) and len(comp_res) == 2:
            lo, hi = Decimal(str(comp_res[0])), Decimal(str(comp_res[1]))
            ok = lo <= dv <= hi or _decimal_close(dv, lo) or _decimal_close(dv, hi)
            return {
                "status": "valid" if ok else "incorrect_arithmetic",
                "arith_ok": ok,
                "unsupported": False,
                "incorrect_arithmetic": not ok,
                "decimal_eval": str(dv),
                "error": None if ok else f"Expected {dv} within [{lo},{hi}]",
            }
        stated = Decimal(str(comp_res))
        ok = _decimal_close(dv, stated)
        return {
            "status": "valid" if ok else "incorrect_arithmetic",
            "arith_ok": ok,
            "unsupported": False,
            "incorrect_arithmetic": not ok,
            "decimal_eval": str(dv),
            "error": None if ok else f"Expected {dv} vs stated {stated}",
        }
    except UnsupportedExpressionError as exc:
        return {
            "status": "unsupported_expression",
            "arith_ok": False,
            "unsupported": True,
            "incorrect_arithmetic": False,
            "decimal_eval": None,
            "error": str(exc),
        }
    except (ZeroDivisionError, ArithmeticError, ValueError, TypeError) as exc:
        return {
            "status": "incorrect_arithmetic",
            "arith_ok": False,
            "unsupported": False,
            "incorrect_arithmetic": True,
            "decimal_eval": None,
            "error": str(exc),
        }


def _norm_pdf(s: str | None) -> str:
    t = unicodedata.normalize("NFKC", s or "")
    t = t.replace("\u00ad", "").replace("×", "x").replace("−", "-").replace("–", "-")
    t = re.sub(r"-\s*\n\s*", "", t)
    t = re.sub(r"(\d+\.\d+)\s+(\d+)", r"\1\2", t)
    t = re.sub(r",(\d+)\s", ", ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def _split_ref_blocks(user_msg: str) -> dict[str, str]:
    by_doc: dict[str, str] = {}
    matches = list(re.finditer(r"\[ref_id=([A-Za-z0-9_.-]+)\]", user_msg))
    for i, m in enumerate(matches):
        doc = m.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(user_msg)
        by_doc.setdefault(doc, "")
        by_doc[doc] += " " + user_msg[m.end() : end]
    return by_doc


def verify_excerpt_in_doc(source_id: str | None, excerpt: str | None, by_doc: dict[str, str]) -> dict[str, bool]:
    """Check source ID visibility separately from excerpt containment."""
    sid_vis = bool(source_id and source_id in by_doc)
    if not sid_vis or not excerpt:
        return {"source_id_visible": sid_vis, "verbatim_match": False, "pdf_norm_match": False}
    doc_raw = by_doc[source_id]
    verbatim = re.sub(r"\s+", " ", excerpt.strip()).lower() in re.sub(r"\s+", " ", doc_raw).lower()
    doc_n = _norm_pdf(doc_raw)
    parts = [_norm_pdf(p) for p in re.split(r"\s*\.\.\.\s*|\s*…\s*", excerpt) if p.strip()]
    pdf_norm = verbatim or (bool(parts) and all(p in doc_n for p in parts))
    return {"source_id_visible": True, "verbatim_match": verbatim, "pdf_norm_match": pdf_norm}


def _decimal_close(a: Decimal, b: Decimal, rel_tol: Decimal = Decimal("0.005")) -> bool:
    if a == b:
        return True
    denom = max(abs(a), abs(b), Decimal("1e-12"))
    return abs(a - b) / denom <= rel_tol


def evaluate_candidate_response(
    *,
    qid: str,
    response_obj: dict[str, Any],
    request_user_msg: str,
    gold_row: dict[str, Any],
    stability_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a single frozen Phase B2 response against arithmetic, grounding, scope, stability & Score.py."""
    by_doc = _split_ref_blocks(request_user_msg)
    calcs = response_obj.get("candidate_calculations") or []
    quals = response_obj.get("qualitative_candidates") or []
    ambigs = response_obj.get("unresolved_ambiguities") or []

    calc_reports = []
    qual_reports = []
    any_complete_calc = False
    any_arith_ok = False
    any_scorer_correct_val = False
    any_scorer_supported = False
    any_source_grounded_calc = False

    for c in calcs:
        operands = c.get("input_operands") or []
        derived = c.get("derived_operands") or []
        expr = c.get("mathematical_expression")
        comp_res = c.get("computed_result")

        # 1) Grounding of input operands
        op_checks = [verify_excerpt_in_doc(op.get("source_id"), op.get("excerpt"), by_doc) for op in operands]
        all_ops_grounded = bool(operands) and all(chk["pdf_norm_match"] for chk in op_checks)
        all_ops_visible = bool(operands) and all(chk["source_id_visible"] for chk in op_checks)

        # 2) Semantic scope compatibility audit (separate from grounding!)
        scope_notes = str(c.get("scope_compatibility_notes") or "")
        assumptions = c.get("assumptions") or []
        unit_matches_req = sc.canon_unit(c.get("answer_unit") or "") == sc.canon_unit(gold_row.get("answer_unit") or "")
        scope_flagged_mismatch = bool(re.search(r"\b(mismatch|excludes|different|global vs|not u\.?s\.?|incompatib)\b", scope_notes, re.I))

        # 3) Offline Decimal arithmetic verification (distinguishing unsupported vs incorrect)
        derived_ok = True
        derived_unsupported = False
        derived_incorrect = False
        for d in derived:
            d_chk = verify_decimal_calculation(d.get("expression"), d.get("value"))
            if not d_chk["arith_ok"]:
                derived_ok = False
                if d_chk["unsupported"]:
                    derived_unsupported = True
                else:
                    derived_incorrect = True

        expr_chk = verify_decimal_calculation(expr, comp_res)
        arith_ok = expr_chk["arith_ok"]
        decimal_val_str = expr_chk["decimal_eval"]

        complete_calc = bool(operands and expr and comp_res is not None)
        any_complete_calc = any_complete_calc or complete_calc
        any_arith_ok = any_arith_ok or (complete_calc and derived_ok and arith_ok)
        any_source_grounded_calc = any_source_grounded_calc or (complete_calc and all_ops_grounded)

        # 4) Official Score.py evaluation against gold value & citation F1
        cited_refs = sorted({op.get("source_id") for op in operands if op.get("source_id") in by_doc})
        pred_val_str = f"[{comp_res[0]},{comp_res[1]}]" if isinstance(comp_res, list) else (str(comp_res) if comp_res is not None else "is_blank")
        bits = sc.row_bits(gold_row, {"answer_value": pred_val_str, "answer_unit": c.get("answer_unit") or gold_row["answer_unit"], "ref_id": json.dumps(cited_refs)})
        pr, rc, f1 = sc.ref_prf(gold_row["ref_id"], json.dumps(cited_refs))
        off_score = round(0.75 * float(bits["val"]) + 0.20 * float(f1) + 0.05 * float(bits["na"]), 4)
        val_ok = bool(bits["val"])
        any_scorer_correct_val = any_scorer_correct_val or val_ok
        if val_ok and all_ops_grounded and derived_ok and arith_ok:
            any_scorer_supported = True

        calc_reports.append({
            "id": c.get("id"),
            "interpretation_label": c.get("interpretation_label"),
            "complete_calculation": complete_calc,
            "derived_arithmetic_ok": derived_ok,
            "derived_unsupported_expression": derived_unsupported,
            "derived_incorrect_arithmetic": derived_incorrect,
            "decimal_expression_status": expr_chk["status"],
            "decimal_expression_ok": arith_ok,
            "decimal_expression_unsupported": expr_chk["unsupported"],
            "decimal_expression_incorrect_arithmetic": expr_chk["incorrect_arithmetic"],
            "decimal_expression_error": expr_chk["error"],
            "decimal_eval": decimal_val_str,
            "all_operands_visible": all_ops_visible,
            "all_operands_grounded": all_ops_grounded,
            "unit_matches_requested": unit_matches_req,
            "scope_mismatch_flagged": scope_flagged_mismatch,
            "cited_refs": cited_refs,
            "scorer_val_correct": val_ok,
            "scorer_citation_f1": round(float(f1), 4),
            "official_score": off_score,
        })

    for qcand in quals:
        supp = qcand.get("supporting_evidence") or []
        ev_checks = [verify_excerpt_in_doc(s.get("source_id"), s.get("excerpt"), by_doc) for s in supp]
        all_grounded = bool(supp) and all(chk["pdf_norm_match"] for chk in ev_checks)
        cited_refs = sorted({s.get("source_id") for s in supp if s.get("source_id") in by_doc})
        val_str = str(qcand.get("claim_value") or "is_blank")
        bits = sc.row_bits(gold_row, {"answer_value": val_str, "answer_unit": gold_row["answer_unit"], "ref_id": json.dumps(cited_refs)})
        _, _, f1 = sc.ref_prf(gold_row["ref_id"], json.dumps(cited_refs))
        off_score = round(0.75 * float(bits["val"]) + 0.20 * float(f1) + 0.05 * float(bits["na"]), 4)
        val_ok = bool(bits["val"])
        any_scorer_correct_val = any_scorer_correct_val or val_ok
        if val_ok and all_grounded:
            any_scorer_supported = True
        qual_reports.append({
            "id": qcand.get("id"),
            "claim_value": val_str,
            "all_evidence_grounded": all_grounded,
            "cited_refs": cited_refs,
            "scorer_val_correct": val_ok,
            "scorer_citation_f1": round(float(f1), 4),
            "official_score": off_score,
        })

    # Target classification into exact 3 required categories
    has_literal_operands = any_complete_calc or any(
        isinstance(response_obj.get("candidates"), list) and len(response_obj.get("candidates")) > 0 for _ in [0]
    ) or bool(quals)
    if any_scorer_supported or (not calcs and any_scorer_correct_val and any(qr["all_evidence_grounded"] for qr in qual_reports)):
        classification = "At least one scorer-correct, source-supported candidate generated."
    elif any_complete_calc:
        classification = "Complete calculations generated, but no scorer-correct candidate."
    elif has_literal_operands:
        classification = "Required operands recovered, but no complete calculation."
    else:
        classification = "Required operands not recovered."

    best_candidate_score = max(
        [cr["official_score"] for cr in calc_reports] + [qr["official_score"] for qr in qual_reports] + [0.0]
    )
    native_summary = None
    if stability_row:
        native_summary = {
            "n": stability_row["n"],
            "native_accuracy": stability_row["accuracy"],
            "native_citation_f1_mean": stability_row["citation_f1_mean"],
            "native_score_mean": stability_row["score_mean"],
            "native_answer_values": stability_row["answer_values"],
            "best_candidate_vs_native_mean_delta": round(best_candidate_score - stability_row["score_mean"], 4),
        }

    return {
        "question_id": qid,
        "classification": classification,
        "candidate_calculation_count": len(calcs),
        "qualitative_candidate_count": len(quals),
        "unresolved_ambiguity_count": len(ambigs),
        "any_complete_calculation": any_complete_calc,
        "any_decimal_arithmetic_valid": any_arith_ok,
        "any_source_grounded_calculation": any_source_grounded_calc,
        "any_scorer_correct_candidate": any_scorer_correct_val,
        "any_scorer_correct_and_supported": any_scorer_supported,
        "best_candidate_official_score": best_candidate_score,
        "native_stability_comparison": native_summary,
        "candidate_calculations": calc_reports,
        "qualitative_candidates": qual_reports,
    }


def main() -> None:
    # Step 1: Verify frozen Phase B2 manifest & archive BEFORE touching gold!
    manifest_path = P / "PHASE_B2_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    arc_path = ROOT / manifest["request_archive_path"]
    assert hashlib.sha256(arc_path.read_bytes()).hexdigest() == manifest["request_archive_sha256"]

    # Dry-run check on previously saved Phase B outputs if Phase B2 hasn't been dispatched yet
    b2_resp_path = P / "PHASE_B2_RESPONSES.jsonl"
    reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(arc_path, "rt", encoding="utf-8"))}

    # Load gold ONLY AFTER manifest & candidate artifacts are verified frozen
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    stab = {q["question_id"]: q for q in json.loads(STABILITY_PATH.read_text(encoding="utf-8"))["questions"]}

    if not b2_resp_path.exists():
        # Verify evaluator cleanly classifies historical Phase B (q009, q029, q086) as baseline check
        pb_resps = {json.loads(l)["question_id"]: json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
        baseline = []
        for qid in ("q009", "q029", "q086"):
            obj = json.loads(pb_resps[qid]["raw_content"])
            baseline.append(evaluate_candidate_response(
                qid=qid,
                response_obj=obj,
                request_user_msg=reqs[qid]["request"]["messages"][1]["content"],
                gold_row=gold[qid],
                stability_row=stab[qid],
            ))
        print(json.dumps({
            "phase_b2_status": "PREPARED_NOT_DISPATCHED",
            "evaluator_baseline_check_on_saved_phase_b": [
                {"qid": b["question_id"], "classification": b["classification"], "calcs": b["candidate_calculation_count"]}
                for b in baseline
            ],
        }, indent=2))
        return

    resps = {json.loads(l)["question_id"]: json.loads(l) for l in b2_resp_path.read_text(encoding="utf-8").splitlines() if l.strip()}
    results = []
    for row in manifest["requests"]:
        qid = row["question_id"]
        rr = resps[qid]
        req_sha = rr.get("request_sha256") or rr.get("canonical_sha256")
        assert req_sha == row["canonical_sha256"]
        assert rr["wire_sha256"] == row["wire_sha256"]
        obj, had_fence = parse_json_response(rr["raw_content"])
        ev = evaluate_candidate_response(
            qid=qid,
            response_obj=obj,
            request_user_msg=reqs[qid]["request"]["messages"][1]["content"],
            gold_row=gold[qid],
            stability_row=stab[qid],
        )
        ev["raw_response_had_fence"] = had_fence
        ev["raw_content_sha256"] = hashlib.sha256(rr["raw_content"].encode("utf-8")).hexdigest()
        results.append(ev)
    out_path = P / "PHASE_B2_EVALUATION_RESULTS.json"
    out_path.write_text(json.dumps({"results": results}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"evaluated": len(results), "out": str(out_path)}, indent=2))


if __name__ == "__main__":
    main()
