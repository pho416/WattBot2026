"""Focused offline tests for Phase B2 Decimal evaluator, grounding/scope separation, & target classification."""
from __future__ import annotations

import json
from pathlib import Path

from repro.m1_scn.evaluate_phase_b2 import (
    eval_decimal_expr,
    evaluate_candidate_response,
    parse_json_response,
    verify_decimal_calculation,
)

ROOT = Path(__file__).resolve().parents[1]
GOLD_PATH = ROOT / "outputs/research/cp_offline_review_20261128/gold_exposed_60.json"


def test_phase_b2_evaluator_classifications() -> None:
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    msg_q009 = (
        "[ref_id=patterson2021]Training GPT-3 consumed 1,287 MWh of electricity.[/ref_id=patterson2021]\n\n"
        "[ref_id=jegham2025]35,000 U.S. residential households consume 377,685 MWh annually.[/ref_id=jegham2025]\n\n"
        "[ref_id=chen2025grid]Training GPT-3 used 1.29 GWh.[/ref_id=chen2025grid]"
    )

    # 1) Required operands recovered, no complete calculation (legacy Phase B style)
    r_no_calc = evaluate_candidate_response(
        qid="q009",
        response_obj={"candidates": [{"value": 1287, "source_id": "jegham2025"}], "candidate_calculations": []},
        request_user_msg=msg_q009,
        gold_row=gold["q009"],
    )
    assert r_no_calc["classification"] == "Required operands recovered, but no complete calculation."

    # 2) Complete calculation generated, wrong answer / no scorer-correct candidate
    r_wrong_calc = evaluate_candidate_response(
        qid="q009",
        response_obj={
            "question_type": "numeric",
            "candidate_calculations": [{
                "id": "c1",
                "interpretation_label": "Wrong denominator",
                "input_operands": [
                    {"name": "gpt3", "value": 1.29, "unit": "GWh", "source_id": "chen2025grid", "qualifier": "est", "scope": "GPT-3", "excerpt": "Training GPT-3 used 1.29 GWh."},
                ],
                "derived_operands": [],
                "mathematical_expression": "1290 / 10",
                "computed_result": 129,
                "answer_unit": "household-years",
                "assumptions": ["10 MWh/yr"],
                "scope_compatibility_notes": "approx",
            }],
        },
        request_user_msg=msg_q009,
        gold_row=gold["q009"],
    )
    assert r_wrong_calc["classification"] == "Complete calculations generated, but no scorer-correct candidate."
    assert r_wrong_calc["any_decimal_arithmetic_valid"] is True

    # 3) Scorer-correct, source-supported candidate generated with derived operand
    r_good_calc = evaluate_candidate_response(
        qid="q009",
        response_obj={
            "question_type": "numeric",
            "candidate_calculations": [{
                "id": "c2",
                "interpretation_label": "Patterson GPT-3 / Jegham US residential household mean",
                "input_operands": [
                    {"name": "gpt3_mwh", "value": 1287, "unit": "MWh", "source_id": "patterson2021", "qualifier": "reported", "scope": "GPT-3 training", "excerpt": "Training GPT-3 consumed 1,287 MWh of electricity."},
                    {"name": "hh_mwh", "value": 377685, "unit": "MWh", "source_id": "jegham2025", "qualifier": "annual", "scope": "35,000 U.S. residential households", "excerpt": "35,000 U.S. residential households consume 377,685 MWh annually."},
                    {"name": "hh_cnt", "value": 35000, "unit": "households", "source_id": "jegham2025", "qualifier": "count", "scope": "U.S. residential", "excerpt": "35,000 U.S. residential households consume 377,685 MWh annually."},
                ],
                "derived_operands": [
                    {"name": "mwh_per_hh_yr", "expression": "377685 / 35000", "value": "10.791", "unit": "MWh/household-year", "assumptions": ["annual division"]},
                ],
                "mathematical_expression": "1287 / (377685 / 35000)",
                "computed_result": 119.266,
                "answer_unit": "household-years",
                "assumptions": ["uses U.S. residential benchmark"],
                "scope_compatibility_notes": "aligned U.S. annual basis",
            }],
        },
        request_user_msg=msg_q009,
        gold_row=gold["q009"],
    )
    assert r_good_calc["classification"] == "At least one scorer-correct, source-supported candidate generated."
    assert r_good_calc["any_decimal_arithmetic_valid"] is True
    assert r_good_calc["candidate_calculations"][0]["scorer_citation_f1"] == 1.0


def test_eval_decimal_expr_exact() -> None:
    val = eval_decimal_expr("1287 / (377685 / 35000)")
    assert abs(float(val) - 119.266055) < 1e-4


def test_decimal_unsupported_vs_incorrect_arithmetic() -> None:
    unsup = verify_decimal_calculation("gpt3_mwh / hh_mwh", 119.27)
    assert unsup["status"] == "unsupported_expression"
    assert unsup["unsupported"] is True
    assert unsup["incorrect_arithmetic"] is False

    bad_arith = verify_decimal_calculation("1290 / 10", 999)
    assert bad_arith["status"] == "incorrect_arithmetic"
    assert bad_arith["unsupported"] is False
    assert bad_arith["incorrect_arithmetic"] is True

    div_zero = verify_decimal_calculation("10 / 0", 0)
    assert div_zero["status"] == "incorrect_arithmetic"
    assert div_zero["unsupported"] is False
    assert div_zero["incorrect_arithmetic"] is True


def test_parse_json_response_preserves_raw_and_strips_fences() -> None:
    raw_fenced = '```json\n{"question_type": "numeric", "candidate_calculations": []}\n```'
    raw_copy = str(raw_fenced)
    parsed, had_fence = parse_json_response(raw_fenced)
    assert had_fence is True
    assert parsed["question_type"] == "numeric"
    assert raw_fenced == raw_copy

    raw_plain = '{"question_type": "qualitative", "qualitative_candidates": []}'
    parsed_plain, had_fence_plain = parse_json_response(raw_plain)
    assert had_fence_plain is False
    assert parsed_plain["question_type"] == "qualitative"
