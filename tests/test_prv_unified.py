"""Focused integration tests for Unified PRV over frozen B5+RAFR."""
from __future__ import annotations

from pathlib import Path

from wattbot.evidence.post_packer.unified import PRVConfig, apply_prv_post_retrieval, resolve_prv_planner_queries

ROOT = Path(__file__).resolve().parents[1]
FTS = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"


def test_prv_planner_cache_miss_falls_back_safely() -> None:
    q = "One estimate of language model training emissions applies a global-average overhead multiplier, while a later measurement reports the actual multiplier for GPT-3."
    qs, rcpt = resolve_prv_planner_queries(
        qid="q_miss_test", question=q, answer_unit="multiplier",
        p0_queries=[q], p1_cache_by_q={}, cfg=PRVConfig(),
    )
    assert rcpt["repair_triggered"] is True
    assert rcpt["p1_cache_miss"] is True
    assert rcpt["source"] == "deterministic_clause_fallback"
    assert qs[0] == q and len(qs) >= 2


def test_prv_planner_preserves_valid_p0_on_cache_miss() -> None:
    qs, rcpt = resolve_prv_planner_queries(
        qid="q_valid_p0", question="What was AWS WUE?", answer_unit="L/kWh",
        p0_queries=["AWS data center WUE", "Amazon water use effectiveness"],
        p1_cache_by_q={}, cfg=PRVConfig(),
    )
    assert rcpt["repair_triggered"] is False
    assert qs == ["AWS data center WUE", "Amazon water use effectiveness"]


def test_prv_post_retrieval_preserves_original_and_combines_r_and_v() -> None:
    if not FTS.is_file():
        return
    base = {
        "model": "deepseek/deepseek-v4.1-flash-1017",
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "[ref_id=luccioni2025c]\nBLOOM Big Science 520 MWh\n[/ref_id=luccioni2025c]"},
        ],
    }
    v1_rec = {
        "figure_id": "wpf2026::p2::xref4",
        "v1_evidence": {"chart_type": "stacked bar chart", "observations": [{"x": 2007, "value": "71.0M"}], "relations": ["2007 highest"], "conflicts": []},
    }
    out, rcpt = apply_prv_post_retrieval(
        base, qid="q221",
        question="Two documents report the pre-training energy of the BLOOM model and their figures disagree. By how many megawatt-hours do they differ?",
        answer_unit="MWh",
        visible_node_ids=["luccioni2025c:sec11:p12"],
        fts_db_path=FTS,
        v1_visual_record=v1_rec,
        cfg=PRVConfig(),
    )
    assert rcpt["original_evidence_preserved"] is True
    assert rcpt["R"]["applied"] is True
    assert rcpt["V"]["applied"] is True
    msg = out["messages"][1]["content"]
    assert "BLOOM Big Science 520 MWh" in msg
    assert "433.2" in msg
    assert "V1 Comparative Visual Extraction" in msg


def test_rv2_table_header_and_native_child_descent_reuse() -> None:
    if not FTS.is_file():
        return
    from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery

    # 1) Child descent on q176 oversized paragraph ebert2024:sec6:p6 reusing stitch_same_paragraph_neighbors
    sel176, rcpt176 = run_selective_evidence_recovery(
        question="What does limited availability of energy-reporting data weaken, in an analysis of AI regulation?",
        answer_unit="is_blank",
        visible_doc_ids=["ebert2024"],
        visible_node_ids=["ebert2024:sec10:p10"],
        visible_text="Transparency and Accountability;",
        fts_db_path=FTS,
        enable_child_descent_v2=True,
    )
    assert any(s["node_id"] == "ebert2024:sec6:p6:s245" and "transparency and accountability" in s["text"].lower() for s in sel176)
    assert any(s.get("stitched_ids") and "ebert2024:sec6:p6:s244" in s["stitched_ids"] for s in sel176)

    # 2) Bounded table-header v2 on q189 with patterson2021 past index 10
    vis_docs_189 = [f"dummy_doc_{i}" for i in range(12)] + ["patterson2021"]
    sel189, _ = run_selective_evidence_recovery(
        question="What was the US national datacenter average Power Usage Effectiveness (PUE) in 2020?",
        answer_unit="PUE",
        visible_doc_ids=vis_docs_189,
        visible_node_ids=["patterson2021:sec4:p10"],
        visible_text="In 2020, it was 1.59.",
        fts_db_path=FTS,
        enable_table_header_v2=True,
    )
    assert any(s["node_id"] == "patterson2021:sec3:p8" and "US Average" in " ".join(s["text"].split()) for s in sel189)


def test_s_single_newline_native_block_reordering() -> None:
    from wattbot.evidence.post_packer.prioritization import apply_evidence_prioritization
    body = {
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "Question: U.S. electricity water consumption vs AWS WUE?\n[ref_id=talukder2026] water use 1.8 L/kWh\n[ref_id=li2025b] U.S. average electricity water consumption intensity factor 3.14 L/kWh"},
        ]
    }
    out, rcpt = apply_evidence_prioritization(
        body,
        question="Using the reported per-kWh water consumed generating U.S. electricity and AWS WUE, how many times more water is consumed?",
        answer_unit="multiplier",
        mode="reorder_no_duplication",
        top_k_reorder=1,
    )
    assert rcpt["original_blocks_preserved"] is True
    assert rcpt["orig_block_count"] == rcpt["final_block_count"] == 2
    assert out["messages"][1]["content"].find("[ref_id=li2025b]") < out["messages"][1]["content"].find("[ref_id=talukder2026]")
