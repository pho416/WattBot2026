from decimal import Decimal

from repro.full_development_evaluation.campaign_phasewise_resume import (
    _bind_phasewise_preflight, _rebind_live_preflight_to_phase_hold,
    _canonical_hash, answer_phase_shared_capacity, persist_rebuilt_prompt_schedule,
    phase_reservation_fits, remaining_unique_reservation,
)
import json

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.storage import save


def test_phasewise_shared_capacity_subtracts_campaign_charges():
    effective, fits = phase_reservation_fits("0.748430039", "0.000848888", "0.407232894")
    assert effective == Decimal("0.747581151")
    assert fits is True
    effective, fits = phase_reservation_fits("0.748430039", "0.408081782", "0.580190208")
    assert effective == Decimal("0.340348257")
    assert fits is False


def test_identical_logical_answer_slots_have_one_phase_reservation():
    rows = [
        {"question_id": "q1", "request_sha256": "same", "reserved_usd": "0.01"},
        {"question_id": "q1", "request_sha256": "same", "reserved_usd": "0.01"},
        {"question_id": "q2", "request_sha256": "other", "reserved_usd": "0.02"},
    ]
    entries = [{"candidate": "run_B", "question_id": "q1", "request_hash": "same", "status": "completed"}]
    assert remaining_unique_reservation(rows, entries, "run") == Decimal("0.02")


def test_failed_or_unresolved_answers_do_not_release_reservation():
    rows = [{"question_id": "q1", "request_sha256": "same", "reserved_usd": "0.01"}]
    entries = [{"candidate": "run_B", "question_id": "q1", "request_hash": "same", "status": "failed"}]
    assert remaining_unique_reservation(rows, entries, "run") == Decimal("0.01")


def test_phasewise_preflight_is_bound_after_canonical_executor_patch():
    class Executor:
        _auth_and_live_preflight = staticmethod(lambda _: "stale")
    executor = Executor()
    fresh = lambda _: "fresh"
    _bind_phasewise_preflight(executor, fresh)
    assert executor._auth_and_live_preflight("run") == "fresh"


def test_preflight_rebind_accepts_only_exact_nonspending_phase_hold():
    ledger_key = str(__import__("pathlib").Path("C:/global_budget.json").resolve())
    old = {"hard_cap": "2.00", "working_cap": "1.80", "charged_dollars": "1.05",
        "new_api_calls": 2183, "legacy": [], "accepted_unreconciled_liability_dollars": "0.010526346",
        "campaign_capacity_extensions": {"option_c_6e7b8f003a29": "0.010526346"},
        "phase_reserved_dollars": "0", "remaining_working_dollars": "0.75"}
    current = {**old, "phase_reserved_dollars": "0.4", "remaining_working_dollars": "0.35"}
    live = {"passed": True, "protocol_sha256": "p", "authorization_sha256": "a",
        "shared_budget_receipt": old, "historical_ledger_hashes": {ledger_key: "before"}}
    reservation = {"phase": "answers", "reservation_usd": "0.4", "receipt_sha256": "r"}
    result = _rebind_live_preflight_to_phase_hold(live, current,
        ledger_path="C:/global_budget.json", ledger_sha256="after", reservation=reservation)
    assert result["historical_ledger_hashes"][ledger_key] == "after"
    assert result["phasewise_shared_ledger_rebind"]["charges_changed"] is False
    charged = {**current, "charged_dollars": "1.051"}
    import pytest
    from wattbot.contracts import ContractError
    with pytest.raises(ContractError, match="changed beyond the exact"):
        _rebind_live_preflight_to_phase_hold(live, charged,
            ledger_path="C:/global_budget.json", ledger_sha256="charged", reservation=reservation)


def test_existing_answer_phase_hold_is_counted_for_its_exact_schedule_once(tmp_path):
    import socket
    root = tmp_path
    run = root / "campaign"
    run.mkdir()
    run_id = "option_c_6e7b8f003a29"
    protocol = run / "protocol.json"
    authorization = run / "authorization.json"
    owner = run / "owner.json"
    save(protocol, {"run_id": run_id})
    save(authorization, {"authorized": True, "confirmation_source": "explicit_user_confirmation",
        "campaign_id": run_id, "workspace": str(root), "hard_cap": "2.00",
        "working_cap": "1.95", "protocol_sha256": file_hash(protocol)})
    save(owner, {"schema": 1, "workspace": str(root), "hostname": socket.gethostname(),
        "windows_workers_stopped": True, "windows_workers_will_not_resume_concurrently": True,
        "confirmation_source": "explicit_user_confirmation", "confirmation": "test"})
    shared = SharedBudget.for_workspace(root)
    shared.authorize_single_writer(owner)
    records = [{"question_id": "q1", "request_sha256": "a" * 64, "reserved_usd": "0.40"}]
    schedule = run / "PROMPT_AND_EVIDENCE_LIVE.jsonl"
    save(schedule, {"records": records})
    freeze = run / "PLANNER_FREEZE.json"
    save(freeze, {"frozen": True})
    evidence = {"prompt_schedule_sha256": file_hash(schedule),
        "unique_request_hashes": ["a" * 64], "unique_physical_answer_bodies": 1,
        "planner_freeze_sha256": file_hash(freeze)}
    event = shared.reserve_campaign_phase(run_id=run_id, phase="answers", amount="0.40",
        authorization=authorization, protocol=protocol, evidence_sha256=_canonical_hash(evidence))
    hold = {"campaign_id": run_id, "phase": "answers", "reservation_usd": "0.40",
        "status": "RESERVED_BEFORE_DISPATCH", "evidence": evidence,
        "canonical_reservation_event": event}
    hold["receipt_sha256"] = _canonical_hash(hold)
    save(run / "PHASE_RESERVATION_ANSWERS.json", hold)

    usable, detail = answer_phase_shared_capacity(run, "0.40", records, shared=shared)
    assert usable == Decimal("1.80")
    assert detail["free_capacity_usd"] == "1.40"
    assert detail["phase_hold_usd"] == "0.40"
    assert detail["usable_capacity_usd"] == "1.80"

    import pytest
    from wattbot.contracts import ContractError
    with pytest.raises(ContractError, match="differ from the already reserved schedule"):
        answer_phase_shared_capacity(run, "0.40", [{**records[0], "request_sha256": "b" * 64}], shared=shared)


