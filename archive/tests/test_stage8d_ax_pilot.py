from pathlib import Path
import importlib.util
import pytest

ROOT = Path(__file__).parents[2]
SPEC = importlib.util.spec_from_file_location("stage8d_ax_six_pilot", ROOT / "archive/repro/stage8d/ax_six_pilot.py")
ax = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ax)


def test_deterministic_six_question_selection_uses_frozen_manifest():
    receipt, questions = ax.build_selection_receipt()
    assert receipt["source_cohort_sha256"] == ax.EXPECTED_COHORT_SHA256
    assert receipt["final_ordered_question_ids"] == ["q153", "q014", "q416", "q057", "q082", "q434"]
    assert len(questions) == 6
    assert receipt["labels_or_answer_values_read_for_selection"] is False


def test_selection_is_reproducible_and_excludes_exposed_ids():
    import json
    cohort = json.loads((ax.V19 / "PROPOSED_NATIVE_AB_COHORT.json").read_text(encoding="utf-8"))
    seed1, pool1, picked1 = ax.select_fresh_questions(cohort["questions"], ax.EXPECTED_COHORT_SHA256)
    seed2, pool2, picked2 = ax.select_fresh_questions(cohort["questions"], ax.EXPECTED_COHORT_SHA256)
    assert (seed1, pool1, picked1) == (seed2, pool2, picked2)
    assert set(picked1).isdisjoint({"q153", "q014", "q416"})
    assert len(pool1) == 24


def test_cost_envelope_covers_minimum_reuse_and_full_call_ceiling():
    minimum = ax.validate_cost_envelope(3, 9)
    maximum = ax.validate_cost_envelope(6, 12)
    assert minimum["forecast_with_margin_usd"].rstrip("0").rstrip(".") == "0.199705536"
    assert maximum["forecast_with_margin_usd"].rstrip("0").rstrip(".") == "0.276787584"


def test_offline_dry_run_exercises_exact_12_mock_slots_with_restart_safety():
    receipt, questions = ax.build_selection_receipt()
    reusable = [{"question_id": qid, "A_reusable": True} for qid in ax.DIAGNOSTIC_IDS]
    result = ax._mock_dry_run(questions, reusable, 12)
    assert result["questions_processed"] == 6
    assert result["provider_calls"] == 0
    assert result["new_request_slots_exercised"] == 12
    assert result["duplicate_dispatches_after_resume"] == 0
    assert result["actual_predictions_created"] == 0


def test_paid_mode_routes_only_to_explicit_run_executor(monkeypatch, capsys, tmp_path):
    called = []
    monkeypatch.setattr(ax, "run_paid", lambda path: called.append(path) or {
        "run_id": "mock-run", "run_dir": str(path), "questions": [{"id": "q1"}],
        "ledger": {"calls": 0, "actual_cost": "0"}, "freeze": {"mocked": True}})
    assert ax.main(["--paid-run-dir", str(tmp_path)]) == 0
    assert called == [tmp_path.resolve()]
    assert '"status": "PREDICTIONS_FROZEN"' in capsys.readouterr().out


def test_a_x_prompt_difference_is_confined_to_evidence_region():
    a = {"system": "unchanged-system", "prompt": "Question Q\nEvidence: dense passage\nReturn schema"}
    x = {"system": "unchanged-system", "prompt": "Question Q\nEvidence: dense passage plus authenticated addition\nReturn schema"}
    ax.validate_evidence_only_prompt_change(a, x, "dense passage", "dense passage plus authenticated addition")
    x_bad = dict(x, prompt=x["prompt"].replace("Question Q", "Question Q; answer briefly"))
    with pytest.raises(ax.PilotError, match="outside the evidence region"):
        ax.validate_evidence_only_prompt_change(a, x_bad, "dense passage", "dense passage plus authenticated addition")


def test_budget_guard_stops_before_unsafe_mock_request_and_blocks_retries():
    budget = ax.DryRunBudget("0.01", 18)
    assert budget.reserve_before_dispatch("q1:A", "0.008") is True
    budget.mark_completed("q1:A")
    assert budget.reserve_before_dispatch("q1:A", "0.008") is False
    with pytest.raises(ax.PilotError, match="INSUFFICIENT_BUDGET"):
        budget.reserve_before_dispatch("q1:X", "0.003")
    assert "q1:X" not in budget.slots


def test_adopted_route_receipt_keeps_original_expiry_and_rebinds_protocol(tmp_path):
    from dataclasses import asdict
    from datetime import datetime, timedelta, timezone
    from wattbot.common import digest, file_hash
    from wattbot_research.strong_native_kohaku import PinnedEndpointLimit

    limit = PinnedEndpointLimit("deepseek/deepseek-v4.1-flash-1017", "0.07", "0.60",
        100000, max_output_tokens=512, max_request_bytes=50000,
        deadline_seconds=120, provider_only=("wafer",))
    endpoint_data = {"id": limit.model, "endpoints": [{"status": 0, "tag": "wafer",
        "provider_name": "Wafer", "context_length": 100000, "max_completion_tokens": 4096,
        "supported_parameters": ["max_tokens", "reasoning"],
        "pricing": {"prompt": "0.00000005", "completion": "0.0000005"}}]}
    issued = datetime.now(timezone.utc)
    expires = issued + timedelta(minutes=10)
    previous_protocol_path = tmp_path / "previous-protocol.json"
    previous_protocol_path.write_text('{"run_id":"same-run"}', encoding="utf-8")
    previous_route_path = tmp_path / "previous-route.json"
    previous_route = {"schema": "openrouter-run-route-verification-v1", "run_id": "same-run",
        "protocol_sha256": file_hash(previous_protocol_path), "model": limit.model,
        "provider_only": ["wafer"], "no_provider_fallback": True,
        "verified_at_utc": issued.isoformat().replace("+00:00", "Z"),
        "expires_at_utc": expires.isoformat().replace("+00:00", "Z"),
        "endpoint_metadata_sha256": ax.canonical_digest(endpoint_data), "endpoint_metadata": endpoint_data}
    ax.write_immutable_json(previous_route_path, previous_route)
    current_protocol = {"run_id": "same-run", "model": limit.model, "provider_only": ["wafer"],
        "allow_fallbacks": False, "limits": {"planner": asdict(limit), "answer": asdict(limit)}}
    adopted = ax._adopt_live_route_receipt(previous_route_path, previous_protocol_path,
        current_protocol, "new-protocol-lock")
    assert adopted["protocol_sha256"] == "new-protocol-lock"
    assert adopted["endpoint_metadata_sha256"] == digest(endpoint_data)
    assert adopted["expires_at_utc"] == previous_route["expires_at_utc"]
    assert adopted["adopted_from_route_receipt_sha256"] == file_hash(previous_route_path)

