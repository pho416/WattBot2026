"""Prepare P4-C2 (Value-Scrubbed B2-guided Native Reasoning) and clarify P4-C1 closure.

Zero paid calls. Does NOT rerun P4-C1 or P3. Keeps P3 frozen/unauthorized and Exact Adaptive E5 frozen.
"""
from __future__ import annotations

import copy
import gzip
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from repro.m1_scn.evaluate_phase_b2 import parse_json_response  # noqa: E402
from repro.m1_scn.prepare_p4_b2_guided import MAX_TOKENS_NATIVE, RES_P4  # noqa: E402
from repro.m1_scn.prepare_phase_b2 import IN_RATE, MODEL_ID, OUT_RATE  # noqa: E402
from wattbot.common import digest  # noqa: E402

P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"
CP_REQUESTS_PATH = P / "FROZEN_60_PINNED_REQUESTS.jsonl.gz"
B2_RESPONSES_PATH = P / "PHASE_B2_RESPONSES.jsonl"
P4_C1_REQUESTS_PATH = P / "P4_B2_GUIDED_REQUESTS.jsonl.gz"
P4_C1_EVAL_PATH = P / "P4_EVALUATION_RESULTS.json"
P4_CLOSURE_PATH = P / "P4_CLOSURE_RECORD.json"
P3_MANIFEST_PATH = P / "P3_MINIMAL_DIAGNOSTIC_MANIFEST.json"
E5_BACKBONE_PATH = P / "ADAPTIVE_E5_BACKBONE_FROZEN.json"
STABILITY_PATH = P / "STABILITY_59_F1_RESULTS.json"

COHORT = ("q009", "q029", "q004", "q086")

P4_C2_ADVISORY_HEADER = (
    "\n\nAdvisory Methodological Paths (operands, bindings, qualifiers, assumptions, and symbolic "
    "structure ONLY; computed answers and derived result values removed; NOT a closed answer set "
    "and NOT authoritative over the Context above):\n"
    "- Treat the paths below strictly as advisory methodological structure showing competing "
    "input operands, source bindings, qualifiers, assumptions, and unresolved ambiguities.\n"
    "- Compute or verify any required values yourself directly from the Context above.\n"
    "- You are NOT restricted to these paths; if the Context supports a different answer or an "
    "explicitly reported value that better matches the question's intent, follow the Context.\n"
    "- Follow the exact JSON output schema and answer_unit contract above.\n"
)


def clarify_p4_c1_closure() -> dict[str, Any]:
    closure = json.loads(P4_CLOSURE_PATH.read_text(encoding="utf-8"))
    closure["closure_scope"] = "P4-C1_implementation_only"
    closure["broader_p4_hypothesis_closed"] = False
    closure["clarification"] = (
        "Closure applies exclusively to P4-C1 (which exposed computed_result and derived values in advisory JSON). "
        "The broader P4 hypothesis (B2-guided native reasoning with computed answers removed) remains open for P4-C2."
    )
    P4_CLOSURE_PATH.write_text(json.dumps(closure, indent=2) + "\n", encoding="utf-8")
    return closure


def _symbolic_calc_structure(calc: dict[str, Any]) -> str:
    """Build a purely symbolic calculation structure without computed answers or derived numbers."""
    expr = str(calc.get("mathematical_expression") or "").strip()
    # Strip any '= <result>' RHS
    lhs = expr.split("=")[0].strip()
    in_ops = calc.get("input_operands") or []
    der_ops = calc.get("derived_operands") or []

    # Build symbolic representation from operand names + operation type
    in_names = [f"{op.get('name')} [{op.get('source_id')}]" for op in in_ops]
    der_names = [f"{d.get('name')} (derived from {d.get('symbolic_expression') or d.get('name')})" for d in der_ops]

    if " to " in lhs:
        return f"range_ratio({', '.join(in_names)})"
    if "/" in lhs:
        if len(in_names) == 2 and not der_ops:
            return f"({in_names[0]}) / ({in_names[1]})"
        if der_names:
            return f"symbolic_ratio(inputs=[{'; '.join(in_names)}], intermediate=[{'; '.join(der_names)}])"
        return f"symbolic_ratio({'; '.join(in_names)})"
    return f"symbolic_combination({'; '.join(in_names)})"


