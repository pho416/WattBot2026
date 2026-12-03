"""Unit tests for Automatic P3 option constructor, 9-question pilot protocol,
q009 compact evidence recall completion, and frozen backbone/compact status.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "outputs/research/cp_full60_stability_prep_20261128"


def test_auto_p3_option_sets_deterministic_and_agnostic():
    opts = json.loads((P / "AUTO_P3_OPTION_SETS.json").read_text(encoding="utf-8"))
    assert opts["paid_calls"] == 0
    assert opts["gold_conditioned_logic_used"] is False
    assert opts["qid_specific_rules_used"] is False
    assert opts["integer_decimal_heuristic_used"] is False
    assert opts["manually_authored_options"] is False
    assert opts["computed_answer_values_in_options"] is False

    for qid in ("q004", "q009", "q029", "q086"):
        oset = opts["option_sets"][qid]
        assert oset["option_count"] >= 3
        for i, o in enumerate(oset["options"]):
            assert o["option_id"].startswith("opt_")
            assert len(o["option_id"]) == 5  # opaque opt_A, opt_B, ...
            assert o["description"]
            assert o["source_ids"]
            assert o["provenance_type"] in (
                "reported_explicit",
                "derived_calculation",
                "qualitative_interpretation",
                "unknown",
            )
            assert "candidate_mapping_offline_only" in o
    # q004 must have both reported_explicit (native_e5) and derived_calculation (b2_candidate)
    q4_provs = {o["provenance_type"] for o in opts["option_sets"]["q004"]["options"]}
    assert "reported_explicit" in q4_provs and "derived_calculation" in q4_provs


def test_auto_p3_options_audit_coverage_and_no_leakage():
    aud = json.loads((P / "AUTO_P3_OPTIONS_AUDIT.json").read_text(encoding="utf-8"))
    assert aud["paid_calls"] == 0
    assert aud["metric_requires_source_and_provenance_compatibility"] is True
    assert aud["overall_manual_coverage_fraction"] == 1.0
    assert aud["overall_no_computed_answer_leakage"] is True
    for qid in ("q009", "q029", "q004", "q086"):
        assert aud["per_question"][qid]["all_manual_covered"] is True
        assert aud["per_question"][qid]["no_computed_answer_leakage"] is True


def test_auto_p3_9q_pilot_protocol_and_frozen_gates():
    proto = json.loads((P / "AUTO_P3_9Q_PILOT_PROTOCOL.json").read_text(encoding="utf-8"))
    assert proto["status"] == "PREPARED_NOT_AUTHORIZED"
    assert proto["paid_calls"] == 0
    assert proto["backbone_policy"] == "exact_e5_early_stop_3votes"
    assert proto["compact_p3_status"] == "PREPARED_NOT_AUTHORIZED"
    assert proto["routing_policy_within_pilot"] == "unconditional_b2_on_all_9_questions"

    cohort = proto["cohort"]
    assert cohort["total_questions"] == 9
    assert cohort["targets_2"] == ["q009", "q029"]
    assert cohort["targets_epistemic_label"] == "exposed_development_cases"
    assert len(cohort["all_controls_7"]) == 7

    # 5 prepared B2 controls verified correct under E5
    ver = proto["prepared_5_b2_controls_verification"]
    assert ver["all_5_correct_under_e5"] is True
    assert len(ver["requests"]) == 5

    # 8 Automatic P3 requests archive hash verified
    prep = proto["prepared_auto_p3_4q_requests"]
    assert prep["request_count"] == 8
    arc = ROOT / prep["archive_path"]
    assert hashlib.sha256(arc.read_bytes()).hexdigest() == prep["archive_sha256"]
    rows = [json.loads(l) for l in gzip.open(arc, "rt", encoding="utf-8")]
    assert len(rows) == 8

    # All 6 frozen gates present
    gates = proto["frozen_acceptance_and_regression_gates"]
    for key in (
        "target_recovery",
        "control_preservation",
        "unnecessary_intervention",
        "harmful_replacement",
        "citation_changes",
        "official_score",
    ):
        assert key in gates

    # Budget consistency (4 separate budgets)
    b = proto["budget_usd"]
    assert Decimal(b["current_committed_incl_q057_and_q009_16k_usd"]) == Decimal("0.110991636")
    for k in (
        "five_b2_controls",
        "automatic_p3_pilot",
        "optional_stability_extension",
        "projected_59_question_execution",
    ):
        assert k in b


def test_q009_compact_recall_completed_and_prerequisites_frozen():
    rec = json.loads((P / "COMPACT_EVIDENCE_RECALL_AUDIT.json").read_text(encoding="utf-8"))
    q9 = rec["per_question"]["q009"]["orderings"]
    assert q9["forward"]["status"] == "ok"
    assert q9["reverse"]["status"] == "ok"
    assert q9["forward"]["source_ids_in_compact"] == q9["forward"]["passages_cited"]
    assert q9["reverse"]["source_ids_in_compact"] == q9["reverse"]["passages_cited"]

    e5 = json.loads((P / "ADAPTIVE_E5_BACKBONE_FROZEN.json").read_text(encoding="utf-8"))
    assert e5["frozen_backbone_policy"] == "exact_e5_early_stop_3votes"
    compact = json.loads((P / "P3_COMPACT_MANIFEST.json").read_text(encoding="utf-8"))
    assert compact["status"] == "PREPARED_NOT_AUTHORIZED"
