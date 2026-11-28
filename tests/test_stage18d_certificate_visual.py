"""Stage 18D focused offline tests: Workstream A (Answer Certificate/Numeric/Citations) & Workstream B (Visual V1)."""
from __future__ import annotations

import json
import pytest

from repro.stage14_rafr.rafr_ranker import extract_question_requirements
from repro.stage18b.demand_manifest import build_demand_manifest
from repro.stage18d.answer_certificate import build_answer_certificate, evaluate_demand_dependent_scope
from repro.stage18d.citation_mapping import validate_claim_citations
from repro.stage18d.numerical_executor import NumericOperand, execute_deterministic_operation
from repro.stage18d.visual_v1 import A1_E0_PROMPT_V1, classify_visual_absence, evaluate_v1_evidence_admission


def test_deterministic_decimal_execution_and_q052_precision_preserved():
    op1 = NumericOperand("o1", "3.1", "3.1", "L/kWh", "li2025b", source_precision_digits=1)
    op2 = NumericOperand("o2", "0.18", "0.18", "L/kWh", "amazon2023", source_precision_digits=2)
    r = execute_deterministic_operation("ratio", [op1, op2], output_unit="multiplier", rounding_decimals=2)
    assert r["displayed_value"] == "17.22" and r["source_refs"] == ["li2025b", "amazon2023"]

    # q052: preserve raw source precision (2.907, 3dp) without hacking arithmetic
    op52 = NumericOperand("o52", "2.907", "2.907", "kWh", "luccioni2025a", source_precision_digits=3)
    r52 = execute_deterministic_operation("identity", [op52], output_unit="kWh")
    assert r52["exact_value"] == "2.907" and r52["source_precision_digits"] == [3]


def test_demand_dependent_scope_validation_and_unknown_semantics():
    man = build_demand_manifest(
        qid="q252",
        question="What was the estimated average GPU lifetime (in years) before retirement in AI data centers in 2024?",
        answer_unit="years",
        planner_queries=["GPU lifetime 2024"],
        planner_status="success",
        planner_provenance="test",
    )
    # Verified time, unknown geography (not required) -> does NOT block certification
    ok = evaluate_demand_dependent_scope(man, {"time": {"state": "verified", "value": ["2024"]}})
    assert ok["dimensions"]["time"]["validation_status"] == "required_and_verified"
    assert ok["dimensions"]["geography"]["validation_status"] == "not_required_or_unspecified"
    assert ok["scope_blocks_certification"] is False

    # Required time unknown -> blocks certification (observational only)
    unk = evaluate_demand_dependent_scope(man, {"time": {"state": "unknown", "value": None}})
    assert unk["dimensions"]["time"]["validation_status"] == "required_but_unknown"
    assert unk["scope_blocks_certification"] is True

    # Conflicting time -> conflict preserved
    conf = evaluate_demand_dependent_scope(man, {"time": {"state": "verified", "value": ["2019"]}})
    assert conf["dimensions"]["time"]["validation_status"] == "conflicting" and conf["has_conflict"] is True


def test_answer_certificate_integrates_stage18a_serializer_without_abstention_gates():
    man171 = build_demand_manifest(
        qid="q171", question="Above what daily withdrawal capacity, in gallons per day, must a water user register?",
        answer_unit="gallons per day", planner_queries=["Great Lakes withdrawal registration"],
        planner_status="success", planner_provenance="test",
    )
    raw171 = json.dumps({"explanation": "Threshold is 100,000 gallons per day.", "answer": "100,000 gallons per day.",
                         "answer_value": "100,000", "ref_id": ["agl2025"]})
    cert171 = build_answer_certificate(
        qid="q171", question=man171["demands"][0]["question_text_retained"], answer_unit="gallons per day",
        raw_model_content=raw171, manifest=man171, visible_ref_ids=["agl2025"], metadata_doc_ids={"agl2025"},
    )
    assert cert171["serialized_prediction"]["answer_value"] == "100000"
    assert cert171["raw_answer_value"] == "100,000"
    assert cert171["answer_contract_v2_enabled"] is False
    assert cert171["guarantees"]["introduces_abstention_gate"] is False
    assert cert171["claim_citation_mapping"]["deterministic_integrity_pass"] is True
    assert cert171["claim_citation_mapping"]["semantic_verification_performed"] is False

    # Abstention & qualitative answers
    raw_na = json.dumps({"explanation": "Not in corpus.", "answer": "NA", "answer_value": "is_blank", "ref_id": "is_blank"})
    cert_na = build_answer_certificate(
        qid="qNA", question="Q?", answer_unit="is_blank", raw_model_content=raw_na,
        manifest=man171, visible_ref_ids=[], metadata_doc_ids=set(),
    )
    assert cert_na["answer_type"] == "abstention" and cert_na["certification_status"] == "abstention_clean"
    assert cert_na["operand_bindings"] == [] and cert_na["numerical_execution"] is None


def test_claim_citation_mapping_separates_integrity_from_semantic_support():
    pred = {"answer": "AWS WUE is 0.18 L/kWh. U.S. water is 3.1 L/kWh.", "answer_value": "17.2", "ref_id": "['amazon2023', 'ghost9999']"}
    res = validate_claim_citations(prediction=pred, visible_ref_ids=["amazon2023"], metadata_doc_ids={"amazon2023"})
    assert res["deterministic_integrity_pass"] is False
    assert "ghost9999" in res["invalid_unknown_doc_ids"] and "ghost9999" in res["out_of_context_doc_ids"]
    assert res["semantic_verification_performed"] is False and res["llm_verifier_called"] is False


def test_visual_v1_prompt_and_layer2_absence_vs_uncertainty():
    # The frozen prompt expresses argmax in plain language, without using the
    # literal mathematical term. Check the actual instruction it must retain.
    prompt = A1_E0_PROMPT_V1.lower()
    assert "stacked bar chart" in prompt
    assert "all visible x-positions" in prompt and "global maximum" in prompt

    # q515 revenue chart: explicit "shows X, not Y" -> demonstrably_absent -> REJECT
    req515 = extract_question_requirements(
        "Wisconsin utilities' peak electricity demand fell from its 2006 high to 2024. What are the 2006 and 2024 values, in GW?",
        "GW",
    )
    ev_rev = {
        "chart_type": "line",
        "observations": [{"series": "Combined Revenue", "x": "2005", "value": "$8.5B", "unit": "B", "source": "image", "confidence": "high"}],
        "relations": ["The chart shows combined revenue in billions of dollars, not peak electricity demand in GW."],
        "conflicts": [],
    }
    cand = {"caption": "Wisconsin utilities combined revenue", "section_title": "Financials", "compatibility": {"contradictions": []}}
    abs_rev = classify_visual_absence(ev_rev)
    assert abs_rev["absence_class"] == "demonstrably_absent" and abs_rev["should_reject_layer2"] is True
    v1_res = evaluate_v1_evidence_admission(cand, ev_rev, req515, enable_v1_absence_gate=True)
    assert v1_res["admitted"] is False

    # Missing OCR / unreadable chart -> MUST NOT be treated as proof of visual absence!
    ev_unc = {"chart_type": "bar chart", "observations": [], "relations": ["Bar labels are blurry and unreadable."], "conflicts": []}
    abs_unc = classify_visual_absence(ev_unc)
    assert abs_unc["absence_class"] == "uncertain_or_missed_extraction" and abs_unc["should_reject_layer2"] is False
