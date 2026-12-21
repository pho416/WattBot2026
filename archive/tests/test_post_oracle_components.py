"""Focused unit & contract tests for Post-Oracle Development modules (WP2–WP5)."""
from __future__ import annotations

from pathlib import Path

from wattbot.evidence.post_packer.prioritization import apply_evidence_prioritization
from wattbot.evidence.post_packer.guarded_planner import apply_guarded_planner_repair, validate_repaired_query
from repro.post_oracle.operand_organization import apply_operand_organization
from wattbot.evidence.post_packer.selective_recovery import run_selective_evidence_recovery

ROOT = Path(__file__).resolve().parents[2]
FTS = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"


def test_wp2_preserves_valid_p0_and_blocks_leakage() -> None:
    # Valid multi-query P0 must remain untouched
    qs, rcpt = apply_guarded_planner_repair(
        qid="test1", question="What was the PUE in 2020?", answer_unit="PUE",
        p0_queries=["US datacenter average PUE 2020", "national PUE 2020"],
    )
    assert not rcpt["repair_triggered"]
    assert qs == ["US datacenter average PUE 2020", "national PUE 2020"]

    # Leakage guards must reject boolean answers, speculative numbers, and format-constrained answer substitution
    ok, r1 = validate_repaired_query("False: one figure cannot separate prompt vs output", "True or False: is one figure enough?")
    assert not ok and r1 == "boolean_direct_answer_leakage"
    ok, r2 = validate_repaired_query("ChatGPT energy 3 Wh vs GPT-4o 0.42 Wh", "Compare ChatGPT and GPT-4o query energy")
    assert not ok and "speculative_numeric_leakage" in (r2 or "")
    ok, r3 = validate_repaired_query("electricity generation", "Answer with a noun phrase of at most three words: what causes most water use?")
    assert not ok and r3 == "format_constrained_direct_answer_substitution"

    # Verbatim fallback triggers additive repair preserving original query
    q_verb = "Besides the GPU itself, at which two additional levels does a power-measurement layer capture consumption?"
    qs2, rcpt2 = apply_guarded_planner_repair(
        qid="test2", question=q_verb, answer_unit="is_blank",
        p0_queries=[q_verb],
        candidate_repaired_queries=["power measurement levels GPU node system"],
    )
    assert rcpt2["repair_triggered"]
    assert qs2[0] == q_verb and "power measurement levels GPU node system" in qs2


def test_wp3_selective_recovery_non_evicting_and_bounded() -> None:
    if not FTS.is_file():
        return
    sel, rcpt = run_selective_evidence_recovery(
        question="Two documents report the pre-training energy of the BLOOM model and their figures disagree. By how many megawatt-hours do they differ?",
        answer_unit="MWh",
        visible_doc_ids=["luccioni2025c", "gao2025"],
        visible_node_ids=["luccioni2025c:sec11:p12"],
        visible_text="BLOOM Big Science 520 MWh",
        fts_db_path=FTS,
        recovery_byte_budget=4500,
    )
    assert rcpt["original_evidence_preserved"] is True
    assert rcpt["used_recovery_bytes"] <= 4500
    assert any(s["document_id"] == "gao2025" and "433.2" in s["text"] for s in sel)


def test_wp4_prioritization_preserves_all_blocks_without_duplication() -> None:
    body = {
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "Question: AWS WUE?\n\n[ref_id=docA]\nirrelevant text\n[/ref_id=docA]\n\n[ref_id=amazon2023]\nAWS WUE is 0.18 L/kWh\n[/ref_id=amazon2023]"},
        ]
    }
    out, rcpt = apply_evidence_prioritization(
        body, question="What is AWS WUE?", answer_unit="L/kWh", mode="reorder_no_duplication", top_k_reorder=1,
    )
    assert rcpt["original_blocks_preserved"] is True
    assert rcpt["orig_block_count"] == rcpt["final_block_count"] == 2
    assert out["messages"][1]["content"].find("[ref_id=amazon2023]") < out["messages"][1]["content"].find("[ref_id=docA]")


def test_wp5_operand_organization_non_calculating_and_explicit() -> None:
    body = {
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "[ref_id=li2025b]\nU.S. average electricity water consumption intensity factor is 3.14 L/kWh in 2023.\n[/ref_id=li2025b]\n\n[ref_id=amazon2023]\nAWS data centers reported a WUE of 0.18 L/kWh in 2023.\n[/ref_id=amazon2023]"},
        ]
    }
    out, rcpt = apply_operand_organization(
        body,
        question="Using the reported per-kWh water consumed generating U.S. electricity and AWS WUE, how many times more water is consumed off-site?",
        answer_unit="multiplier",
    )
    assert rcpt["triggered"] is True
    assert rcpt["calculated_final_answer_included"] is False
    assert "17.44" not in out["messages"][1]["content"]
    assert "3.14" in out["messages"][1]["content"] and "0.18" in out["messages"][1]["content"]