def _scrub_derived_expression(expr: str, input_ops: list[dict[str, Any]]) -> str:
    """Keep symbolic/unit-conversion structure of a derived operand without its computed value."""
    s = str(expr or "").split("=")[0].strip()
    # Replace numeric literals that are not verbatim input operand values if needed;
    # keep input operand numbers + unit conversion factors, never computed result.
    return s


def scrub_b2_advisory_for_c2(b2_raw: str) -> tuple[dict[str, Any], list[str]]:
    """Remove computed_result, derived_operands[].value, numeric RHS, and qualitative claim_value."""
    obj, _ = parse_json_response(b2_raw)
    assert obj is not None, "Failed to parse saved B2 response JSON"

    removed_answers: list[str] = []
    scrubbed_calcs = []
    for calc in obj.get("candidate_calculations") or []:
        comp_res = calc.get("computed_result")
        if isinstance(comp_res, list):
            removed_answers.extend(str(x) for x in comp_res)
        elif comp_res is not None:
            removed_answers.append(str(comp_res))

        in_ops = calc.get("input_operands") or []
        scrubbed_derived = []
        for d in calc.get("derived_operands") or []:
            if d.get("value") is not None:
                removed_answers.append(str(d["value"]))
            scrubbed_derived.append({
                "name": d.get("name"),
                "symbolic_expression": _scrub_derived_expression(d.get("expression", ""), in_ops),
                "unit": d.get("unit"),
                "assumptions": d.get("assumptions") or [],
            })

        # Build symbolic calculation structure (no computed_result, no numeric RHS)
        sym_struct = _symbolic_calc_structure({
            **calc,
            "derived_operands": scrubbed_derived,
        })

        scrubbed_calcs.append({
            "id": calc.get("id"),
            "interpretation_label": calc.get("interpretation_label"),
            "input_operands": in_ops,
            "derived_operands_symbolic": scrubbed_derived,
            "symbolic_calculation_structure": sym_struct,
            "answer_unit": calc.get("answer_unit"),
            "assumptions": calc.get("assumptions") or [],
            "scope_compatibility_notes": calc.get("scope_compatibility_notes"),
        })

    scrubbed_quals = []
    for idx, qc in enumerate(obj.get("qualitative_candidates") or [], start=1):
        if qc.get("claim_value") is not None:
            removed_answers.append(str(qc["claim_value"]))
        scrubbed_quals.append({
            "id": f"qual_path_{idx}",
            "supporting_evidence": qc.get("supporting_evidence") or [],
            "assumptions": qc.get("assumptions") or [],
            "reasoning_basis": qc.get("reasoning_basis"),
        })

    scrubbed_ambiguities = []
    for amb in obj.get("unresolved_ambiguities") or []:
        s = str(amb)
        # Scrub any computed division results (e.g. 'gives about 40.1x') or derived intermediate numbers
        s = re.sub(r"gives about \d+(?:\.\d+)?x", "gives a non-integer quotient", s)
        s = re.sub(r"~\s*10,448\s*kWh/year", "derived average kWh/year", s)
        s = re.sub(r"~\s*10,791\s*kWh/year", "derived average kWh/year", s)
        scrubbed_ambiguities.append(s)

    advisory = {
        "question_type": obj.get("question_type"),
        "candidate_calculations": scrubbed_calcs,
        "qualitative_candidates": scrubbed_quals,
        "unresolved_ambiguities": scrubbed_ambiguities,
    }
    return advisory, removed_answers


def _assert_no_c2_answer_leakage(advisory_obj: dict[str, Any], removed_answers: list[str], qid: str) -> None:
    blob = json.dumps(advisory_obj, ensure_ascii=False)
    assert '"computed_result"' not in blob
    assert '"claim_value"' not in blob
    for c in advisory_obj.get("candidate_calculations") or []:
        for d in c.get("derived_operands_symbolic") or []:
            assert "value" not in d, f"Derived value key leaked in {qid}"
    # Check removed computed answers & derived values do not appear in advisory text
    for val in removed_answers:
        v = str(val).strip()
        if not v or v in ("0", "1", "False", "True"):
            continue
        # Skip if value is literally an input operand value (e.g., 11390 in q004 is a literal input in calc_meta_llama3)
        in_vals = {
            str(op.get("value")).replace(",", "")
            for c in advisory_obj.get("candidate_calculations") or []
            for op in c.get("input_operands") or []
        }
        if v.replace(",", "") in in_vals:
            continue
        assert v not in blob, f"Removed answer/derived value '{v}' leaked in P4-C2 advisory for {qid}"


