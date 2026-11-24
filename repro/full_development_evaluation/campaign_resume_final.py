"""Idempotent continuation of the existing frozen Option C campaign."""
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


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_once(path, value):
    path = Path(path)
    if path.exists():
        if read(path) != value:
            raise ContractError(f"Immutable campaign receipt differs: {path.name}")
        return
    save(path, value)


def append_amendment4(run):
    run = Path(run).resolve()
    protocol = read(run / "protocol.json")
    prior = run / "EXECUTION_AMENDMENT_003.json"
    if not prior.is_file():
        raise ContractError("Pre-dispatch amendment chain is incomplete")
    target = run / "EXECUTION_AMENDMENT_004.json"
    if target.exists():
        receipt = read(target)
        if (receipt.get("campaign_id") != protocol["run_id"] or
                receipt.get("previous_amendment_sha256") != file_hash(prior) or
                receipt.get("protocol_sha256") != file_hash(run / "protocol.json") or
                receipt.get("authorization_sha256") != file_hash(run / "authorization.json") or
                receipt.get("provider_requests_before_fix") != 0 or
                receipt.get("labels_read") is not False):
            raise ContractError("Existing final-resume amendment does not authenticate this run")
        return file_hash(target)
    payload = {
        "schema": "option-c-idempotent-resume-wrapper-v1",
        "campaign_id": protocol["run_id"],
        "previous_amendment_sha256": file_hash(prior),
        "source": str(Path(__file__).resolve()),
        "source_sha256": file_hash(Path(__file__).resolve()),
        "cause": "Two pre-dispatch resume attempts stopped on wrapper receipt/reservation bookkeeping defects; neither dispatched a provider request.",
        "fix": "Use an idempotent run-bound credit receipt, preserve existing amendments, and capture the original Stage 9 remaining-cost helper before adding proof slots.",
        "provider_requests_before_fix": 0,
        "labels_read": False,
        "protocol_sha256": file_hash(run / "protocol.json"),
        "authorization_sha256": file_hash(run / "authorization.json"),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    payload["receipt_sha256"] = hashlib.sha256(canonical).hexdigest()
    write_once(target, payload)
    return file_hash(target)


def remaining_with_proof(base_remaining, protocol, entries, proof_attempt_limit, per_call):
    completed = {(e.get("question_id"), e.get("candidate")) for e in entries if e.get("status") == "completed"}
    normal = base_remaining(protocol, entries, completed)
    proof_tag = protocol["proof_phase"]["tag"]
    counts = {qid: sum(1 for e in entries if e.get("question_id") == qid and
        e.get("candidate") == proof_tag and e.get("status") == "completed") for qid in protocol["question_ids"]}
    return normal + Decimal(per_call) * sum(max(0, proof_attempt_limit - counts[qid]) for qid in protocol["question_ids"])


def make_live_preflight(run, amendment_sha):
    run = Path(run).resolve()
    protocol = read(run / "protocol.json")
    base_authorization = read(run / "authorization.json")
    auth_path = run / "authorization.receipt.json"
    auth = read(auth_path)
    if (auth.get("campaign_id") != protocol["run_id"] or
            auth.get("protocol_sha256") != file_hash(run / "protocol.json") or
            file_hash(auth_path) != read(run / "live_preflight.json").get("authorization_sha256")):
        raise ContractError("Run authorization receipt binding is invalid")
    from wattbot.production_run import configure_native_environment
    from wattbot.openrouter_resume import load_openrouter
    from wattbot.submission_run import canonical_credit_route, current_worker_check
    from wattbot.api_budget import SharedBudget, money
    from wattbot.run_budget import RunBudget, latest_live_preflight

    configure_native_environment(ROOT)
    load_openrouter(ROOT)
    current_worker_check()
    own = ROOT / "outputs/research/backbone_api_budget/allocations" / ("canonical_" + protocol["run_id"]) / "global_budget.json"
    billed = Decimal("0")
    if own.exists():
        data = read(own)
        if any(e.get("status") != "completed" for e in data.get("entries", [])):
            raise ContractError("Unknown/failed physical request liability; stop before dispatch")
        from wattbot.api_budget import SharedBudget as _SB
        billed = _SB.charged(data)
    total = money(protocol["forecast"]["worst_case_usd"])
    required = max(Decimal("0"), total - billed)
    live_approval = dict(auth, _authorization_path=str(auth_path.resolve()), hard_cap=str(required))
    route = canonical_credit_route(ROOT, protocol, live_approval, own)
    if money(route["available_after_holds"]) < required:
        raise ContractError("Fresh provider credit cannot cover remaining frozen schedule")
    if route.get("endpoint", {}).get("provider_name") != "Wafer" or route.get("endpoint", {}).get("tag") != "wafer/us":
        raise ContractError("Pinned Wafer route changed")
    shared = SharedBudget.for_workspace(ROOT).receipt()
    if money(shared["remaining_working_dollars"]) < Decimal("0.50"):
        raise ContractError("Existing SharedBudget headroom floor no longer passes")
    if base_authorization.get("hard_cap") != "2.00" or base_authorization.get("maximum_physical_requests") != 144:
        raise ContractError("Campaign user authorization changed")
    owner = read(run / "ownership_receipt.json")
    if owner.get("hostname") != socket.gethostname() or owner.get("confirmation_source") != "explicit_user_confirmation":
        raise ContractError("Run-bound sole-writer receipt changed")

    active_path = latest_live_preflight(run)
    revision_number = len(list(run.glob("LIVE_PREFLIGHT_REVISION_*.json"))) + 1
    live = dict(route, protocol_sha256=file_hash(run / "protocol.json"),
        authorization_sha256=file_hash(auth_path), remaining_allocation_required=str(required),
        shared_budget_receipt=shared, campaign_cap_usd="2.00", campaign_working_cap_usd="1.95",
        frozen_schedule_worst_case_usd=str(total), inference_requests=0, labels_accessed=False,
        passed=True, preflight_amendment_sha256=file_hash(run / "EXECUTION_AMENDMENT_001.json"),
        execution_amendment_sha256=amendment_sha,
        revision=revision_number, previous_receipt_sha256=file_hash(active_path))
    target = run / f"LIVE_PREFLIGHT_REVISION_{revision_number:03d}.json"
    write_once(target, live)
    budget = RunBudget(ROOT, run, auth_path)
    budget.authorize_fidelity(run / "FIDELITY_RECEIPT.json", run / "protocol.json")
    return protocol, budget, live


def patch_existing_run(run):
    run = Path(run).resolve()
    amendment_sha = append_amendment4(run)
    from repro.full_development_evaluation import campaign_runner as campaign_module
    import repro.stage9_b_bd_bf_executor as executor_module
    original_remaining = executor_module._remaining_worst
    original_patch = campaign_module.patch_executor

    def patched(run_dir):
        executor = original_patch(run_dir)
        def scoped_remaining(protocol, entries, _completed):
            per_call = (Decimal(executor.prep.BYTE_LIMIT + 8192) * Decimal(executor.prep.INPUT_PRICE) +
                        Decimal(executor.prep.MAX_OUTPUT) * Decimal(executor.prep.OUTPUT_PRICE)) / Decimal(1000000)
            return remaining_with_proof(original_remaining, protocol, entries,
                campaign_module.PROOF_ATTEMPTS_PER_ABSTENTION, per_call)
        executor._remaining_worst = scoped_remaining
        executor._auth_and_live_preflight = lambda path: make_live_preflight(Path(path), amendment_sha)
        return executor
    campaign_module.patch_executor = patched


def execute_table_screen(run):
    patch_existing_run(run)
    return phases.execute(Path(run), freeze_table_before_answers=True)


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
