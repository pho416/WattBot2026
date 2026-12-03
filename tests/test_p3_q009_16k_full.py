"""Unit tests for q009 16K diagnostic run, compact evidence recall audit, and shadow v2 provenance audit."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_q009_16k_dispatcher_completed_no_truncation():
    ledger = json.loads((P / "P3_Q009_16K_EXECUTION_LEDGER.json").read_text(encoding="utf-8"))
    assert ledger["status"] == "completed"
    entries = ledger["entries"]
    assert len(entries) == 2
    for e in entries:
        assert e["status"] == "completed"
        assert e["question_id"] == "q009"
        assert e["finish_reason"] != "length", f"Truncated: {e['ordering']}"
        assert Decimal(e["actual_cost_usd"]) <= Decimal("0.045940736"), f"Cost exceeded reservation: {e['ordering']}"
    # Compact P3 must remain unauthorized
    compact = json.loads((P / "P3_COMPACT_MANIFEST.json").read_text(encoding="utf-8"))
    assert compact["status"] == "PREPARED_NOT_AUTHORIZED"
    # E5 backbone frozen
    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"


def test_q009_16k_evaluation_scorer_recovered():
    ev = json.loads((P / "P3_Q009_16K_EVALUATION_RESULTS.json").read_text(encoding="utf-8"))
    assert ev["ledger_status"] == "completed"
    assert ev["not_equating_gold_agreement_with_semantic_correctness"] is True
    assert ev["justified_ambiguity_is_acceptable_not_recovery"] is True

    q = ev["q009"]
    assert q["conservative_decision"] == "resolve_to_option"
    assert q["conservative_resolved_option_id"] == "opt_jegham_residential_direct"
    assert q["semantic_accurate"] is True
    assert q["scorer_recovered"] is True
    assert q["ordering_consistent_decision_and_option"] is True
    assert len(ev["truncations"]) == 0

    # Total committed must not exceed $0.16
    total = Decimal(ev["total_committed_usd"])
    assert total <= Decimal("0.16"), f"Total committed {total} exceeds cap"


def test_q009_16k_budget_within_cap():
    ev = json.loads((P / "P3_Q009_16K_EVALUATION_RESULTS.json").read_text(encoding="utf-8"))
    cost = Decimal(ev["q009_16k_cost_usd"])
    prior = Decimal(ev["prior_committed_usd"])
    total = Decimal(ev["total_committed_usd"])
    assert total == prior + cost
    assert total <= Decimal("0.16")
    # q057 liability must still be in prior
    assert prior == Decimal("0.107383040")


def test_compact_evidence_recall_audit_all_sources_have_content():
    rec = json.loads((P / "COMPACT_EVIDENCE_RECALL_AUDIT.json").read_text(encoding="utf-8"))
    assert rec["paid_calls"] == 0
    assert rec["source_id_preservation_alone_is_insufficient"] is True
    # For every question with status=ok, all cited sources must have content in compact
    for qid, qa in rec["per_question"].items():
        for ord_name, ord_data in qa.get("orderings", {}).items():
            if ord_data.get("status") != "ok":
                continue
            for passage in ord_data.get("all_passage_results", []):
                assert passage["any_content_present"] is True, (
                    f"{qid}/{ord_name}: source {passage['source_id']} has no content in compact"
                )


def test_shadow_v2_provenance_audit_reports_heuristic_limitation():
    prov = json.loads((P / "SHADOW_V2_PROVENANCE_AUDIT.json").read_text(encoding="utf-8"))
    assert prov["paid_calls"] == 0
    # Must acknowledge heuristic nature
    assert "heuristic" in prov["finding"].lower()
    assert "verbatim" in prov["heuristic_description"]["limitation"].lower() or "cannot" in prov["heuristic_description"]["limitation"].lower()
    # q004 precision on 4 labeled candidates must be 1.0
    q004 = prov["per_question_audit"]["q004"]
    assert q004["status"] == "ok"
    assert q004["precision_on_labeled"] == 1.0
    assert q004["labeled_count"] == 4
    # Trigger must fire for q004 (integer E5=40 + B2 has derived calcs)
    assert q004["e5_trigger_fires"] is True
    # q009 trigger must NOT fire (E5 is a range, not integer)
    q009 = prov["per_question_audit"]["q009"]
    assert q009["e5_trigger_fires"] is False