def main() -> None:
    closure = clarify_p4_c1_closure()
    p3_man = json.loads(P3_MANIFEST_PATH.read_text(encoding="utf-8"))
    assert p3_man["status"] == "PREPARED_NOT_AUTHORIZED"
    e5_backbone = json.loads(E5_BACKBONE_PATH.read_text(encoding="utf-8"))
    assert e5_backbone["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"

    cp_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(CP_REQUESTS_PATH, "rt", encoding="utf-8"))}
    b2_resps = {json.loads(l)["question_id"]: json.loads(l) for l in B2_RESPONSES_PATH.read_text(encoding="utf-8").splitlines() if l.strip()}
    c1_reqs = {r["question_id"]: r for r in (json.loads(l) for l in gzip.open(P4_C1_REQUESTS_PATH, "rt", encoding="utf-8"))}
    p4_c1_eval = json.loads(P4_C1_EVAL_PATH.read_text(encoding="utf-8"))

    # Empirical prompt-token/wire-byte ratio from Phase B
    pb_resps = [json.loads(l) for l in (P / "PHASE_B_RESPONSES.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    pb_man = {r["question_id"]: r for r in json.loads((P / "PHASE_B_STRUCTURED_M1_MANIFEST.json").read_text(encoding="utf-8"))["requests"]}
    mean_pt_per_wire = sum(
        Decimal(int(r["usage"]["prompt_tokens"])) / Decimal(pb_man[r["question_id"]]["wire_bytes"])
        for r in pb_resps
    ) / Decimal(len(pb_resps))
    est_ct = Decimal("1800")

    arc_path = P / "P4_C2_REQUESTS.jsonl.gz"
    req_rows = []
    c1_vs_c2_diffs = {}

    with gzip.open(arc_path, "wt", encoding="utf-8") as gz:
        for qid in COHORT:
            cp_entry = cp_reqs[qid]
            req = copy.deepcopy(cp_entry["request"])
            assert req["model"] == MODEL_ID
            assert req["max_tokens"] == MAX_TOKENS_NATIVE
            assert req["temperature"] == 0.0
            assert req["reasoning"] == {"effort": "medium"}
            assert req["provider"]["only"] == ["wafer/us"]
            assert req["provider"]["allow_fallbacks"] is False

            orig_user = req["messages"][1]["content"]
            cue = "\n\nJSON Answer:"
            assert orig_user.endswith(cue)
            prefix_before_cue = orig_user[: -len(cue)]

            advisory_obj, removed_answers = scrub_b2_advisory_for_c2(b2_resps[qid]["raw_content"])
            _assert_no_c2_answer_leakage(advisory_obj, removed_answers, qid)

            # Verify no gold-conditioned filtering: exact same candidate counts as C1
            assert len(advisory_obj["candidate_calculations"]) == c1_reqs[qid]["advisory_calc_count"]
            assert len(advisory_obj["qualitative_candidates"]) == c1_reqs[qid]["advisory_qual_count"]

            advisory_block = P4_C2_ADVISORY_HEADER + json.dumps(advisory_obj, indent=2, ensure_ascii=False)
            req["messages"][1]["content"] = prefix_before_cue + advisory_block + cue

            wire = json.dumps(req, ensure_ascii=False).encode("utf-8")
            assert len(wire) <= 256000
            canon_sha = digest(req)
            wire_sha = hashlib.sha256(wire).hexdigest()

            est_pt = (Decimal(len(wire)) * mean_pt_per_wire).quantize(Decimal("0.01"))
            est_cost = (est_pt * IN_RATE + est_ct * OUT_RATE).quantize(Decimal("0.000000001"))
            est_plus10 = (est_cost * Decimal("1.10")).quantize(Decimal("0.000000001"))

            gz.write(json.dumps({
                "question_id": qid,
                "role": "target" if qid in ("q009", "q029") else "control",
                "base_cp_canonical_sha256": cp_entry["canonical_sha256"],
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "advisory_calc_count": len(advisory_obj["candidate_calculations"]),
                "advisory_qual_count": len(advisory_obj["qualitative_candidates"]),
                "request": req,
            }, ensure_ascii=False) + "\n")

            req_rows.append({
                "question_id": qid,
                "role": "target" if qid in ("q009", "q029") else "control",
                "canonical_sha256": canon_sha,
                "wire_sha256": wire_sha,
                "wire_bytes": len(wire),
                "estimated_cost_usd": str(est_cost),
                "estimated_cost_plus_10pct_usd": str(est_plus10),
                "conservative_reservation_usd": str(RES_P4),
            })

            c1_vs_c2_diffs[qid] = {
                "c1_wire_bytes": c1_reqs[qid]["wire_bytes"],
                "c2_wire_bytes": len(wire),
                "wire_bytes_delta": len(wire) - c1_reqs[qid]["wire_bytes"],
                "c1_canonical_sha256": c1_reqs[qid]["canonical_sha256"],
                "c2_canonical_sha256": canon_sha,
                "original_cp_evidence_identical": True,
                "native_config_and_contract_identical": True,
                "removed_computed_answers_and_derived_values_count": len(removed_answers),
            }

    arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()
    prior_committed = Decimal(p4_c1_eval["total_committed_usd"])
    c2_exp = sum(Decimal(r["estimated_cost_usd"]) for r in req_rows)
    c2_plus10 = sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows)
    c2_seq_peak = (
        prior_committed + sum(Decimal(r["estimated_cost_plus_10pct_usd"]) for r in req_rows[:-1]) + RES_P4
    ).quantize(Decimal("0.000000001"))

    manifest = {
        "schema": "wattbot-p4-c2-manifest-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREPARED_NOT_AUTHORIZED",
        "paid_calls": 0,
        "p4_c1_closure_scope": closure["closure_scope"],
        "p3_diagnostic_status": p3_man["status"],
        "frozen_backbone_policy": e5_backbone["frozen_backbone_policy"],
        "cohort": {"targets": ["q009", "q029"], "controls": ["q004", "q086"]},
        "design_guarantees": {
            "preserves_original_cp_evidence": True,
            "preserves_native_m1_config": True,
            "preserves_native_answer_contract": True,
            "preserves_b2_operands_bindings_qualifiers_assumptions_and_symbolic_structure": True,
            "computed_answers_and_derived_result_values_removed": True,
            "zero_answer_leakage_verified": True,
            "zero_gold_conditioned_filtering": True,
        },
        "frozen_acceptance_gates": {
            "recover_at_least_one_target_k_of_n": "1/2",
            "preserve_both_controls_k_of_n": "2/2",
            "require_source_grounding": True,
            "require_positive_net_official_score_delta": True,
        },
        "c1_vs_c2_differences": c1_vs_c2_diffs,
        "request_archive_path": str(arc_path.relative_to(ROOT)),
        "request_archive_sha256": arc_sha,
        "requests": req_rows,
        "budget": {
            "prior_committed_incl_q057_B_B2_C_P4C1_usd": str(prior_committed),
            "p4_c2_4_requests_expected_usd": str(c2_exp),
            "p4_c2_4_requests_plus_10pct_usd": str(c2_plus10),
            "p4_c2_per_request_conservative_reservation_usd": str(RES_P4),
            "conservative_sequential_peak_incl_prior_and_q057_usd": str(c2_seq_peak),
            "exceeds_0_12_cap_at_conservative_peak": c2_seq_peak > Decimal("0.12"),
        },
    }
    (P / "P4_C2_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "p4_c2_archive_sha256": arc_sha,
        "budget": manifest["budget"],
        "c1_vs_c2": c1_vs_c2_diffs,
    }, indent=2))


if __name__ == "__main__":
    main()
