"""Run-bound phasewise budget gate for the resumed Option C campaign.

This controller adds no provider transport and no answer semantics.  It keeps
the frozen RunBudget as the per-request reservation ledger and treats the
canonical SharedBudget's current remaining capacity as a second ceiling.  A
complete phase envelope is frozen before the phase; immediately before each
new physical request, the controller rechecks that the remaining phase
reservation plus all already-settled campaign charges still fit current
SharedBudget headroom.  This is safe only under the campaign's explicit
single-writer receipt.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.generation.api_budget import SharedBudget, money
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save
from wattbot.native import campaign_runner as campaign
from wattbot.native import campaign_phases as phases
from wattbot.native import campaign_resume as resume


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_once(path, value):
    path = Path(path)
    if path.exists():
        if read(path) != value:
            raise ContractError(f"Immutable phasewise receipt differs: {path.name}")
        return
    save(path, value)


def _active_amendment_path(run):
    run = Path(run)
    for name in ("EXECUTION_AMENDMENT_014.json", "EXECUTION_AMENDMENT_013.json", "EXECUTION_AMENDMENT_012.json", "EXECUTION_AMENDMENT_011.json", "EXECUTION_AMENDMENT_010.json", "EXECUTION_AMENDMENT_009.json",
                 "EXECUTION_AMENDMENT_008.json", "EXECUTION_AMENDMENT_006.json"):
        path = run / name
        if path.is_file():
            return path
    raise ContractError("No active phasewise campaign amendment exists")


def _canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()).hexdigest()


def answer_phase_shared_capacity(run, required, prompt_records, shared=None):
    """Return capacity usable by this exact answer phase, including its own hold.

    SharedBudget.remaining_working_dollars is net of all active reservations.
    When this campaign already holds the exact frozen answer schedule, that
    hold is capacity for this phase and must not be subtracted a second time.
    The hold is credited only after binding its immutable receipt, schedule,
    planner freeze and canonical reserved event.
    """
    run = Path(run).resolve()
    required = money(required)
    shared = shared or SharedBudget.for_workspace(ROOT)
    receipt = shared.receipt()
    free = money(receipt["remaining_working_dollars"])
    hold_path = run / "PHASE_RESERVATION_ANSWERS.json"
    if not hold_path.is_file():
        return free, {"active_hold": False, "free_capacity_usd": str(free),
            "phase_hold_usd": "0", "usable_capacity_usd": str(free)}
    hold = read(hold_path)
    run_id = read(run / "protocol.json")["run_id"]
    schedule_path = run / "PROMPT_AND_EVIDENCE_LIVE.jsonl"
    if (hold.get("campaign_id") != run_id or hold.get("phase") != "answers" or
            hold.get("status") != "RESERVED_BEFORE_DISPATCH" or
            hold.get("receipt_sha256") != _canonical_hash(
                {k: v for k, v in hold.items() if k != "receipt_sha256"}) or
            not schedule_path.is_file() or
            file_hash(schedule_path) != hold.get("evidence", {}).get("prompt_schedule_sha256")):
        raise ContractError("Existing answer phase hold is not bound to the frozen request schedule")
    schedule = read(schedule_path)
    if schedule.get("records") != prompt_records:
        raise ContractError("Rebuilt answer requests differ from the already reserved schedule")
    unique = {(row["question_id"], row["request_sha256"]): row for row in prompt_records}
    evidence = hold["evidence"]
    if (sorted({key[1] for key in unique}) != evidence.get("unique_request_hashes") or
            len(unique) != evidence.get("unique_physical_answer_bodies") or
            evidence.get("planner_freeze_sha256") != file_hash(run / "PLANNER_FREEZE.json")):
        raise ContractError("Existing answer hold does not cover the rebuilt request bodies")
    amount = money(hold["reservation_usd"])
    events = [event for event in shared._read().get("phase_events", [])
        if event.get("reservation_id") == f"{run_id}:answers" and event.get("event") == "reserved"]
    settled = any(event.get("reservation_id") == f"{run_id}:answers" and event.get("event") == "settled"
        for event in shared._read().get("phase_events", []))
    if (len(events) != 1 or settled or events[0].get("amount_usd") != str(amount) or
            events[0].get("evidence_sha256") != _canonical_hash(evidence) or
            events[0].get("authorization_sha256") != file_hash(run / "authorization.json") or
            events[0].get("protocol_sha256") != file_hash(run / "protocol.json") or amount < required):
        raise ContractError("Canonical active answer-phase reservation does not cover this schedule")
    usable = free + amount
    return usable, {"active_hold": True, "free_capacity_usd": str(free),
        "phase_hold_usd": str(amount), "usable_capacity_usd": str(usable),
        "phase_reservation_receipt_sha256": hold["receipt_sha256"]}


def persist_rebuilt_prompt_schedule(run, payload):
    """Preserve the frozen request schedule while auditing fresh local rebuilds.

    Retrieval latency is diagnostic metadata, not part of request identity. A
    resume may take a different number of seconds; that must not rewrite or
    invalidate an otherwise byte-identical frozen schedule.
    """
    run = Path(run).resolve()
    target = run / "PROMPT_AND_EVIDENCE_LIVE.jsonl"
    if not target.exists():
        write_once(target, payload)
        return {"status": "CREATED_FROZEN_SCHEDULE", "schedule_sha256": file_hash(target)}
    prior = read(target)
    comparable_prior = {k: v for k, v in prior.items() if k != "retrieval_seconds"}
    comparable_new = {k: v for k, v in payload.items() if k != "retrieval_seconds"}
    if comparable_prior != comparable_new:
        raise ContractError("Rebuilt native request schedule differs from the frozen schedule")
    revisions = sorted(run.glob("LIVE_CONTEXT_REBUILD_REVISION_*.json"))
    number = len(revisions) + 1
    receipt = {"schema": "option-c-live-context-rebuild-validation-v1",
        "campaign_id": read(run / "protocol.json")["run_id"],
        "revision": number, "frozen_schedule_sha256": file_hash(target),
        "frozen_request_records_sha256": _canonical_hash(prior["records"]),
        "rebuilt_request_records_sha256": _canonical_hash(payload["records"]),
        "retrieval_seconds": payload.get("retrieval_seconds"),
        "labels_read": False, "provider_requests": 0,
        "validated_at_utc": datetime.now(timezone.utc).isoformat()}
    receipt["receipt_sha256"] = _canonical_hash(receipt)
    write_once(run / f"LIVE_CONTEXT_REBUILD_REVISION_{number:03d}.json", receipt)
    return {"status": "MATCHED_FROZEN_SCHEDULE", "schedule_sha256": file_hash(target),
        "rebuild_receipt_sha256": receipt["receipt_sha256"]}


def _bind_phasewise_preflight(executor, live_preflight):
    """Install the final preflight hook after any canonical executor patch."""
    executor._auth_and_live_preflight = live_preflight
    return executor


def assert_shared_dispatch_eligible(run: Path):
    """Preflight blocker before appending run amendments or making provider GETs."""
    run = Path(run).resolve()
    shared = SharedBudget.for_workspace(ROOT)
    data = shared._read()
    failed = shared.unaccepted_failed_entries()
    reserved = [e for e in data["entries"] if e["status"] == "reserved"]
    if failed:
        identifiers = ", ".join(f"#{e['number']} {e['candidate']} {e['question_id']}" for e in failed)
        raise ContractError("Unaccepted failed SharedBudget requests require reconciliation or exact operator disposition: " + identifiers)
    if reserved:
        identifiers = ", ".join(f"#{e['number']} {e['candidate']} {e['question_id']}" for e in reserved)
        raise ContractError("In-flight SharedBudget reservations require reconciliation: " + identifiers)
    return {"shared_ledger_sha256": file_hash(shared.path),
        "remaining_working_dollars": shared.receipt()["remaining_working_dollars"],
        "failed_entries": len([e for e in data["entries"] if e["status"] == "failed"]),
        "accepted_unreconciled_entries": len([e for e in data.get("failure_dispositions", [])
            if e.get("disposition") == "ACCEPTED_UNRECONCILED"]),
        "in_flight_entries": 0,
        "campaign_id": read(run / "protocol.json")["run_id"]}


def prepare_amendment(run: Path):
    run = Path(run).resolve()
    protocol_path = run / "protocol.json"
    protocol = read(protocol_path)
    auth_path = run / "authorization.json"
    prior = run / "EXECUTION_AMENDMENT_005.json"
    if not prior.is_file() or file_hash(prior) != "37399a601ca657ac974f943c0a17e731841a2b91dd8fbdce450f056b94bab2de":
        raise ContractError("Append-only amendment chain does not match the frozen table-screen correction")
    source = ROOT / "src/wattbot/native/campaign_phases.py"
    old_expected = protocol["source_hashes"].get(str(source.resolve()))
    old_actual = read(prior).get("changed_source_sha256")
    if old_actual != file_hash(source) or not old_expected:
        raise ContractError("Table-screen source is not the exact amendment-005 version")
    budget_source = ROOT / "src/wattbot/generation/api_budget.py"
    budget_original = protocol["source_hashes"].get(str(budget_source.resolve()))
    if not budget_original:
        raise ContractError("Canonical SharedBudget source lacks a frozen protocol hash")
    target = run / "EXECUTION_AMENDMENT_006.json"
    budget_source_hash = file_hash(budget_source)
    # Amendment 011 versions the verified active-answer-hold accounting fix.
    # Reuse it only when every changed source and frozen campaign identity match.
    target10 = run / "EXECUTION_AMENDMENT_010.json"
    target11 = run / "EXECUTION_AMENDMENT_011.json"
    executor_source = ROOT / "src/wattbot/native/bd_executor.py"
    if target10.is_file():
        amendment10 = read(target10)
        if target11.exists():
            amendment11 = read(target11)
            if (amendment11.get("previous_amendment_sha256") != file_hash(target10) or
                    amendment11.get("protocol_sha256") != file_hash(protocol_path) or
                    amendment11.get("authorization_sha256") != file_hash(auth_path) or
                    amendment11.get("campaign_phases_sha256") != file_hash(source) or
                    amendment11.get("budget_source_sha256") != budget_source_hash or
                    amendment11.get("labels_read") is not False or
                    amendment11.get("provider_requests_before_amendment") != 24):
                raise ContractError("Existing amendment 011 does not authenticate the answer-hold accounting repair")
            if amendment11.get("receipt_sha256") == _canonical_hash(
                    {k: v for k, v in amendment11.items() if k != "receipt_sha256"}):
                return amendment11
            target12 = run / "EXECUTION_AMENDMENT_012.json"
            if target12.exists():
                amendment12 = read(target12)
                if (amendment12.get("previous_amendment_sha256") != file_hash(target11) or
                        amendment12.get("protocol_sha256") != file_hash(protocol_path) or
                        amendment12.get("authorization_sha256") != file_hash(auth_path) or
                        amendment12.get("campaign_phases_sha256") != file_hash(source) or
                        amendment12.get("budget_source_sha256") != budget_source_hash or
                        amendment12.get("receipt_sha256") != _canonical_hash(
                            {k: v for k, v in amendment12.items() if k != "receipt_sha256"})):
                    raise ContractError("Existing amendment 012 does not repair the invalid amendment seal")
                target13 = run / "EXECUTION_AMENDMENT_013.json"
                if target13.exists():
                    amendment13 = read(target13)
                    if (amendment13.get("previous_amendment_sha256") != file_hash(target12) or
                            amendment13.get("protocol_sha256") != file_hash(protocol_path) or
                            amendment13.get("authorization_sha256") != file_hash(auth_path) or
                            amendment13.get("receipt_sha256") != _canonical_hash(
                                {k: v for k, v in amendment13.items() if k != "receipt_sha256"})):
                        raise ContractError("Existing amendment 013 does not authenticate resume idempotency fix")
                    target14 = run / "EXECUTION_AMENDMENT_014.json"
                    if target14.exists():
                        amendment14 = read(target14)
                        if (amendment14.get("previous_amendment_sha256") != file_hash(target13) or
                                amendment14.get("controller_sha256") != file_hash(Path(__file__).resolve()) or
                                amendment14.get("answer_budget_source_sha256") != file_hash(executor_source) or
                                amendment14.get("receipt_sha256") != _canonical_hash(
                                    {k: v for k, v in amendment14.items() if k != "receipt_sha256"})):
                            raise ContractError("Existing amendment 014 does not authenticate phase-headroom reporting")
                        return amendment14
                    if (amendment13.get("controller_sha256") == file_hash(Path(__file__).resolve()) and
                            amendment13.get("answer_budget_source_sha256") == file_hash(executor_source)):
                        return amendment13
                    amended = {k: v for k, v in amendment13.items() if k != "receipt_sha256"}
                    amended.update({"schema": "option-c-phasewise-answer-capacity-reporting-v1",
                        "previous_amendment_sha256": file_hash(target13),
                        "supersedes_amendment_013_sha256": file_hash(target13),
                        "controller_sha256": file_hash(Path(__file__).resolve()),
                        "answer_budget_source_sha256": file_hash(executor_source),
                        "repair": "Record phase-usable pre-reservation capacity in the frozen schedule receipt so a resume with an active hold is idempotent; preserve the actual free-after-hold balance in the separate SharedBudget receipt.",
                        "scientific_semantics_changed": False,
                        "labels_read": False,
                        "provider_requests_before_amendment": 24,
                        "created_at_utc": datetime.now(timezone.utc).isoformat()})
                    amended.pop("receipt_sha256", None)
                    amended["receipt_sha256"] = _canonical_hash(amended)
                    write_once(target14, amended)
                    return amended
                if (amendment12.get("controller_sha256") == file_hash(Path(__file__).resolve()) and
                        amendment12.get("answer_budget_source_sha256") == file_hash(executor_source)):
                    return amendment12
                amended = {k: v for k, v in amendment12.items() if k != "receipt_sha256"}
                amended.update({"schema": "option-c-phasewise-deterministic-schedule-resume-v1",
                    "previous_amendment_sha256": file_hash(target12),
                    "supersedes_amendment_012_sha256": file_hash(target12),
                    "controller_sha256": file_hash(Path(__file__).resolve()),
                    "answer_budget_source_path": str(executor_source.resolve()),
                    "answer_budget_source_sha256": file_hash(executor_source),
                    "repair": "Reuse the immutable request schedule when deterministic request identities match; append local retrieval latency separately so a resume does not conflict on timing metadata.",
                    "scientific_semantics_changed": False,
                    "labels_read": False,
                    "provider_requests_before_amendment": 24,
                    "created_at_utc": datetime.now(timezone.utc).isoformat()})
                amended.pop("receipt_sha256", None)
                amended["receipt_sha256"] = _canonical_hash(amended)
                write_once(target13, amended)
                return amended
            repaired = {k: v for k, v in amendment11.items() if k != "receipt_sha256"}
            repaired.update({"schema": "option-c-phasewise-amendment-receipt-seal-repair-v1",
                "previous_amendment_sha256": file_hash(target11),
                "supersedes_amendment_011_sha256": file_hash(target11),
                "controller_sha256": file_hash(Path(__file__).resolve()),
                "answer_budget_source_sha256": file_hash(executor_source),
                "repair": "Preserve amendment 011; append a correctly self-sealed successor because amendment 011 included its predecessor seal in the new seal input.",
                "scientific_semantics_changed": False,
                "labels_read": False,
                "provider_requests_before_amendment": 24,
                "created_at_utc": datetime.now(timezone.utc).isoformat()})
            repaired.pop("receipt_sha256", None)
            repaired["receipt_sha256"] = _canonical_hash(repaired)
            write_once(target12, repaired)
            return repaired
        if amendment10.get("controller_sha256") != file_hash(Path(__file__).resolve()):
            if (amendment10.get("protocol_sha256") != file_hash(protocol_path) or
                    amendment10.get("authorization_sha256") != file_hash(auth_path) or
                    amendment10.get("campaign_phases_sha256") != file_hash(source) or
                    amendment10.get("budget_source_sha256") != budget_source_hash or
                    amendment10.get("labels_read") is not False or
                    amendment10.get("provider_requests_before_amendment") != 24):
                raise ContractError("Amendment 010 no longer authenticates the frozen campaign")
            payload = {**amendment10,
                "schema": "option-c-phasewise-existing-answer-hold-accounting-v1",
                "previous_amendment_sha256": file_hash(target10),
                "supersedes_amendment_010_sha256": file_hash(target10),
                "controller_sha256": file_hash(Path(__file__).resolve()),
                "answer_budget_source_path": str(executor_source.resolve()),
                "answer_budget_source_original_protocol_sha256": protocol["source_hashes"].get(
                    str(executor_source.resolve())),
                "answer_budget_source_sha256": file_hash(executor_source),
                "repair": "Recognize an already reserved answer-phase envelope as capacity for its exact frozen schedule; do not compare it against free capacity after subtracting that same hold.",
                "scientific_semantics_changed": False,
                "labels_read": False,
                "provider_requests_before_amendment": 24,
                "created_at_utc": datetime.now(timezone.utc).isoformat()}
            payload.pop("receipt_sha256", None)
            payload["receipt_sha256"] = _canonical_hash(payload)
            write_once(target11, payload)
            return payload
    if target.exists():
        amendment6 = read(target)
        if (amendment6.get("previous_amendment_sha256") != file_hash(prior) or
                amendment6.get("protocol_sha256") != file_hash(protocol_path) or
                amendment6.get("authorization_sha256") != file_hash(auth_path) or
                amendment6.get("campaign_phases_sha256") != file_hash(source) or
                amendment6.get("budget_source_sha256") != budget_source_hash or
                amendment6.get("labels_read") is not False or
                amendment6.get("provider_requests_before_amendment") != 24):
            raise ContractError("Existing phasewise amendment does not authenticate this continuation")
        if amendment6.get("controller_sha256") == file_hash(Path(__file__).resolve()):
            amendment = amendment6
        else:
            # Amendment 006 remains immutable. This follow-on records a
            # runtime hook-order defect found before answer dispatch: the
            # canonical runner overwrote the phasewise route/credit refresh.
            target8 = run / "EXECUTION_AMENDMENT_008.json"
            prior7 = run / "EXECUTION_AMENDMENT_007.json"
            if not prior7.is_file():
                raise ContractError("Permanent timeout-disposition amendment 007 is required")
            if target8.exists():
                amendment8 = read(target8)
                if (amendment8.get("previous_amendment_sha256") != file_hash(prior7) or
                        amendment8.get("supersedes_amendment_006_sha256") != file_hash(target) or
                        amendment8.get("protocol_sha256") != file_hash(protocol_path) or
                        amendment8.get("authorization_sha256") != file_hash(auth_path) or
                        amendment8.get("campaign_phases_sha256") != file_hash(source) or
                        amendment8.get("budget_source_sha256") != budget_source_hash or
                        amendment8.get("labels_read") is not False):
                    raise ContractError("Existing amendment 008 does not authenticate the executor hook repair")
                if amendment8.get("controller_sha256") == file_hash(Path(__file__).resolve()):
                    amendment = amendment8
                else:
                    target9 = run / "EXECUTION_AMENDMENT_009.json"
                    if target9.exists():
                        amendment9 = read(target9)
                        if (amendment9.get("previous_amendment_sha256") != file_hash(target8) or
                                amendment9.get("protocol_sha256") != file_hash(protocol_path) or
                                amendment9.get("authorization_sha256") != file_hash(auth_path) or
                                amendment9.get("campaign_phases_sha256") != file_hash(source) or
                                amendment9.get("budget_source_sha256") != budget_source_hash or
                                amendment9.get("labels_read") is not False):
                            raise ContractError("Existing amendment 009 does not authenticate phase-hold rebinding")
                        if amendment9.get("controller_sha256") == file_hash(Path(__file__).resolve()):
                            amendment = amendment9
                        else:
                            target10 = run / "EXECUTION_AMENDMENT_010.json"
                            if target10.exists():
                                amendment = read(target10)
                                if (amendment.get("previous_amendment_sha256") != file_hash(target9) or
                                        amendment.get("controller_sha256") != file_hash(Path(__file__).resolve()) or
                                        amendment.get("protocol_sha256") != file_hash(protocol_path) or
                                        amendment.get("authorization_sha256") != file_hash(auth_path) or
                                        amendment.get("campaign_phases_sha256") != file_hash(source) or
                                        amendment.get("budget_source_sha256") != budget_source_hash or
                                        amendment.get("labels_read") is not False):
                                    raise ContractError("Existing amendment 010 does not authenticate credential propagation")
                            else:
                                amendment = {**amendment9,
                                    "schema": "option-c-phasewise-resume-credential-propagation-v1",
                                    "previous_amendment_sha256": file_hash(target9),
                                    "supersedes_amendment_009_sha256": file_hash(target9),
                                    "controller_sha256": file_hash(Path(__file__).resolve()),
                                    "repair": "Load the authenticated OpenRouter environment in the fresh resume process before reusing the still-fresh route receipt and active phase hold.",
                                    "scientific_semantics_changed": False,
                                    "created_at_utc": datetime.now(timezone.utc).isoformat()}
                                amendment["receipt_sha256"] = _canonical_hash(
                                    {k: v for k, v in amendment.items() if k != "receipt_sha256"})
                                write_once(target10, amendment)
                    else:
                        amendment = {**amendment8,
                            "schema": "option-c-phasewise-preflight-ledger-rebind-v1",
                            "previous_amendment_sha256": file_hash(target8),
                            "supersedes_amendment_008_sha256": file_hash(target8),
                            "controller_sha256": file_hash(Path(__file__).resolve()),
                            "repair": "Append a preflight snapshot revision after the exact non-spending answer-phase reservation so RunBudget does not confuse an authorized SharedBudget hold with changed historical liabilities.",
                            "scientific_semantics_changed": False,
                            "created_at_utc": datetime.now(timezone.utc).isoformat()}
                        amendment["receipt_sha256"] = _canonical_hash(
                            {k: v for k, v in amendment.items() if k != "receipt_sha256"})
                        write_once(target9, amendment)
            else:
                amendment = {
                    "schema": "option-c-phasewise-preflight-hook-order-v1",
                    "campaign_id": protocol["run_id"],
                    "previous_amendment_sha256": file_hash(prior7),
                    "supersedes_amendment_006_sha256": file_hash(target),
                    "budget_disposition_amendment_sha256": file_hash(prior7),
                    "protocol_sha256": file_hash(protocol_path),
                    "authorization_sha256": file_hash(auth_path),
                    "campaign_phases_path": str(source.resolve()),
                    "campaign_phases_original_protocol_sha256": old_expected,
                    "campaign_phases_sha256": file_hash(source),
                    "budget_source_path": str(budget_source.resolve()),
                    "budget_source_original_protocol_sha256": budget_original,
                    "budget_source_sha256": budget_source_hash,
                    "controller_path": str(Path(__file__).resolve()),
                    "controller_sha256": file_hash(Path(__file__).resolve()),
                    "repair": "Apply the run-scoped fresh route/credit preflight after the canonical patch_executor returns, because that wrapper overwrites the earlier module-level hook.",
                    "scientific_semantics_changed": False,
                    "provider_requests_before_amendment": 24,
                    "labels_read": False,
                    "candidate_changed": False,
                    "created_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                amendment["receipt_sha256"] = _canonical_hash(amendment)
                write_once(target8, amendment)
    else:
        payload = {
            "schema": "option-c-phasewise-shared-capacity-v1",
            "campaign_id": protocol["run_id"],
            "previous_amendment_sha256": file_hash(prior),
            "protocol_sha256": file_hash(protocol_path),
            "authorization_sha256": file_hash(auth_path),
            "campaign_phases_path": str(source.resolve()),
            "campaign_phases_original_protocol_sha256": old_expected,
            "campaign_phases_sha256": file_hash(source),
            "budget_source_path": str(budget_source.resolve()),
            "budget_source_original_protocol_sha256": budget_original,
            "budget_source_sha256": budget_source_hash,
            "controller_path": str(Path(__file__).resolve()),
            "controller_sha256": file_hash(Path(__file__).resolve()),
            "cause": "The frozen full-campaign reservation does not fit current SharedBudget, while each request remains independently worst-case-reserved by RunBudget.",
            "policy": "Reserve each complete execution phase prospectively in an append-only run receipt; recheck SharedBudget headroom before every physical request after subtracting all campaign actuals and unresolved liabilities. Settle a completed phase to authenticated RunBudget charges before reserving the next phase.",
            "shared_budget_hard_cap_unchanged": "2.00",
            "shared_budget_working_cap_unchanged": "1.80",
            "campaign_hard_cap_unchanged": "2.00",
            "campaign_working_cap_unchanged": "1.95",
            "shared_budget_capacity_extension": False,
            "single_writer_receipt_sha256": file_hash(run / "ownership_receipt.json"),
            "provider_requests_before_amendment": 24,
            "labels_read": False,
            "candidate_changed": False,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        payload["receipt_sha256"] = _canonical_hash(payload)
        write_once(target, payload)
        amendment = payload
    if amendment.get("controller_sha256") != file_hash(Path(__file__).resolve()):
        raise ContractError("Phase controller source changed after amendment freeze")
    return amendment


def _append_fidelity_revision(run: Path):
    run = Path(run).resolve()
    base_path = run / "FIDELITY_RECEIPT.json"
    base = read(base_path)
    if base.get("all_fidelity_gates_passed") is not True or any(
            base.get("gates", {}).get(str(n)) != "passed" for n in range(1, 5)):
        raise ContractError("Frozen source-fidelity gates are not passed")
    sources = dict(base["source_hashes"])
    phase_path = ROOT / "src/wattbot/native/campaign_phases.py"
    budget_path = ROOT / "src/wattbot/generation/api_budget.py"
    answer_budget_path = ROOT / "src/wattbot/native/bd_executor.py"
    sources[str(phase_path.resolve())] = file_hash(phase_path)
    sources[str(budget_path.resolve())] = file_hash(budget_path)
    sources[str(answer_budget_path.resolve())] = file_hash(answer_budget_path)
    sources[str(Path(__file__).resolve())] = file_hash(Path(__file__).resolve())
    # Every other source remains byte-identical to the frozen receipt.
    for path, digest in sources.items():
        if file_hash(Path(path)) != digest:
            raise ContractError(f"Authenticated source changed: {path}")
    prior_revisions = sorted(run.glob("FIDELITY_RECEIPT_REVISION_*.json"))
    expected_number = len(prior_revisions) + 1
    target = run / f"FIDELITY_RECEIPT_REVISION_{expected_number:03d}.json"
    active_amendment = _active_amendment_path(run)
    payload = {**base, "revision": expected_number,
        "supersedes_receipt_sha256": file_hash(prior_revisions[-1] if prior_revisions else base_path),
        "source_hashes": sources,
        "phasewise_amendment_sha256": file_hash(active_amendment)}
    write_once(target, payload)
    return target


def _install_source_verifier(run: Path, amendment):
    import wattbot.native.submission_run as submission
    original = submission.verify_sources
    protocol = read(run / "protocol.json")
    changed = amendment["campaign_phases_path"]
    frozen_hash = amendment["campaign_phases_original_protocol_sha256"]
    expected_current = amendment["campaign_phases_sha256"]
    budget_path = amendment["budget_source_path"]
    budget_frozen = amendment["budget_source_original_protocol_sha256"]
    budget_current = amendment["budget_source_sha256"]
    amendment_path = _active_amendment_path(run)
    controller_path = Path(__file__).resolve()
    controller_hash = amendment["controller_sha256"]
    answer_budget_path = amendment.get("answer_budget_source_path")
    answer_budget_hash = amendment.get("answer_budget_source_sha256")

    def verify(p):
        if (file_hash(run / "protocol.json") != amendment["protocol_sha256"] or
                file_hash(run / "authorization.json") != amendment["authorization_sha256"] or
                read(amendment_path) != amendment or
                amendment.get("receipt_sha256") != _canonical_hash(
                    {k: v for k, v in amendment.items() if k != "receipt_sha256"}) or
                file_hash(controller_path) != controller_hash or
                file_hash(Path(changed)) != expected_current or
                file_hash(Path(budget_path)) != budget_current or
                (answer_budget_path and file_hash(Path(answer_budget_path)) != answer_budget_hash)):
            raise ContractError("Phasewise source amendment binding changed")
        if (p.get("source_hashes", {}).get(changed) != frozen_hash or
                p.get("source_hashes", {}).get(budget_path) != budget_frozen):
            raise ContractError("Original protocol source anchors differ from phasewise amendment")
        copy = dict(p)
        sources = dict(p["source_hashes"])
        sources[changed] = expected_current
        sources[budget_path] = budget_current
        if answer_budget_path:
            if p.get("source_hashes", {}).get(answer_budget_path) != amendment.get(
                    "answer_budget_source_original_protocol_sha256"):
                raise ContractError("Answer budget source does not match the frozen protocol anchor")
            sources[answer_budget_path] = answer_budget_hash
        copy["source_hashes"] = sources
        original(copy)
    submission.verify_sources = verify
    return original


def _write_phase_reservation(run, phase, amount, evidence):
    amount = money(amount)
    target = run / f"PHASE_RESERVATION_{phase.upper()}.json"
    shared = SharedBudget.for_workspace(ROOT)
    shared.authorize_single_writer(run / "ownership_receipt.json")
    run_id = read(run / "protocol.json")["run_id"]
    authorization = run / "authorization.json"
    protocol = run / "protocol.json"
    evidence_hash = _canonical_hash(evidence)
    if target.exists():
        prior = read(target)
        if (prior.get("campaign_id") != run_id or
                prior.get("phase") != phase or
                money(prior.get("reservation_usd")) != amount or
                prior.get("evidence") != evidence or
                prior.get("status") != "RESERVED_BEFORE_DISPATCH" or
                prior.get("receipt_sha256") != _canonical_hash(
                    {k: v for k, v in prior.items() if k != "receipt_sha256"})):
            raise ContractError(f"Existing {phase} phase reservation is invalid or incompatible")
        global_event = _phase_reservation_event(shared, run_id, phase)
        if (not global_event or global_event.get("amount_usd") != str(amount) or
                global_event.get("evidence_sha256") != evidence_hash or
                global_event.get("authorization_sha256") != file_hash(authorization) or
                global_event.get("protocol_sha256") != file_hash(protocol)):
            raise ContractError(f"Canonical SharedBudget reservation missing for {phase}")
        return prior
    event = _phase_reservation_event(shared, run_id, phase)
    if event:
        if (event.get("amount_usd") != str(amount) or event.get("evidence_sha256") != evidence_hash or
                event.get("authorization_sha256") != file_hash(authorization) or
                event.get("protocol_sha256") != file_hash(protocol)):
            raise ContractError(f"Existing canonical {phase} phase reservation does not match frozen evidence")
    else:
        event = shared.reserve_campaign_phase(run_id=run_id, phase=phase, amount=amount,
            authorization=authorization, protocol=protocol, evidence_sha256=evidence_hash)
    receipt = shared.receipt()
    ledger_path = shared.path
    payload = {
        "schema": "option-c-phase-budget-reservation-v1",
        "campaign_id": run_id,
        "phase": phase,
        "reservation_usd": str(amount),
        "shared_budget_ledger_sha256_after_reserve": file_hash(ledger_path),
        "shared_budget_remaining_usd": receipt["remaining_working_dollars"],
        "canonical_reservation_event": event,
        "effective_shared_capacity_usd": receipt["remaining_working_dollars"],
        "evidence": evidence,
        "status": "RESERVED_BEFORE_DISPATCH",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "labels_read": False,
    }
    payload["receipt_sha256"] = _canonical_hash(payload)
    write_once(target, payload)
    return payload


def _phase_reservation_event(shared, run_id, phase):
    data = shared._read()
    matches = [event for event in data.get("phase_events", [])
               if event.get("reservation_id") == f"{run_id}:{phase}" and event.get("event") == "reserved"]
    if len(matches) > 1:
        raise ContractError(f"Duplicate canonical {phase} phase reservation")
    return matches[0] if matches else None


def _rebind_live_preflight_to_phase_hold(live, current_shared, *, ledger_path,
                                          ledger_sha256, reservation):
    """Rebind a fresh route receipt to one append-only, non-spending phase hold.

    A phase reservation changes the canonical ledger hash but does not change
    provider credit, historical charges, physical request count, or the shared
    available amount beyond the exact hold. This receipt update keeps the
    RunBudget's historical-liability check fail-closed for every other change.
    """
    old = live.get("shared_budget_receipt", {})
    history = dict(live.get("historical_ledger_hashes", {}))
    ledger_key = str(Path(ledger_path).resolve())
    before_hash = history.get(ledger_key)
    if (not before_hash or before_hash == ledger_sha256 or
            live.get("passed") is not True or
            live.get("protocol_sha256") is None or
            live.get("authorization_sha256") is None):
        raise ContractError("Fresh live preflight cannot be rebound to the phase hold")
    amount = money(reservation.get("reservation_usd"))
    if (current_shared.get("hard_cap") != old.get("hard_cap") or
            current_shared.get("working_cap") != old.get("working_cap") or
            current_shared.get("charged_dollars") != old.get("charged_dollars") or
            current_shared.get("new_api_calls") != old.get("new_api_calls") or
            current_shared.get("legacy") != old.get("legacy") or
            current_shared.get("accepted_unreconciled_liability_dollars") !=
                old.get("accepted_unreconciled_liability_dollars") or
            current_shared.get("campaign_capacity_extensions") !=
                old.get("campaign_capacity_extensions") or
            money(current_shared.get("phase_reserved_dollars", "0")) !=
                money(old.get("phase_reserved_dollars", "0")) + amount or
            money(current_shared.get("remaining_working_dollars", "0")) !=
                money(old.get("remaining_working_dollars", "0")) - amount):
        raise ContractError("SharedBudget changed beyond the exact non-spending phase hold")
    history[ledger_key] = ledger_sha256
    return {**live, "historical_ledger_hashes": history,
        "shared_budget_receipt": current_shared,
        "phasewise_shared_ledger_rebind": {
            "phase": reservation["phase"],
            "reservation_sha256": reservation["receipt_sha256"],
            "previous_shared_ledger_sha256": before_hash,
            "current_shared_ledger_sha256": ledger_sha256,
            "charges_changed": False,
            "provider_requests_changed": False,
        }}


def _refresh_preflight_after_phase_hold(run, reservation):
    """Append a preflight receipt revision for a verified active phase hold."""
    from wattbot.generation.run_budget import latest_live_preflight
    run = Path(run).resolve()
    shared = SharedBudget.for_workspace(ROOT)
    live_path = latest_live_preflight(run)
    live = read(live_path)
    checked = datetime.fromisoformat(live.get("checked_at", ""))
    if checked.tzinfo is None or (datetime.now(timezone.utc) - checked).total_seconds() > 3600:
        raise ContractError("Prior provider route/credit check is stale; refresh before phase dispatch")
    if (live.get("protocol_sha256") != file_hash(run / "protocol.json") or
            live.get("authorization_sha256") != file_hash(run / "authorization.receipt.json")):
        raise ContractError("Prior provider route receipt is not bound to this frozen campaign")
    shared_data = shared._read()
    if shared.unaccepted_failed_entries() or any(
            entry.get("status") == "reserved" for entry in shared_data["entries"]):
        raise ContractError("Unknown canonical SharedBudget liability prevents phase preflight rebinding")
    run_id = read(run / "protocol.json")["run_id"]
    event = _phase_reservation_event(shared, run_id, reservation["phase"])
    if (not event or event.get("event") != "reserved" or
            event.get("amount_usd") != reservation.get("reservation_usd") or
            event.get("evidence_sha256") != _canonical_hash(reservation.get("evidence")) or
            event.get("authorization_sha256") != file_hash(run / "authorization.json") or
            event.get("protocol_sha256") != file_hash(run / "protocol.json") or
            reservation.get("status") != "RESERVED_BEFORE_DISPATCH"):
        raise ContractError("Canonical SharedBudget phase hold is not bound to its receipt")
    ledger_sha = file_hash(shared.path)
    prior_sha = live.get("historical_ledger_hashes", {}).get(str(shared.path.resolve()))
    if prior_sha == ledger_sha:
        return live_path
    refreshed = _rebind_live_preflight_to_phase_hold(live, shared.receipt(),
        ledger_path=shared.path, ledger_sha256=ledger_sha, reservation=reservation)
    revisions = sorted(run.glob("LIVE_PREFLIGHT_REVISION_*.json"))
    next_number = len(revisions) + 1
    refreshed.update(revision=next_number,
        previous_receipt_sha256=file_hash(live_path),
        phasewise_ledger_refresh_at_utc=datetime.now(timezone.utc).isoformat())
    target = run / f"LIVE_PREFLIGHT_REVISION_{next_number:03d}.json"
    write_once(target, refreshed)
    return target


def _effective_capacity(run, budget):
    shared = SharedBudget.for_workspace(ROOT).receipt()
    data = budget._read()
    charged = budget.charged(data)
    return money(shared["remaining_working_dollars"]) - charged, shared, data, charged


def phase_reservation_fits(shared_remaining, campaign_exposure, phase_reserve):
    """Return effective capacity and whether a whole phase fits."""
    effective = money(shared_remaining) - money(campaign_exposure)
    return effective, money(phase_reserve) <= effective


def remaining_unique_reservation(records, entries, run_id):
    """Unsettled answer exposure by exact same-question request identity."""
    answers = {run_id + "_" + arm for arm in ("B", "BD", "BF")}
    completed = {(e.get("question_id"), e.get("request_hash")) for e in entries
                 if e.get("candidate") in answers and e.get("status") == "completed"}
    unique = {}
    for record in records:
        key = (record["question_id"], record["request_sha256"])
        unique.setdefault(key, money(record["reserved_usd"]))
    return sum((amount for key, amount in unique.items() if key not in completed), Decimal(0))


def _answer_phase_amount(run):
    schedule = read(run / "PROMPT_AND_EVIDENCE_LIVE.jsonl")
    records = schedule.get("records", [])
    if len(records) != 72 or not schedule.get("all_planners_frozen"):
        raise ContractError("Exact 72-slot prompt schedule is not frozen")
    unique = {}
    for record in records:
        key = (record["question_id"], record["request_sha256"])
        unique.setdefault(key, money(record["reserved_usd"]))
    if len(unique) != 49 or sum(unique.values(), Decimal(0)) != money(schedule["answer_reservation_usd"]):
        raise ContractError("Unique answer schedule differs from frozen exact request reservation")
    return sum(unique.values(), Decimal(0)), schedule, unique


def _make_budget_adapter_gate(run):
    import wattbot.native.bd_executor as executor_module
    original_call = executor_module.BudgetAdapter.call
    state = {"reserved": False, "answers": None}

    def guarded(self, candidate, qid, limits, kwargs, *, pricing_verified=False):
        protocol = self.protocol
        if candidate.endswith("_planner"):
            return original_call(self, candidate, qid, limits, kwargs, pricing_verified=pricing_verified)
        if not state["reserved"]:
            _reconcile_planner_phase(run, self.budget)
            amount, schedule, unique = _answer_phase_amount(run)
            receipt = _write_phase_reservation(run, "answers", amount, {
                "prompt_schedule_sha256": file_hash(run / "PROMPT_AND_EVIDENCE_LIVE.jsonl"),
                "unique_request_hashes": sorted({key[1] for key in unique}),
                "unique_physical_answer_bodies": len(unique),
                "planner_freeze_sha256": file_hash(run / "PLANNER_FREEZE.json"),
            })
            _refresh_preflight_after_phase_hold(run, receipt)
            state["answers"] = (receipt, unique)
            state["reserved"] = True
        receipt, unique = state["answers"]
        if read(run / "PHASE_RESERVATION_ANSWERS.json").get("receipt_sha256") != receipt["receipt_sha256"]:
            raise ContractError("Answer-phase reservation changed")
        entries = self.budget._read()["entries"]
        if any(e["status"] != "completed" for e in entries):
            raise ContractError("Campaign has failed/in-flight request liability; stop before next dispatch")
        remaining = remaining_unique_reservation(
            read(run / "PROMPT_AND_EVIDENCE_LIVE.jsonl")["records"], entries, protocol["run_id"])
        shared_budget = SharedBudget.for_workspace(ROOT)
        global_event = _phase_reservation_event(shared_budget, protocol["run_id"], "answers")
        settled = any(e.get("reservation_id") == f"{protocol['run_id']}:answers" and e.get("event") == "settled"
                      for e in shared_budget._read().get("phase_events", []))
        if (not global_event or settled or money(global_event["amount_usd"]) < remaining):
            raise ContractError(f"Active canonical SharedBudget answer hold does not cover remainder {remaining}")
        # SharedBudget's remaining field already excludes the full phase hold.
        # Do not subtract this run's actuals again: they are covered by the hold
        # until atomic settlement, and then booked once as a settled event.
        charged = self.budget.charged(self.budget._read())
        if charged + remaining > money(protocol["forecast"]["required_working_cap"]) or \
                charged + remaining > money(protocol["forecast"]["required_total_allocation"]):
            raise ContractError("Campaign RunBudget cannot cover answer-phase remaining reservation")
        # Existing exact requests replay from the RunBudget journal and never POST.
        result = original_call(self, candidate, qid, limits, kwargs, pricing_verified=pricing_verified)
        return result

    executor_module.BudgetAdapter.call = guarded
    return original_call


def _reconcile_planner_phase(run, budget):
    run_id = read(run / "protocol.json")["run_id"]
    rows = [e for e in budget._read()["entries"] if e.get("candidate") == run_id + "_planner"]
    if len(rows) != 24 or any(e.get("status") != "completed" for e in rows):
        raise ContractError("Frozen shared planner calls are incomplete or uncertain")
    actual = sum((money(e.get("actual_cost", 0)) for e in rows), Decimal(0))
    evidence = {"kind": "reconcile_already_completed_planner_phase", "physical_requests": len(rows),
        "run_budget_ledger_sha256": file_hash(budget.path),
        "entry_hashes_sha256": _canonical_hash(rows), "planner_freeze_sha256": file_hash(run / "PLANNER_FREEZE.json")}
    reserved = _write_phase_reservation(run, "planners", actual, evidence)
    return _append_settlement(run, "planners", budget, reserved)


def _append_settlement(run, phase, budget, reserved):
    target = run / f"PHASE_SETTLEMENT_{phase.upper()}.json"
    if target.exists():
        existing = read(target)
        if (existing.get("campaign_id") != read(run / "protocol.json")["run_id"] or
                existing.get("phase") != phase or
                existing.get("reservation_sha256") != reserved["receipt_sha256"] or
                existing.get("receipt_sha256") != _canonical_hash(
                    {k: v for k, v in existing.items() if k != "receipt_sha256"})):
            raise ContractError(f"Existing {phase} settlement receipt is invalid")
        shared = SharedBudget.for_workspace(ROOT)
        event = next((e for e in shared._read().get("phase_events", [])
                      if e.get("reservation_id") == f"{read(run / 'protocol.json')['run_id']}:{phase}"
                      and e.get("event") == "settled"), None)
        if not event or money(event.get("actual_usd")) != money(existing.get("actual_exposure_usd")):
            raise ContractError(f"Existing {phase} settlement is not present in canonical SharedBudget")
        return existing
    entries = budget._read()["entries"]
    tags = {"answers": {read(run / "protocol.json")["run_id"] + "_" + arm for arm in ("B", "BD", "BF")},
            "planners": {read(run / "protocol.json")["run_id"] + "_planner"},
            "proof": {read(run / "protocol.json")["run_id"] + "_proof"}}[phase]
    rows = [entry for entry in entries if entry.get("candidate") in tags]
    if any(row["status"] != "completed" for row in rows):
        raise ContractError(f"Cannot settle {phase}: unresolved physical request liability remains")
    actual = sum((money(row.get("actual_cost", 0)) for row in rows), Decimal(0))
    if actual > money(reserved["reservation_usd"]):
        raise ContractError(f"Actual {phase} costs exceeded the reserved phase envelope")
    shared = SharedBudget.for_workspace(ROOT)
    shared.authorize_single_writer(run / "ownership_receipt.json")
    reservation_id = f'{read(run / "protocol.json")["run_id"]}:{phase}'
    events = shared._read().get("phase_events", [])
    settled = [e for e in events if e.get("reservation_id") == reservation_id and e.get("event") == "settled"]
    if not settled:
        shared.settle_campaign_phase(run_id=read(run / "protocol.json")["run_id"], phase=phase,
            reservation_id=reservation_id, run_budget_ledger=budget.path, actual_usd=actual)
    elif len(settled) != 1 or money(settled[0].get("actual_usd")) != actual:
        raise ContractError(f"Canonical SharedBudget {phase} settlement conflicts with RunBudget")
    payload = {
        "schema": "option-c-phase-budget-settlement-v1", "campaign_id": read(run / "protocol.json")["run_id"],
        "phase": phase, "reservation_sha256": reserved["receipt_sha256"],
        "actual_exposure_usd": str(actual), "physical_attempts": len(rows),
        "request_ledger_sha256": file_hash(budget.path), "response_entries_sha256": _canonical_hash(rows),
        "canonical_shared_settlement": settled[0] if settled else next(e for e in shared._read()["phase_events"] if e.get("reservation_id") == reservation_id and e.get("event") == "settled"),
        "status": "SETTLED_TO_AUTHENTICATED_USAGE", "settled_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    payload["receipt_sha256"] = _canonical_hash(payload)
    write_once(target, payload)
    return payload


def _patch_campaign(run, amendment, fidelity_revision):
    _install_source_verifier(run, amendment)
    import wattbot.generation.run_budget as run_budget_module
    original_authorize = run_budget_module.RunBudget.authorize_fidelity

    def authorize(self, receipt, protocol):
        given = Path(receipt).resolve()
        if given == (run / "FIDELITY_RECEIPT.json").resolve():
            given = fidelity_revision
        return original_authorize(self, given, protocol)
    run_budget_module.RunBudget.authorize_fidelity = authorize

    resume.patch_existing_run(run)
    patched_patch = campaign.patch_executor
    def phase_patch(run_dir):
        ex = patched_patch(run_dir)
        _make_budget_adapter_gate(Path(run_dir).resolve())
        # campaign.patch_executor sets the module-level campaign preflight;
        # bind the budget-aware implementation to the returned executor after
        # that assignment so the stale full-campaign check cannot replace it.
        return _bind_phasewise_preflight(ex, live_preflight)
    campaign.patch_executor = phase_patch

    def live_preflight(path):
        existing_hold = read(run / "PHASE_RESERVATION_ANSWERS.json") if (
            run / "PHASE_RESERVATION_ANSWERS.json").exists() else None
        if existing_hold and existing_hold.get("status") == "RESERVED_BEFORE_DISPATCH":
            _refresh_preflight_after_phase_hold(run, existing_hold)
            from wattbot.generation.run_budget import RunBudget, latest_live_preflight
            from wattbot.native.production_run import configure_native_environment
            from wattbot.generation.openrouter_resume import load_openrouter
            from wattbot.native.submission_run import current_worker_check
            configure_native_environment(ROOT)
            load_openrouter(ROOT)
            current_worker_check()
            auth_path = run / "authorization.receipt.json"
            budget = RunBudget(ROOT, run, auth_path)
            return read(run / "protocol.json"), budget, read(latest_live_preflight(run))
        active_amendment = _active_amendment_path(run)
        return resume.make_live_preflight(Path(path), file_hash(active_amendment))
    # resume.make_live_preflight creates a live route/credit receipt and a RunBudget;
    # its amendment parameter is the receipt chain identity for the existing wrapper.
    import wattbot.native.bd_executor as executor_module
    executor_module._auth_and_live_preflight = live_preflight


def execute_answers(run):
    run = Path(run).resolve()
    assert_shared_dispatch_eligible(run)
    amendment = prepare_amendment(run)
    fidelity = _append_fidelity_revision(run)
    _patch_campaign(run, amendment, fidelity)
    result = phases.execute(run)
    budget_path = ROOT / "outputs/research/backbone_api_budget/allocations" / (
        "canonical_" + read(run / "protocol.json")["run_id"]) / "global_budget.json"
    from wattbot.generation.run_budget import RunBudget
    budget = RunBudget(ROOT, run, run / "authorization.receipt.json")
    amount, schedule, _ = _answer_phase_amount(run)
    reservation = read(run / "PHASE_RESERVATION_ANSWERS.json")
    settlement = _append_settlement(run, "answers", budget, reservation)
    shared = SharedBudget.for_workspace(ROOT).receipt()
    data = budget._read()
    charged = budget.charged(data)
    save(run / "POST_NATIVE_SHARED_CAPACITY.json", {
        "campaign_id": read(run / "protocol.json")["run_id"],
        "shared_budget_remaining_usd": shared["remaining_working_dollars"],
        "campaign_settled_and_unresolved_exposure_usd": str(charged),
        "effective_remaining_shared_budget_usd": shared["remaining_working_dollars"],
        "answer_settlement_sha256": settlement["receipt_sha256"],
        "native_scores_sha256": file_hash(run / "OFFICIAL_SCORES.json"),
        "physical_requests": len(data["entries"]), "proof_calls": 0,
    })
    return result


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = execute_answers(args.run_dir)
        print(json.dumps(result, indent=2))
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
