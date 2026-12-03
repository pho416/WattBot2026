"""Focused unit and integration tests for Stage 14 RAFR."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from repro.stage14_rafr.figure_inventory import (
    _is_caption_block,
    resolve_visible_physical_pages,
)
from repro.stage14_rafr.rafr_adapter import (
    classify_numeric_provenance,
    evaluate_evidence_admission,
    rafr_enrich_or_fallback,
)
from repro.stage14_rafr.rafr_ranker import (
    assess_visual_need,
    check_candidate_compatibility,
    extract_question_requirements,
    rank_rafr_candidates,
)
from wattbot.native_c2_challenger import ANSWER_CONTRACT_MARKER, SYSTEM_CONTRACT_PREFIX

ROOT = Path(__file__).parents[1]
P2 = ROOT / "outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2"
RAFR_DIR = ROOT / "outputs/research/stage14_raster_visual_understanding/rafr_20261126"


def _make_native_body(question: str, context: str, unit: str = "is_blank") -> dict:
    user = (
        f"\nQuestion: {question}\n\nContext:\n{context}"
        f'{ANSWER_CONTRACT_MARKER}\n{{"answer_unit": "{unit}"}}'
    )
    return {
        "model": "test-model",
        "messages": [
            {"role": "system", "content": f"System.{SYSTEM_CONTRACT_PREFIX}v1"},
            {"role": "user", "content": user},
        ],
    }


def test_caption_detection_handles_springer_and_double_spaces_and_rejects_prose():
    assert _is_caption_block("Figure  4:  Reproduction of Figure 4 from So et al.") == ("Figure 4", "4")
    assert _is_caption_block("Fig. 1 Accuracy-energy-trade-off of all models") == ("Fig. 1", "1")
    assert _is_caption_block("Fig. 5. Execution time breakdown.") == ("Fig. 5", "5")
    assert _is_caption_block("Figure 1 shows that energy increases with size.") is None
    assert _is_caption_block("Fig. 3 illustrates the testing accuracy.") is None


def test_resolve_visible_physical_pages_uses_sec_not_paragraph_index():
    pages = resolve_visible_physical_pages([
        "patterson2021:sec9:p20:s212",
        "wu2021a:sec10:p31:s404",
    ])
    assert pages["patterson2021"] == {9}
    assert pages["wu2021a"] == {10}


def test_visual_need_gates_nonvisual_attribution_and_resolved_table():
    # Pure attribution question -> no visual retrieval
    req_attr = extract_question_requirements(
        "The claim traces back to a 2023 remark by the chairman of which company?",
        "is_blank",
    )
    body_attr = _make_native_body(
        req_attr.question,
        "[ref_id=doc1] An initial remark from Alphabet's Chairman John Hennessy during a 2023 interview.",
    )
    need_attr = assess_visual_need(req_attr, body_attr["messages"][1]["content"])
    assert not need_attr.should_retrieve
    assert need_attr.need_level == "low_nonvisual_attribution"

    # Directly resolved table row -> no visual retrieval
    req_tab = extract_question_requirements(
        "What are the average carbon emissions, in grams of CO2eq per 1,000 inferences, of Flan-T5-base?",
        "g CO2eq",
    )
    body_tab = _make_native_body(
        req_tab.question,
        "[ref_id=luccioni2024] Table 3 lists average carbon emissions: | Flan-T5-base | 3.67 g CO2eq per 1,000 inferences |",
        "g CO2eq",
    )
    need_tab = assess_visual_need(req_tab, body_tab["messages"][1]["content"])
    assert not need_tab.should_retrieve
    assert need_tab.need_level == "low_text_already_resolved"

    # Explicit visual cue -> triggers retrieval
    req_vis = extract_question_requirements(
        "On a map of planned and existing Wisconsin data centers, how many distinct project-status categories appear in the legend?",
        "categories",
    )
    body_vis = _make_native_body(req_vis.question, "[ref_id=wpf2026] Data centers in Wisconsin.", "categories")
    need_vis = assess_visual_need(req_vis, body_vis["messages"][1]["content"])
    assert need_vis.should_retrieve
    assert need_vis.need_level == "explicit_visual"


def test_compatibility_rejects_entity_year_metric_contradictions_but_allows_uncaptioned_raster():
    # Year + entity contradiction (Google 2024 vs Phoenix 2019)
    req_wue = extract_question_requirements(
        "What is the average water use effectiveness (WUE) for Google's AI-dedicated data centers in 2024?",
        "WUE",
    )
    wrong_fig = {
        "document_id": "han2026",
        "page": 11,
        "figure": "Figure 1",
        "figure_number": "1",
        "source_kind": "vector_or_layout",
        "source_evidence": {
            "document_title": "Regional Data Center WUE",
            "caption": "Figure 1: Monthly WUE of a data center with 34.5 MW IT capacity in Phoenix in 2019.",
            "section_title": "Case Study",
            "explicit_reference_passages": [],
            "nearby_source_context": "",
            "native_pdf_text": "Onsite WUE (L/kWh) Phoenix 2019",
        },
        "generated_metadata": {
            "cached_ocr": None,
            "derived_tags": {"entities": ["Phoenix"], "metrics": ["wue"], "units": ["WUE"], "years": ["2019"]},
        },
    }
    compat = check_candidate_compatibility(wrong_fig, req_wue, cited_in_prompt=False, doc_prompt_text="Phoenix 2019 WUE")
    assert not compat["compatible"]
    assert any("temporal_scope_contradiction" in c for c in compat["contradictions"])

    # Uncaptioned raster figure should NOT be rejected solely for missing caption/OCR metadata
    req_map = extract_question_requirements(
        "On a map of planned and existing Wisconsin data centers, how many distinct project-status categories appear in the legend?",
        "categories",
    )
    raster_fig = {
        "document_id": "wpf2026",
        "page": 1,
        "figure": "Raster Figure p1.1",
        "figure_number": None,
        "source_kind": "raster_embedded",
        "source_evidence": {
            "document_title": "Data Centers May Change Wisconsin's Energy Landscape",
            "caption": "",
            "section_title": "",
            "explicit_reference_passages": [],
            "nearby_source_context": "Several massive data centers are being planned in Wisconsin.",
            "native_pdf_text": "",
        },
        "generated_metadata": {"cached_ocr": None, "derived_tags": {"entities": ["Wisconsin"], "metrics": [], "units": [], "years": []}},
    }
    compat_r = check_candidate_compatibility(raster_fig, req_map, cited_in_prompt=False, doc_prompt_text="Wisconsin data centers")
    assert compat_r["compatible"]
    assert compat_r["is_uncaptioned_raster"]


def test_evidence_admission_rejects_photo_and_unit_contradictions_and_preserves_provenance():
    req = extract_question_requirements(
        "Consumptive water use in 2023 represented less than what percentage of total water withdrawn?",
        "percent",
    )
    cand = {"caption": "Figure 11. Water flow through the Welland Canal", "section_title": "", "compatibility": {"contradictions": [], "entity_hits": []}}
    bad_ev = {
        "chart_type": "bar chart",
        "observations": [{"series": "Water Flow (MGD)", "x": "2023", "value": "4900", "unit": "MGD", "source": "image", "confidence": "high"}],
        "relations": ["Water flow through Welland Canal"],
        "conflicts": [],
    }
    adm = evaluate_evidence_admission(cand, bad_ev, req)
    assert not adm["admitted"]
    assert any("unit_dimension_contradiction" in c for c in adm["question_relevance"]["contradictions"])

    photo_ev = {"chart_type": "photograph", "observations": [], "relations": ["Photo of mineral sample"], "conflicts": []}
    adm_photo = evaluate_evidence_admission(cand, photo_ev, req)
    assert not adm_photo["admitted"]
    assert any("non_chart_visual" in c for c in adm_photo["question_relevance"]["contradictions"])

    prov = classify_numeric_provenance({
        "observations": [
            {"series": "s1", "x": "2020", "value": "56.5", "unit": "%", "source": "printed_label"},
            {"series": "s2", "x": "2020", "value": "5.0", "unit": "yr", "source": "axis_geometry"},
            {"series": "s3", "x": "2020", "value": "53.2%", "unit": "%", "source": "image"},
        ]
    })
    assert [p["provenance_class"] for p in prov] == [
        "printed_value", "raster_measurement", "approximate_vlm_estimate"
    ]


def test_official_pair_v2_adapter_blocks_nonvisual_and_enriches_q504():
    inv_path = RAFR_DIR / "figure_inventory_v1.json"
    if not inv_path.is_file():
        pytest.skip("Inventory cache not built yet")
    inventory = json.loads(inv_path.read_text(encoding="utf-8"))

    # All 4 nonvisual controls (q003, q007, q014, q021) must fall back byte-identically to Arm A
    for qid, unit in [("q003", "is_blank"), ("q007", "percent"), ("q014", "g CO2eq"), ("q021", "WUE")]:
        nat = json.loads((P2 / f"native/{qid}.json").read_text(encoding="utf-8"))
        rec = json.loads((P2 / f"v6_receipts/{qid}.json").read_text(encoding="utf-8"))
        res = rafr_enrich_or_fallback(
            nat["arm_A_body"], nat["nodes"], ROOT, inventory,
            lambda c, _r=rec, _q=qid: (_r, P2 / f"images/{_q}.png", _r["extraction_config"]),
            answer_unit=unit,
        )
        assert res["status"] == "fallback", f"{qid} should not inject irrelevant visual evidence"
        assert res["body"] == nat["arm_A_body"]
        assert res["body"] is not nat["arm_A_body"]

    # q001 (Quote=1 + Figure=1, exact 53% already in prose) abstains from visual override by default,
    # while ranking luccioni2025c:p5:Figure 3 at rank #1 when forced
    nat_001 = json.loads((P2 / "native/q001.json").read_text(encoding="utf-8"))
    forced_001 = rank_rafr_candidates(
        nat_001["arm_A_body"], nat_001["nodes"], ROOT, inventory,
        answer_unit="percent", limit=3, force_retrieve=True,
    )
    assert forced_001["candidates"][0]["figure_id"] == "luccioni2025c::p5::fig3"

    # q504 (figure-dependent) must enrich cleanly with authenticated evidence and preserve non-evidence fields
    nat_504 = json.loads((P2 / "native/q504.json").read_text(encoding="utf-8"))
    rec_504 = json.loads((P2 / "v6_receipts/q504.json").read_text(encoding="utf-8"))
    res_504 = rafr_enrich_or_fallback(
        nat_504["arm_A_body"], nat_504["nodes"], ROOT, inventory,
        lambda c: (rec_504, P2 / "images/q504.png", rec_504["extraction_config"])
        if c["document_id"] == "wu2021a" and c["page"] == 2 else None,
        answer_unit="multiplier",
    )
    assert res_504["status"] == "enriched"
    assert not res_504["dispatch_performed"]
    restored = copy.deepcopy(res_504["body"])
    restored["messages"][1]["content"] = nat_504["arm_A_body"]["messages"][1]["content"]
    assert restored == nat_504["arm_A_body"]
    assert res_504["body"]["messages"][1]["content"].startswith(nat_504["arm_A_body"]["messages"][1]["content"])

    # Tampered receipt hash must still fail closed even when RAFR selects the right figure
    bad_rec = copy.deepcopy(rec_504)
    bad_rec["image_sha256"] = "0" * 64
    res_bad = rafr_enrich_or_fallback(
        nat_504["arm_A_body"], nat_504["nodes"], ROOT, inventory,
        lambda c: (bad_rec, P2 / "images/q504.png", rec_504["extraction_config"]),
        answer_unit="multiplier",
    )
    assert res_bad["status"] == "fallback"
    assert res_bad["body"] == nat_504["arm_A_body"]


def test_vl_reranker_fusion_and_manifest_preservation():
    from repro.stage14_rafr.vl_reranker import apply_vl_scores

    cands = [
        {"figure_id": "doc::p1::fig1", "document_id": "doc", "page": 1, "score": 0.85},
        {"figure_id": "doc::p2::fig2", "document_id": "doc", "page": 2, "score": 0.78},
    ]
    vl_map = {
        "doc::p1::fig1": {"vl_prob": 0.25, "vl_logit_diff": -1.1},
        "doc::p2::fig2": {"vl_prob": 0.84, "vl_logit_diff": 1.66},
    }
    out = apply_vl_scores(cands, vl_map)
    assert out[0]["figure_id"] == "doc::p2::fig2"
    assert out[0]["rafr_base_score"] == 0.78
    assert out[0]["vl_reranker"]["vl_prob"] == 0.84

    manifest_path = RAFR_DIR / "RAFR_COMPARISON_MANIFEST.json"
    if manifest_path.is_file():
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert m["status"] == "PREPARED_NO_PAID_CALLS"
        assert m["dispatch_performed"] is False
        assert m["baseline_and_a1_bodies_preserved"] is True
        assert m["frozen_v6_arm_c_preserved"] is True
        assert m["paid_planner_requests"] == 0
        # All 4 nonvisual controls in Arm D must be fallback and deduplicate with Arm A
        arm_map = {(a["qid"], a["arm"]): a for a in m["arms"]}
        for qid in ("q003", "q007", "q014", "q021"):
            assert arm_map[(qid, "D")]["status"] == "fallback"
            assert arm_map[(qid, "D")]["request_sha256"] == arm_map[(qid, "A")]["request_sha256"]
        assert arm_map[("q504", "D")]["status"] == "enriched"
        assert arm_map[("q504", "D")]["request_sha256"] != arm_map[("q504", "A")]["request_sha256"]
