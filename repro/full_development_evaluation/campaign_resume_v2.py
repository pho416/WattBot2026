"""Resume the existing Option C run after a pre-dispatch wrapper recursion fix."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save
from repro.full_development_evaluation import campaign_runner as campaign
from repro.full_development_evaluation import campaign_phases as phases
from repro.full_development_evaluation import campaign_resume_amendment as credit_amendment


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _write_once(path, value):
    path = Path(path)
    if path.exists():
        if _read(path) != value:
            raise ContractError(f"Refusing to overwrite immutable execution receipt: {path}")
        return
    save(path, value)


def _append_amendment(run: Path):
    first = _read(run / "EXECUTION_AMENDMENT_001.json")
    amendment2_path = run / "EXECUTION_AMENDMENT_002.json"
    if amendment2_path.exists():
        existing = _read(amendment2_path)
        if (existing.get("campaign_id") != _read(run / "protocol.json")["run_id"] or
                existing.get("previous_amendment_sha256") != file_hash(run / "EXECUTION_AMENDMENT_001.json") or
                existing.get("protocol_sha256") != file_hash(run / "protocol.json") or
                existing.get("authorization_sha256") != file_hash(run / "authorization.json") or
                existing.get("provider_requests_before_fix") != 0 or
                existing.get("run_allocation_entries_before_fix") != 0 or
                existing.get("labels_read") is not False):
            raise ContractError("Existing resume amendment does not authenticate this pre-dispatch run")
        return
    payload = {
        "schema": "option-c-pre-dispatch-resume-amendment-v1",
        "campaign_id": _read(run / "protocol.json")["run_id"],
        "previous_amendment_sha256": file_hash(run / "EXECUTION_AMENDMENT_001.json"),
        "source": str(Path(__file__).resolve()),
        "source_sha256": file_hash(Path(__file__).resolve()),
        "cause": "The campaign wrapper's added worst-case helper recursively called its patched replacement instead of the frozen base helper.",
        "fix": "The versioned resume wrapper captures the frozen Stage 9 base helper before applying its proof-slot addition; no Stage 9 source file, retrieval behavior, prompt, budget rule or protocol was modified.",
        "provider_requests_before_fix": 0,
        "run_allocation_entries_before_fix": 0,
        "labels_read": False,
        "credit_amendment_sha256": file_hash(run / "EXECUTION_AMENDMENT_001.json"),
        "protocol_sha256": file_hash(run / "protocol.json"),
        "authorization_sha256": file_hash(run / "authorization.json"),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    payload["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    _write_once(run / "EXECUTION_AMENDMENT_002.json", payload)
    if first.get("campaign_id") != payload["campaign_id"]:
        raise ContractError("Prior credit amendment belongs to a different campaign")


def _append_amendment3(run: Path):
    payload = {
        "schema": "option-c-amendment-receipt-idempotence-v1",
        "campaign_id": _read(run / "protocol.json")["run_id"],
        "previous_amendment_sha256": file_hash(run / "EXECUTION_AMENDMENT_002.json"),
        "source": str(Path(__file__).resolve()),
        "source_sha256": file_hash(Path(__file__).resolve()),
        "cause": "The resume wrapper attempted to recreate an already written immutable amendment with a new timestamp.",
        "fix": "Validate and reuse the existing amendment on resume; do not overwrite it.",
        "provider_requests_before_fix": 0,
        "run_allocation_entries_before_fix": 0,
        "labels_read": False,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    payload["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    _write_once(run / "EXECUTION_AMENDMENT_003.json", payload)


def _resume_auth(run: Path):
    run = run.resolve()
    protocol = campaign.read(run / "protocol.json")
    approval = campaign.read(run / "authorization.json")
    auth_path = run / "authorization.receipt.json"
    live_path = run / "live_preflight.json"
    if not auth_path.is_file() or not live_path.is_file():
        raise ContractError("The amended live credit preflight is missing")
    auth = _read(auth_path)
    live = _read(live_path)
    if (approval.get("campaign_id") != protocol["run_id"] or approval.get("hard_cap") != "2.00" or
            approval.get("maximum_physical_requests") != 144 or
            auth.get("protocol_sha256") != file_hash(run / "protocol.json") or
            live.get("authorization_sha256") != file_hash(auth_path) or
            live.get("protocol_sha256") != file_hash(run / "protocol.json") or
            live.get("preflight_amendment_sha256") != file_hash(run / "EXECUTION_AMENDMENT_001.json")):
        raise ContractError("Amended credit preflight is not bound to this frozen run")
    checked = datetime.fromisoformat(live["checked_at"])
    if (datetime.now(timezone.utc) - checked).total_seconds() > 3600:
        raise ContractError("Amended live route/credit receipt expired; refresh preflight")
    from wattbot.api_budget import SharedBudget, money
    if money(live["available_after_holds"]) < money(live["remaining_allocation_required"]):
        raise ContractError("Verified credit no longer covers the remaining frozen schedule")
    for path, digest in live["historical_ledger_hashes"].items():
        if file_hash(Path(path)) != digest:
            raise ContractError("Historical liability ledger changed since preflight")
    if money(SharedBudget.for_workspace(ROOT).receipt()["remaining_working_dollars"]) < Decimal("0.50"):
        raise ContractError("Historical SharedBudget headroom floor no longer passes")
    owner = _read(run / "ownership_receipt.json")
    if owner.get("hostname") != socket.gethostname() or owner.get("confirmation_source") != "explicit_user_confirmation":
        raise ContractError("Run-bound sole-writer confirmation changed")
    from wattbot.run_budget import RunBudget
    budget = RunBudget(ROOT, run, auth_path)
    budget.authorize_fidelity(run / "FIDELITY_RECEIPT.json", run / "protocol.json")
    return protocol, budget, live


def with_proof_liability(base_remaining, protocol, entries, proof_attempt_limit, per_call):
    """Add uncompleted proof liability to the frozen Stage 9 base schedule."""
    normal = base_remaining(protocol, entries,
        {(entry.get("question_id"), entry.get("candidate")) for entry in entries
         if entry.get("status") == "completed"})
    proof_tag = protocol["proof_phase"]["tag"]
    counts = {qid: sum(1 for entry in entries if entry.get("question_id") == qid and
        entry.get("candidate") == proof_tag and entry.get("status") == "completed")
        for qid in protocol["question_ids"]}
    outstanding = sum(max(0, proof_attempt_limit - counts[qid]) for qid in protocol["question_ids"])
    return normal + Decimal(per_call) * outstanding


def patch_existing_run(run: Path):
    run = run.resolve()
    _append_amendment3(run)
    _append_amendment(run)
    from repro.full_development_evaluation import campaign_runner as campaign_module
    import repro.stage9_b_bd_bf_executor as executor_module
    frozen_base_remaining = executor_module._remaining_worst
    frozen_patch_executor = campaign_module.patch_executor

    def patched(run_dir):
        executor = frozen_patch_executor(run_dir)
        def patched_remaining(protocol, entries, completed_slots):
            per_call = (Decimal(executor.prep.BYTE_LIMIT + 8192) * Decimal(executor.prep.INPUT_PRICE) +
                        Decimal(executor.prep.MAX_OUTPUT) * Decimal(executor.prep.OUTPUT_PRICE)) / Decimal(1000000)
            return with_proof_liability(frozen_base_remaining, protocol, entries,
                campaign_module.PROOF_ATTEMPTS_PER_ABSTENTION, per_call)
        executor._remaining_worst = patched_remaining
        executor._auth_and_live_preflight = lambda path: _resume_auth(Path(path))
        return executor
    campaign_module.patch_executor = patched


def execute_table_screen(run: Path):
    patch_existing_run(run)
    return phases.execute(run, freeze_table_before_answers=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        execute_table_screen(args.run_dir)
    except phases.TableScreenFrozen as exc:
        print(json.dumps({"status": "TABLE_OPPORTUNITY_FROZEN_BEFORE_ANSWERS",
            "message": str(exc), "provider_answer_calls": 0, "labels_read": False}, indent=2))
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
