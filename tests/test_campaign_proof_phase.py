from pathlib import Path

from repro.full_development_evaluation.run_campaign_proof import (
    _canonical_hash, offline_preflight, proof_phase_capacity_is_safe,
)


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "outputs/research/full_development_evaluation/paid_runs/option_c_6e7b8f003a29"
LEDGER = ROOT / "outputs/research/backbone_api_budget/allocations/canonical_option_c_6e7b8f003a29/global_budget.json"


def test_p1_targets_only_frozen_bd_abstentions_without_dispatch():
    before = LEDGER.read_bytes()
    result = offline_preflight(RUN)
    after = LEDGER.read_bytes()
    assert result["proof_trigger_question_ids"] == ["q516", "q482", "q220", "q565"]
    assert len(result["first_attempt_request_audits"]) == 4
    assert all(row["serialized_utf8_bytes"] <= 256_000 for row in result["first_attempt_request_audits"])
    assert result["shared_budget_or_provider_called"] is False
    assert result["labels_read_by_this_preflight"] is False
    assert before == after


def test_exact_active_proof_hold_is_counted_once_and_bound_to_campaign():
    evidence = {"frozen": "evidence"}
    amount = "0.580190208"
    authorization = "a" * 64
    protocol = "b" * 64
    reservation = {
        "campaign_id": "option_c_6e7b8f003a29", "phase": "proof",
        "reservation_usd": amount, "status": "RESERVED_BEFORE_DISPATCH",
        "evidence": evidence,
    }
    reservation["receipt_sha256"] = _canonical_hash(reservation)
    event = {"event": "reserved", "reservation_id": "option_c_6e7b8f003a29:proof",
        "run_id": "option_c_6e7b8f003a29", "phase": "proof", "amount_usd": amount,
        "evidence_sha256": _canonical_hash(evidence), "authorization_sha256": authorization,
        "protocol_sha256": protocol}
    shared = {"remaining_working_dollars": "0.121415487", "phase_reserved_dollars": amount}
    args = {"run_id": "option_c_6e7b8f003a29", "amount": amount,
        "authorization_sha256": authorization, "protocol_sha256": protocol}
    assert proof_phase_capacity_is_safe(shared, reservation, event, **args)
    assert not proof_phase_capacity_is_safe(shared, reservation, event,
        **{**args, "run_id": "different_campaign"})
    assert not proof_phase_capacity_is_safe(shared, reservation, event,
        **{**args, "amount": "0.580190209"})
