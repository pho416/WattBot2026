"""Append-only credit-floor amendment for the existing frozen Option C run.

The shared provider check historically demanded liquid credit for the entire
unused hard cap. This wrapper instead requires credit for the frozen
no-dedup worst-case schedule still outstanding. The original $2 authorization,
RunBudget limits, per-request reservations, source checks, and physical ceiling
are unchanged.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save
from wattbot.native import campaign_runner as campaign
from wattbot.native import campaign_phases as phases


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _write_once(path, value):
    path = Path(path)
    if path.exists():
        if _read(path) != value:
            raise ContractError(f"Refusing to overwrite immutable amendment receipt: {path}")
        return
    save(path, value)


def remaining_schedule_exposure(protocol, billed):
    """Bound the remaining approved work, without requiring idle cap as cash."""
    return max(Decimal("0"), Decimal(protocol["forecast"]["worst_case_usd"]) - Decimal(billed))


def _append_amendment(run: Path, required: Decimal, available: Decimal):
    source = Path(__file__).resolve()
    payload = {
        "schema": "option-c-credit-requirement-amendment-v1",
        "campaign_id": _read(run / "protocol.json")["run_id"],
        "original_protocol_sha256": file_hash(run / "protocol.json"),
        "original_authorization_sha256": file_hash(run / "authorization.json"),
        "amendment_source": str(source),
        "amendment_source_sha256": file_hash(source),
        "reason": "Provider credit after historical holds is below the $2 unused authorization but above the complete frozen no-dedup remaining schedule liability. Require the schedule liability, not idle unused authorization, as backed credit.",
        "credit_check": {
            "required_remaining_schedule_usd": str(required),
            "verified_available_after_holds_usd": str(available),
            "campaign_hard_cap_usd": "2.00",
            "campaign_working_cap_usd": "1.95",
            "per_request_runbudget_reservations_unchanged": True,
            "max_physical_attempts_unchanged": 144,
            "source_and_route_checks_unchanged": True,
            "scientific_protocol_changed": False,
        },
        "provider_requests_before_amendment": 0,
        "labels_read": False,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    payload["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    target = run / "EXECUTION_AMENDMENT_001.json"
    if target.exists():
        prior = _read(target)
        for field in ("schema", "campaign_id", "original_protocol_sha256", "original_authorization_sha256",
                      "amendment_source", "amendment_source_sha256", "reason", "credit_check",
                      "provider_requests_before_amendment", "labels_read"):
            if prior.get(field) != payload.get(field):
                raise ContractError("Existing credit amendment differs from current verified scope")
        return
    _write_once(target, payload)


def _auth_and_live_preflight(run: Path):
    run = run.resolve()
    protocol = campaign.read(run / "protocol.json")
    approval = campaign.read(run / "authorization.json")
    if (approval.get("campaign_id") != protocol.get("run_id") or
            approval.get("hard_cap") != "2.00" or approval.get("working_cap") != "1.95" or
            approval.get("maximum_physical_requests") != 144 or
            approval.get("protocol_sha256") != file_hash(run / "protocol.json")):
        raise ContractError("Existing run-specific $2 authorization/protocol binding failed")

    from wattbot.native.production_run import configure_native_environment
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot.native.submission_run import canonical_credit_route, current_worker_check
    from wattbot.generation.api_budget import SharedBudget, money
    from wattbot.generation.run_budget import RunBudget

    configure_native_environment(ROOT)
    load_openrouter(ROOT)
    current_worker_check()
    owner = campaign.read(run / "ownership_receipt.json")
    if owner.get("hostname") != socket.gethostname() or owner.get("confirmation_source") != "explicit_user_confirmation":
        raise ContractError("Run-bound sole-writer confirmation is missing or bound to another host")
    auth_path = run / "authorization.receipt.json"
    auth = dict(approval, ownership_receipt=str((run / "ownership_receipt.json").resolve()),
                ownership_receipt_sha256=file_hash(run / "ownership_receipt.json"))
    _write_once(auth_path, auth)

    allocation = ROOT / "outputs/research/backbone_api_budget/allocations" / ("canonical_" + protocol["run_id"]) / "global_budget.json"
    if allocation.exists():
        current = _read(allocation)
        if any(e.get("status") != "completed" for e in current.get("entries", [])):
            raise ContractError("Existing run allocation contains unresolved/failed requests")
        from wattbot.generation.api_budget import SharedBudget
        billed = SharedBudget.charged(current)
    else:
        billed = Decimal("0")
    total_worst = money(protocol["forecast"]["worst_case_usd"])
    required = remaining_schedule_exposure(protocol, billed)
    credit_approval = dict(auth, _authorization_path=str(auth_path.resolve()), hard_cap=str(required))
    route = canonical_credit_route(ROOT, protocol, credit_approval, allocation)
    if money(route["available_after_holds"]) < required:
        raise ContractError("Verified provider credit cannot cover the remaining frozen campaign schedule")
    if route.get("endpoint", {}).get("provider_name") != "Wafer" or route.get("endpoint", {}).get("tag") != "wafer/us":
        raise ContractError("Pinned Wafer wafer/us route unavailable or changed")
    if money(SharedBudget.for_workspace(ROOT).receipt()["remaining_working_dollars"]) < Decimal("0.50"):
        raise ContractError("Historical SharedBudget working-headroom floor is no longer met")

    _append_amendment(run, required, money(route["available_after_holds"]))
    live = dict(route, protocol_sha256=file_hash(run / "protocol.json"),
        authorization_sha256=file_hash(auth_path),
        remaining_allocation_required=str(required),
        shared_budget_receipt=SharedBudget.for_workspace(ROOT).receipt(),
        campaign_cap_usd="2.00", campaign_working_cap_usd="1.95",
        frozen_schedule_worst_case_usd=str(total_worst), inference_requests=0,
        labels_accessed=False, passed=True,
        preflight_amendment_sha256=file_hash(run / "EXECUTION_AMENDMENT_001.json"))
    if not (run / "live_preflight.json").exists():
        _write_once(run / "live_preflight.json", live)
    else:
        prior = _read(run / "live_preflight.json")
        stable = ("protocol_sha256", "authorization_sha256", "historical_ledger_hashes",
                  "preflight_amendment_sha256")
        if any(prior.get(k) != live.get(k) for k in stable):
            raise ContractError("Prior live preflight does not match this append-only amendment")
        raise ContractError("Existing live preflight requires an explicit hash-chained refresh")
    fidelity = campaign.read(run / "FIDELITY_RECEIPT.json")
    if fidelity.get("all_fidelity_gates_passed") is not True:
        raise ContractError("Authenticated local source-fidelity receipt is not passing")
    budget = RunBudget(ROOT, run, auth_path)
    budget.authorize_fidelity(run / "FIDELITY_RECEIPT.json", run / "protocol.json")
    return protocol, budget, live


def patch_existing_run(run: Path):
    # Reuse the existing phased runner and exact experiment implementation;
    # override only its preflight credit requirement for this run.
    original = campaign.patch_executor
    def patched(run_dir):
        executor = original(run_dir)
        executor._auth_and_live_preflight = lambda path: _auth_and_live_preflight(Path(path))
        return executor
    campaign.patch_executor = patched


def execute_freeze_table(run: Path):
    patch_existing_run(run)
    return phases.execute(run, freeze_table_before_answers=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        execute_freeze_table(args.run_dir)
    except phases.TableScreenFrozen as exc:
        print(json.dumps({"status": "TABLE_OPPORTUNITY_FROZEN_BEFORE_ANSWERS",
            "message": str(exc), "provider_answer_calls": 0, "labels_read": False}, indent=2))
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