def test_rebuilt_schedule_preserves_frozen_receipt_when_only_latency_changes(tmp_path):
    run = tmp_path / "campaign"
    run.mkdir()
    save(run / "protocol.json", {"run_id": "resume_test"})
    first = {"records": [{"question_id": "q1", "request_sha256": "a" * 64}],
        "planner_queries_sha256": "b" * 64, "retrieval_seconds": 18.1}
    result1 = persist_rebuilt_prompt_schedule(run, first)
    schedule_path = run / "PROMPT_AND_EVIDENCE_LIVE.jsonl"
    original_hash = file_hash(schedule_path)
    second = {**first, "retrieval_seconds": 49.7}
    result2 = persist_rebuilt_prompt_schedule(run, second)
    assert result1["status"] == "CREATED_FROZEN_SCHEDULE"
    assert result2["status"] == "MATCHED_FROZEN_SCHEDULE"
    assert file_hash(schedule_path) == original_hash
    receipt = json.loads((run / "LIVE_CONTEXT_REBUILD_REVISION_001.json").read_text())
    assert receipt["provider_requests"] == 0
    assert receipt["labels_read"] is False
    assert receipt["retrieval_seconds"] == 49.7


def test_canonical_shared_budget_holds_and_settles_a_phase_atomically(tmp_path):
    root = tmp_path
    run_id = "phase_test_run"
    auth = root / "authorization.json"
    protocol = root / "protocol.json"
    owner = root / "owner.json"
    save(protocol, {"run_id": run_id})
    save(auth, {"authorized": True, "confirmation_source": "explicit_user_confirmation",
        "campaign_id": run_id, "workspace": str(root), "hard_cap": "2.00",
        "working_cap": "1.95", "protocol_sha256": file_hash(protocol)})
    save(owner, {"schema": 1, "workspace": str(root), "hostname": __import__("socket").gethostname(),
        "windows_workers_stopped": True, "windows_workers_will_not_resume_concurrently": True,
        "confirmation_source": "explicit_user_confirmation", "confirmation": "test"})
    budget = SharedBudget.for_workspace(root)
    budget.authorize_single_writer(owner)
    budget.reserve_campaign_phase(run_id=run_id, phase="answers", amount="0.20",
        authorization=auth, protocol=protocol, evidence_sha256="a" * 64)
    assert budget.receipt()["phase_reserved_dollars"] == "0.20"
    assert budget.receipt()["remaining_working_dollars"] == "1.60"

    run_ledger = root / "outputs/research/backbone_api_budget/allocations" / f"canonical_{run_id}" / "global_budget.json"
    run_ledger.parent.mkdir(parents=True)
    save(run_ledger, {"entries": [{"candidate": run_id + "_B", "question_id": "q1",
        "status": "completed", "actual_cost": "0.05"}]})
    budget.settle_campaign_phase(run_id=run_id, phase="answers", reservation_id=f"{run_id}:answers",
        run_budget_ledger=run_ledger, actual_usd="0.05")
    receipt = budget.receipt()
    assert receipt["phase_reserved_dollars"] == "0"
    assert receipt["charged_dollars"] == "0.05"
    assert receipt["remaining_working_dollars"] == "1.75"


def test_phase_reservation_does_not_bypass_unacknowledged_global_failures(tmp_path):
    root = tmp_path
    run_id = "new_phase_run"
    auth = root / "authorization.json"
    protocol = root / "protocol.json"
    owner = root / "owner.json"
    save(protocol, {"run_id": run_id})
    save(auth, {"authorized": True, "confirmation_source": "explicit_user_confirmation",
        "campaign_id": run_id, "workspace": str(root), "hard_cap": "2.00",
        "working_cap": "1.95", "protocol_sha256": file_hash(protocol)})
    save(owner, {"schema": 1, "workspace": str(root), "hostname": __import__("socket").gethostname(),
        "windows_workers_stopped": True, "windows_workers_will_not_resume_concurrently": True,
        "confirmation_source": "explicit_user_confirmation", "confirmation": "test"})
    budget = SharedBudget.for_workspace(root)
    budget.authorize_single_writer(owner)
    failed = {"number": 1, "candidate": "older_run", "question_id": "q_old", "status": "failed",
        "reservation_dollars": "0.01", "request_hash": "b" * 64}
    ledger = json.loads(budget.path.read_text())
    ledger["entries"].append(failed)
    save(budget.path, ledger)
    import pytest
    from wattbot.contracts import ContractError
    with pytest.raises(ContractError, match="Unacknowledged failed SharedBudget"):
        budget.reserve_campaign_phase(run_id=run_id, phase="answers", amount="0.20",
            authorization=auth, protocol=protocol, evidence_sha256="a" * 64)
