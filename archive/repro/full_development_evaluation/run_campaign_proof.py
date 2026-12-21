"""Run the frozen Option C P1 proof-on-abstention phase on selected BD outputs."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.generation.api_budget import SharedBudget, execution_environment, money, safe_json
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, EvidenceError, Question, SubmissionAnswer
from wattbot.corpus.store import Corpus
from wattbot.generation.run_budget import RunBudget, latest_live_preflight
from wattbot.grounding.scientific import SYSTEM, native_packets, proof_prompt, refine
from wattbot.native.scientific_run import ProofCompletion, read
from wattbot.storage import save

RUN_ID = "option_c_6e7b8f003a29"


def _canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()).hexdigest()


def proof_phase_capacity_is_safe(shared_receipt, reservation, event, *, run_id, amount,
                                 authorization_sha256, protocol_sha256):
    """Check free capacity or validate the exact already-active proof hold."""
    free = money(shared_receipt.get("remaining_working_dollars", "0"))
    reserve = money(amount)
    if reservation is None:
        return free >= reserve
    phase_reserved = money(shared_receipt.get("phase_reserved_dollars", "0"))
    if (reservation.get("campaign_id") != run_id or reservation.get("phase") != "proof" or
            reservation.get("status") != "RESERVED_BEFORE_DISPATCH" or
            money(reservation.get("reservation_usd", "0")) != reserve or
            reservation.get("receipt_sha256") != _canonical_hash(
                {k: v for k, v in reservation.items() if k != "receipt_sha256"}) or
            not isinstance(event, dict) or event.get("event") != "reserved" or
            event.get("reservation_id") != f"{run_id}:proof" or event.get("run_id") != run_id or
            event.get("phase") != "proof" or money(event.get("amount_usd", "0")) != reserve or
            event.get("evidence_sha256") != _canonical_hash(reservation.get("evidence")) or
            event.get("authorization_sha256") != authorization_sha256 or
            event.get("protocol_sha256") != protocol_sha256 or phase_reserved < reserve):
        return False
    return free >= 0


def write_once(path: Path, value):
    if path.exists():
        if read(path) != value:
            raise ContractError(f"Immutable proof-phase artifact conflicts: {path.name}")
        return
    save(path, value)


def write_or_reuse_timestamped(path: Path, value, timestamp_key="created_at_utc"):
    """Reuse an immutable receipt if only its generated timestamp differs."""
    if not path.exists():
        write_once(path, value)
        return read(path)
    prior = read(path)
    left, right = dict(prior), dict(value)
    left.pop(timestamp_key, None)
    right.pop(timestamp_key, None)
    prior_digest = left.pop("receipt_sha256", None)
    right.pop("receipt_sha256", None)
    if prior_digest is not None and prior_digest != _canonical_hash({
            k: v for k, v in prior.items() if k != "receipt_sha256"}):
        raise ContractError(f"Existing receipt hash is invalid: {path.name}")
    if left != right:
        raise ContractError(f"Existing immutable receipt has a different scope: {path.name}")
    return prior


def selected_bd_abstentions(run: Path):
    protocol = read(run / "protocol.json")
    freeze = read(run / "PREDICTION_FREEZE.json")
    raw_path = run / "RAW_PREDICTIONS.jsonl"
    if (protocol.get("run_id") != RUN_ID or protocol["proof_phase"]["mode"] !=
            "P1_NATIVE_FIRST_PROOF_ON_ABSTENTION" or
            freeze.get("raw_predictions_sha256") != file_hash(raw_path) or
            freeze.get("labels_accessed") is not False):
        raise ContractError("Frozen native controls or P1 campaign identity failed")
    rows = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines()]
    bd = {row["question_id"]: row for row in rows if row.get("arm") == "BD"}
    if len(rows) != 72 or len(bd) != 24 or set(bd) != set(protocol["question_ids"]):
        raise ContractError("Frozen three-arm prediction set is incomplete")
    selected = []
    for qid in protocol["question_ids"]:
        row = bd[qid]
        prediction = row["prediction"]
        submission = prediction.get("submission", {})
        status, value = prediction.get("status"), submission.get("answer_value")
        if (status == "abstain" and value != "is_blank") or (status == "answer" and value == "is_blank"):
            raise ContractError(f"Malformed frozen BD answer status: {qid}")
        if status == "abstain" and value == "is_blank":
            selected.append(row)
    return protocol, freeze, bd, selected


def _abstention_from_error(question, native, exc):
    return {
        "id": question.id,
        "status": "abstain",
        "answer_type": "scalar",
        "submission": {
            "id": question.id,
            "answer_value": "is_blank",
            "answer_unit": question.answer_unit,
            "ref_id": "is_blank",
            "explanation": "Generated proof remains unresolved under source verification.",
        },
        "proof_attempts": list(getattr(exc, "proof_attempts", ())),
        "rejection": str(exc),
        "failure_stage": getattr(exc, "failure_stage", "source_bound_proof_unresolved"),
        "evidence": list(getattr(exc, "evidence", ())),
        "native_control": getattr(exc, "native_control", native.get("submission")),
        "verification": "unresolved_source_bound_proof",
        "mock_inference": False,
    }


def prepare_live_preflight(run: Path, amendment_path: Path):
    from wattbot.native.production_run import configure_native_environment
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot.native.submission_run import canonical_credit_route, current_worker_check

    configure_native_environment(ROOT)
    load_openrouter(ROOT)
    current_worker_check()
    protocol = read(run / "protocol.json")
    approval = read(run / "authorization.json")
    auth_path = run / "authorization.receipt.json"
    auth = read(auth_path)
    if (approval.get("hard_cap") != "2.00" or approval.get("working_cap") != "1.95" or
            approval.get("maximum_physical_requests") != 144 or
            auth.get("campaign_id") != RUN_ID or auth.get("protocol_sha256") != file_hash(run / "protocol.json")):
        raise ContractError("Existing $2 campaign authorization changed")
    owner = read(run / "ownership_receipt.json")
    from wattbot.generation.api_budget import SharedBudget
    shared = SharedBudget.for_workspace(ROOT)
    shared.authorize_single_writer(run / "ownership_receipt.json")
    data = shared._read()
    if shared.unaccepted_failed_entries() or any(e.get("status") == "reserved" for e in data["entries"]):
        raise ContractError("Unresolved unaccepted SharedBudget failure blocks proof dispatch")
    allocation = (ROOT / "outputs/research/backbone_api_budget/allocations" /
        ("canonical_" + RUN_ID) / "global_budget.json")
    budget_data = read(allocation)
    if any(e.get("status") != "completed" for e in budget_data.get("entries", [])):
        raise ContractError("RunBudget has an ambiguous or incomplete request; quarantine and stop")
    used = sum((money(e.get("actual_cost", 0)) for e in budget_data.get("entries", [])), Decimal(0))
    campaign_remaining = max(Decimal(0), money(protocol["forecast"]["worst_case_usd"]) - used)
    phase_reserve = money(protocol["forecast"]["worst_case_proof_usd"])
    # The completed planner and answer phases were reconciled to authenticated
    # usage and settled. Under the frozen phase-wise policy, current provider
    # credit therefore needs to cover this entire proof phase; RunBudget still
    # enforces the unchanged cumulative $2/$1.95 campaign allocation.
    live_approval = dict(auth, _authorization_path=str(auth_path.resolve()),
        hard_cap=str(used + phase_reserve))
    route = canonical_credit_route(ROOT, protocol, live_approval, allocation)
    if money(route.get("available_after_holds", "0")) < phase_reserve:
        raise ContractError("Current authenticated provider credit cannot cover full remaining proof phase")
    endpoint = route.get("endpoint", {})
    if (endpoint.get("provider_name") != "Wafer" or endpoint.get("tag") != "wafer/us" or
            endpoint.get("model_id") != protocol["model_route"]["model"]):
        raise ContractError("Pinned model/provider route changed")
    shared_receipt = shared.receipt()
    reserve = phase_reserve
    prior_hold_path = run / "PHASE_RESERVATION_PROOF.json"
    prior_hold = read(prior_hold_path) if prior_hold_path.is_file() else None
    proof_events = [event for event in shared._read().get("phase_events", [])
        if event.get("reservation_id") == f"{RUN_ID}:proof" and event.get("event") == "reserved"]
    proof_settlements = [event for event in shared._read().get("phase_events", [])
        if event.get("reservation_id") == f"{RUN_ID}:proof" and event.get("event") == "settled"]
    active_event = proof_events[0] if len(proof_events) == 1 and not proof_settlements else None
    if (len(proof_events) > 1 or len(proof_settlements) > 1 or
            not proof_phase_capacity_is_safe(shared_receipt, prior_hold, active_event,
                run_id=RUN_ID, amount=reserve,
                authorization_sha256=file_hash(run / "authorization.json"),
                protocol_sha256=file_hash(run / "protocol.json"))):
        raise ContractError("SharedBudget cannot safely cover the new or exact active proof-phase reserve")
    if owner.get("hostname") != __import__("socket").gethostname() or owner.get("confirmation_source") != "explicit_user_confirmation":
        raise ContractError("Run-scoped single-writer receipt changed")

    active = latest_live_preflight(run)
    revisions = sorted(run.glob("LIVE_PREFLIGHT_REVISION_*.json"))
    live = dict(route, protocol_sha256=file_hash(run / "protocol.json"),
        authorization_sha256=file_hash(auth_path), remaining_allocation_required=str(phase_reserve),
        shared_budget_receipt=shared_receipt, campaign_cap_usd="2.00",
        campaign_working_cap_usd="1.95", frozen_schedule_worst_case_usd=str(money(protocol["forecast"]["worst_case_usd"])),
        remaining_campaign_worst_case_after_settled_phases_usd=str(campaign_remaining),
        current_phase_required_usd=str(phase_reserve),
        inference_requests=len(budget_data.get("entries", [])), labels_accessed=True,
        passed=True, execution_amendment_sha256=file_hash(amendment_path),
        revision=len(revisions) + 1, previous_receipt_sha256=file_hash(active))
    target = run / f"LIVE_PREFLIGHT_REVISION_{len(revisions) + 1:03d}.json"
    write_once(target, live)
    return live, target, shared, budget_data, reserve


def offline_preflight(run: Path):
    """Rebuild the frozen P1 request bodies without network access or writes."""
    protocol, freeze, bd, abstentions = selected_bd_abstentions(run)
    if file_hash(ROOT / "Score.py") != protocol["scorer_sha256"]:
        raise ContractError("Official scorer changed")
    from wattbot.generation.openrouter_resume import WaferLimit
    limits = WaferLimit(**protocol["limits"])
    limits.validate()
    corpus = Corpus.load(ROOT)
    questions = {row["id"]: Question.from_dict(row) for row in
        read(run / "FRESH_COHORT_MANIFEST.json")["selected_questions"]}
    rows = []
    for raw in abstentions:
        qid = raw["question_id"]
        packets = native_packets(raw["prediction"], corpus)
        prompt = proof_prompt(questions[qid], packets, ())
        kwargs = {"model": limits.model, "messages": [
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            "temperature": 0, "reasoning": {"enabled": False}, "max_tokens": limits.max_output_tokens,
            "response_format": {"type": "json_object"}, "provider": {"max_price": {"request": "0"}}}
        body, _ = limits.request(kwargs)
        wire_bytes = len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if wire_bytes > limits.max_request_bytes:
            raise ContractError(f"P1 request exceeds frozen request guard: {qid} {wire_bytes}")
        rows.append({"question_id": qid, "request_sha256": digest(body),
            "serialized_utf8_bytes": wire_bytes, "evidence_packet_count": len(packets),
            "native_prediction_sha256": _canonical_hash(raw)})
    return {"status": "P1_OFFLINE_PREFLIGHT_PASS", "campaign_id": protocol["run_id"],
        "model": protocol["model_route"]["model"], "provider": protocol["model_route"]["provider"],
        "proof_trigger_question_ids": [row["question_id"] for row in abstentions],
        "maximum_calls": protocol["proof_phase"]["maximum_calls"],
        "per_question_attempt_limit": 2, "first_attempt_request_audits": rows,
        "shared_budget_or_provider_called": False, "labels_read_by_this_preflight": False,
        "native_freeze_sha256": file_hash(run / "PREDICTION_FREEZE.json")}


def main(run: Path):
    run = run.resolve()
    protocol, native_freeze, bd, abstentions = selected_bd_abstentions(run)
    if (protocol["proof_phase"].get("selected_retrieval_arm_at_execution") !=
            "frozen after Phase I/II scoring"):
        raise ContractError("Frozen protocol does not permit post-score retrieval selection")
    selected_path = run / "RETRIEVAL_SELECTION.json"
    selection = {
        "schema": "option-c-retrieval-selection-v1", "campaign_id": RUN_ID,
        "native_scores_sha256": file_hash(run / "OFFICIAL_SCORES.json"),
        "prediction_freeze_sha256": file_hash(run / "PREDICTION_FREEZE.json"),
        "selected_for_proof_ablation": "BD",
        "decision": "CARRY_BD_AS_EXPERIMENTAL_WINNER; retain local candidate B pending proof evaluation and broader confirmation",
        "basis": "Predeclared rule: BD has one source-backed recovery q430, no paired correctness regression, removes one incorrect nonblank q220 answer to abstention, and increases official score; evidence is directional only and not sufficient for promotion.",
        "BF_disposition": "NOT_SELECTED; only q496 exposed nine independently verified table relations, but its answer and row score matched BD; no incremental table quality benefit observed in this cohort.",
        "selected_abstention_question_ids": [row["question_id"] for row in abstentions],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    selection = write_or_reuse_timestamped(selected_path, selection)

    # Exact request construction preflight for one P1 attempt per selected native abstention.
    from wattbot.generation.openrouter_resume import WaferLimit
    from wattbot.corpus.store import Corpus
    from wattbot.contracts import Question
    from wattbot.grounding.scientific import native_packets
    limits = WaferLimit(**protocol["limits"])
    limits.validate()
    corpus = Corpus.load(ROOT)
    questions = {row["id"]: Question.from_dict(row) for row in
        read(run / "FRESH_COHORT_MANIFEST.json")["selected_questions"]}
    preflight_requests = []
    for raw in abstentions:
        qid = raw["question_id"]
        native = raw["prediction"]
        packets = native_packets(native, corpus)
        prompt = proof_prompt(questions[qid], packets, ())
        kwargs = {"model": limits.model, "messages": [
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            "temperature": 0, "reasoning": {"enabled": False}, "max_tokens": limits.max_output_tokens,
            "response_format": {"type": "json_object"}, "provider": {"max_price": {"request": "0"}}}
        body, _ = limits.request(kwargs)
        preflight_requests.append({"question_id": qid, "first_request_sha256": digest(body),
            "serialized_bytes": len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()),
            "evidence_packet_count": len(packets)})
    if any(item["serialized_bytes"] > limits.max_request_bytes for item in preflight_requests):
        raise ContractError("Proof request exceeds frozen request byte guard")
    protocol_sha = file_hash(run / "protocol.json")
    if file_hash(ROOT / "Score.py") != protocol["scorer_sha256"]:
        raise ContractError("Official scorer changed")
    amendment_path = run / "EXECUTION_AMENDMENT_019.json"
    amendment = {
        "schema": "option-c-proof-phasewise-credit-gate-v1", "campaign_id": RUN_ID,
        "previous_amendment_sha256": file_hash(run / "EXECUTION_AMENDMENT_018.json"),
        "protocol_sha256": protocol_sha,
        "authorization_sha256": file_hash(run / "authorization.json"),
        "native_prediction_freeze_sha256": file_hash(run / "PREDICTION_FREEZE.json"),
        "selection_receipt_sha256": file_hash(selected_path),
        "source": str(Path(__file__).resolve()), "source_sha256": file_hash(Path(__file__).resolve()),
        "scope": "Execute only the already frozen P1 proof-on-explicit-abstention phase on selected BD; no native regeneration, retrieval change, verifier, prompt change, or P2 calls.",
        "recovery": {
            "prior_cause": "Whole-campaign worst-case provider credit was rechecked after the planner and answer phases had been completed and settled to authenticated usage; this over-reserved already completed phases and failed by $0.008423044 despite sufficient capacity for the frozen proof phase.",
            "prior_fix": "Apply the previously frozen phase-wise policy: authenticated completed phases remain settled at actual usage; current credit must cover the full proof-phase worst-case reserve. The RunBudget $1.95 working/$2.00 hard cap remains cumulative and unchanged.",
            "prior_wrapper_error": "Initial proof wrapper read a top-level entries field from the BUDGET_LEDGER summary; the canonical physical RunBudget journal is the authoritative entries source.",
            "prior_fix_detail": "Read the canonical campaign allocation ledger directly; no request was dispatched.",
            "prior_import_error": "The proof runner initially imported a reservation helper under the wrong name; the existing helper is `_write_phase_reservation`.",
            "prior_import_fix": "Use the existing canonical append-only phase reservation helper.",
            "prior_source_gate_error": "RunBudget's normal source verifier compares live phasewise infrastructure modules against the pre-amendment protocol hashes.",
            "prior_source_gate_fix": "Install the existing run-scoped source-verifier amendment before constructing RunBudget; preserve all frozen scientific/runtime source hashes.",
            "cause": "On resume, preflight compared free SharedBudget capacity against a phase reserve already held by this exact campaign.",
            "fix": "Validate the immutable proof reservation receipt and matching canonical reservation event, then count that hold once as usable phase capacity.",
            "provider_requests_during_recovery": 0,
        },
        "proof_question_ids": [row["question_id"] for row in abstentions],
        "proof_maximum_attempts_per_question": 2,
        "proof_phase_worst_case_usd": str(money(protocol["forecast"]["worst_case_proof_usd"])),
        "labels_already_read_only_for_frozen_native_scores": True,
        "provider_requests_before_proof": len(read(ROOT / "outputs/research/backbone_api_budget/allocations" /
            ("canonical_" + RUN_ID) / "global_budget.json")["entries"]),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    amendment["receipt_sha256"] = _canonical_hash(amendment)
    amendment = write_or_reuse_timestamped(amendment_path, amendment)

    live, live_path, shared, budget_data, phase_reserve = prepare_live_preflight(run, amendment_path)
    from wattbot.native.campaign_phasewise import _write_phase_reservation, _append_settlement, _active_amendment_path, _install_source_verifier
    from wattbot.generation.api_budget import SharedBudget
    from wattbot.generation.run_budget import RunBudget, latest_live_preflight

    auth_path = run / "authorization.receipt.json"
    _install_source_verifier(run, read(_active_amendment_path(run)))
    budget = RunBudget(ROOT, run, auth_path)
    # Bind the current source code and this proof runner to an append-only fidelity receipt.
    existing_fidelities = sorted(run.glob("FIDELITY_RECEIPT_REVISION_*.json"))
    base_fidelity_path = existing_fidelities[-1] if existing_fidelities else run / "FIDELITY_RECEIPT.json"
    base_fidelity = read(base_fidelity_path)
    if (base_fidelity.get("all_fidelity_gates_passed") is not True or
            base_fidelity.get("protocol_sha256") != protocol_sha):
        raise ContractError("Latest pre-dispatch source fidelity receipt is invalid")
    source_hashes = dict(base_fidelity.get("source_hashes", {}))
    proof_runner_path = str(Path(__file__).resolve())
    for source, expected in source_hashes.items():
        path = Path(source)
        if source == proof_runner_path:
            continue
        if not path.is_file() or file_hash(path) != expected:
            raise ContractError(f"Latest fidelity source hash changed: {path}")
    fidelity_number = len(existing_fidelities) + 1
    fidelity_path = run / f"FIDELITY_RECEIPT_REVISION_{fidelity_number:03d}.json"
    fidelity = dict(base_fidelity)
    source_hashes[proof_runner_path] = file_hash(Path(__file__))
    fidelity.update(revision=fidelity_number, supersedes_receipt_sha256=file_hash(base_fidelity_path),
        source_hashes=source_hashes,
        protocol_sha256=protocol_sha)
    if fidelity_path.exists():
        if read(fidelity_path) != fidelity:
            raise ContractError("Existing proof fidelity receipt conflicts")
    else:
        save(fidelity_path, fidelity)
    budget.authorize_fidelity(fidelity_path, run / "protocol.json")

    evidence = {
        "kind": "P1 native-first proof-on-abstention phase",
        "selected_arm": "BD", "native_freeze_sha256": file_hash(run / "PREDICTION_FREEZE.json"),
        "selection_receipt_sha256": file_hash(selected_path),
        "question_ids": [row["question_id"] for row in abstentions],
        "max_attempts_per_question": 2,
        "preflight_request_hashes": preflight_requests,
        "no_native_regeneration": True,
    }
    amount = money(protocol["forecast"]["worst_case_proof_usd"])
    reservation_receipt = _write_phase_reservation(run, "proof", amount, evidence)
    current_shared = shared.receipt()
    if money(current_shared["remaining_working_dollars"]) < 0:
        raise ContractError("SharedBudget is over working cap after proof reserve")
    active_live = latest_live_preflight(run)
    old_live = read(active_live)
    # The reservation is a hold only; rebind exactly the ledger hash and free capacity delta.
    from wattbot.native.campaign_phasewise import _refresh_preflight_after_phase_hold
    rebound_path = _refresh_preflight_after_phase_hold(run, reservation_receipt)
    refreshed = read(rebound_path)
    if (money(refreshed["available_after_holds"]) < money(refreshed["remaining_allocation_required"]) or
            refreshed.get("execution_amendment_sha256") != file_hash(amendment_path)):
        raise ContractError("Refreshed live provider/budget receipt fails after proof reserve")

    environment = execution_environment()
    if not environment.get("key_available") or not environment.get("http_worker", {}).get("key_available"):
        raise ContractError("OpenRouter credentials unavailable to native worker")
    allocation = ROOT / "outputs/research/backbone_api_budget/allocations" / ("canonical_" + RUN_ID) / "global_budget.json"
    budget = RunBudget(ROOT, run, auth_path)
    budget.authorize_fidelity(fidelity_path, run / "protocol.json")
    existing_entries = budget._read()["entries"]
    if len(existing_entries) >= 144:
        raise ContractError("Campaign physical request ceiling exhausted")
    if any(e.get("status") != "completed" for e in existing_entries):
        raise ContractError("A failed/ambiguous physical request blocks the proof phase")

    output_dir = run / "proof_phase"
    output_dir.mkdir(exist_ok=True)
    control_dir = output_dir / "questions"
    control_dir.mkdir(exist_ok=True)
    from wattbot.native.scientific_run import ProofCompletion
    from wattbot.contracts import EvidenceError
    from wattbot.grounding.scientific import native_packets
    from wattbot.generation.run_budget import latest_live_preflight
    from wattbot.storage import run_lock

    question_rows = {q["id"]: q for q in read(run / "FRESH_COHORT_MANIFEST.json")["selected_questions"]}
    proof_manifest_path = output_dir / "checkpoint_hashes.json"
    proof_manifest = read(proof_manifest_path) if proof_manifest_path.exists() else {}
    result_by_qid = {}
    # Include explicit non-trigger controls in P1 using exact frozen BD predictions.
    abstention_ids = {row["question_id"] for row in abstentions}
    for qid, row in bd.items():
        if qid not in abstention_ids:
            result_by_qid[qid] = {"id": qid, "policy": "P1_NATIVE_PRESERVED_NO_TRIGGER",
                "submission": row["prediction"]["submission"], "native_prediction_sha256": _canonical_hash(row),
                "proof_calls": [], "source_arm": "BD", "reused_native_response": True}
    corpus = Corpus.load(ROOT)
    for index, raw in enumerate(abstentions, 1):
        qid = raw["question_id"]
        target = control_dir / f"{qid}.json"
        if target.exists():
            record = read(target)
            if proof_manifest.get(qid) != file_hash(target) or record.get("native_prediction_sha256") != _canonical_hash(raw):
                raise ContractError(f"Existing proof checkpoint changed: {qid}")
            result_by_qid[qid] = record
            continue
        question = Question.from_dict(question_rows[qid])
        native = raw["prediction"]
        packets = native_packets(native, corpus)
        completion = ProofCompletion(budget, limits, protocol["proof_phase"]["tag"], qid,
            max_calls=2)
        started = time.monotonic()
        try:
            result = refine(question, native, packets, completion, max_attempts=2,
                reject_native_fallback=True)
        except EvidenceError as exc:
            if not getattr(exc, "proof_attempts", None) or not getattr(exc, "native_control", None):
                raise
            result = _abstention_from_error(question, native, exc)
        for key, expected in (("id", qid),):
            if result.get(key) != expected:
                raise ContractError(f"Proof result identity mismatch: {qid}")
        result["policy"] = "P1_NATIVE_FIRST_PROOF_ON_ABSTENTION"
        result["native_prediction_sha256"] = _canonical_hash(raw)
        result["native_request_sha256"] = raw["request_sha256"]
        result["calls"] = completion.calls
        result["max_attempts"] = 2
        result["elapsed_seconds"] = time.monotonic() - started
        result["source_arm"] = "BD"
        result["reused_native_response"] = False
        safe = safe_json(result)
        save(target, safe)
        proof_manifest[qid] = file_hash(target)
        save(proof_manifest_path, proof_manifest)
        result_by_qid[qid] = safe
        print(f"[{index}/{len(abstentions)}] {qid}: {safe.get('status')}, proof_calls={len(completion.calls)}", flush=True)

    if set(result_by_qid) != set(protocol["question_ids"]):
        raise ContractError("Incomplete P1 cohort; no proof prediction freeze")
    ordered = [result_by_qid[qid] for qid in protocol["question_ids"]]
    freeze_path = output_dir / "PREDICTION_FREEZE.json"
    freeze = {
        "schema": "option-c-p1-proof-prediction-freeze-v1", "campaign_id": RUN_ID,
        "protocol_sha256": protocol_sha, "selected_arm": "BD",
        "native_prediction_freeze_sha256": file_hash(run / "PREDICTION_FREEZE.json"),
        "question_ids": protocol["question_ids"], "prediction_count": len(ordered),
        "proof_trigger_question_ids": sorted(abstention_ids),
        "proof_prediction_hashes": {qid: _canonical_hash(result_by_qid[qid]) for qid in protocol["question_ids"]},
        "labels_accessed": False, "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    freeze["receipt_sha256"] = _canonical_hash(freeze)
    predictions_path = output_dir / "PREDICTIONS_P1.jsonl"
    payload = "".join(json.dumps(item, sort_keys=True, ensure_ascii=False) + "\n" for item in ordered)
    if predictions_path.exists():
        if predictions_path.read_text(encoding="utf-8") != payload:
            raise ContractError("Frozen P1 predictions archive differs")
    else:
        predictions_path.write_text(payload, encoding="utf-8", newline="\n")
    if freeze_path.exists():
        prior_freeze = read(freeze_path)
        if any(prior_freeze.get(key) != freeze.get(key) for key in (
                "schema", "campaign_id", "protocol_sha256", "selected_arm",
                "native_prediction_freeze_sha256", "question_ids", "prediction_count",
                "proof_trigger_question_ids", "proof_prediction_hashes", "labels_accessed")):
            raise ContractError("Existing P1 freeze conflicts with completed proof checkpoints")
        freeze = prior_freeze
    else:
        write_once(freeze_path, freeze)

    # Score P1 only after its complete immutable freeze.
    from wattbot.native.benchmark import load_inputs
    from wattbot.evaluation import grade_rows
    gold_rows = []
    import csv
    with (ROOT / "data/raw/train_QA.csv").open(encoding="utf-8-sig", newline="") as handle:
        for item in csv.DictReader(handle):
            if item["id"] in set(protocol["question_ids"]):
                gold_rows.append({k: item[k] for k in ("id", "answer_value", "answer_unit", "ref_id")})
    if len(gold_rows) != 24 or file_hash(ROOT / "Score.py") != protocol["scorer_sha256"]:
        raise ContractError("Authorized scoring labels or unchanged scorer unavailable")
    p1 = {qid: dict(result_by_qid[qid], submission=result_by_qid[qid]["submission"])
          for qid in protocol["question_ids"]}
    bd_predictions = {row["question_id"]: row["prediction"] for row in bd.values()}
    scores = {
        "P0_BD": grade_rows(ROOT, gold_rows, [bd_predictions[qid]["submission"] for qid in protocol["question_ids"]], bd_predictions),
        "P1_BD_PROOF_ON_ABSTENTION": grade_rows(ROOT, gold_rows,
            [p1[qid]["submission"] for qid in protocol["question_ids"]], p1),
    }
    score_receipt = {"schema": "option-c-p1-proof-scores-v1", "campaign_id": RUN_ID,
        "prediction_freeze_sha256": file_hash(freeze_path), "scorer_sha256": file_hash(ROOT / "Score.py"),
        "scores": scores, "physical_proof_calls": sum(len(x.get("calls", [])) for x in ordered),
        "proof_question_count": len(abstentions), "labels_accessed_after_freeze": True,
        "actual_proof_cost_usd": str(sum((money(call.get("actual_dollars", 0))
            for item in ordered for call in item.get("calls", [])), Decimal(0)))}
    score_path = output_dir / "OFFICIAL_SCORES_P1.json"
    write_once(score_path, score_receipt)
    settlement = _append_settlement(run, "proof", budget, reservation_receipt)
    final_shared = shared.receipt()
    final_ledger = budget._read()
    campaign_actual = budget.charged(final_ledger)
    final = {"schema": "option-c-proof-phase-receipt-v1", "campaign_id": RUN_ID,
        "status": "PROOF_PHASE_COMPLETED_AND_SCORED", "selected_retrieval": "BD_EXPERIMENTAL_NOT_PROMOTED",
        "selected_proof_policy": "P1_NATIVE_FIRST_PROOF_ON_ABSTENTION_EXPERIMENTAL",
        "candidate_sha256": file_hash(ROOT / "configs/inference/candidate.json"),
        "candidate_changed": False, "native_scores_sha256": file_hash(run / "OFFICIAL_SCORES.json"),
        "proof_scores_sha256": file_hash(score_path), "proof_settlement_sha256": settlement["receipt_sha256"],
        "run_budget_actual_exposure_usd": str(campaign_actual),
        "physical_request_count": len(final_ledger["entries"]),
        "remaining_campaign_authorization_usd": str(Decimal("2.00") - campaign_actual),
        "unresolved_run_budget_entries": sum(e.get("status") != "completed" for e in final_ledger["entries"]),
        "shared_budget": final_shared, "submission_readiness": "BLOCKED_REQUIRES_EXTERNAL_FULL_RUN_RULES_AND_KAGGLE_CREDENTIAL_PREFLIGHT",
        "completion_note": "P2 production proof profile was not run: the frozen campaign authorizes only the P1 proof-on-explicit-abstention phase; no Kaggle submission was performed.",
        "proof_completed_at_utc": datetime.now(timezone.utc).isoformat()}
    write_or_reuse_timestamped(run / "PROOF_PHASE_RECEIPT.json", final,
        timestamp_key="proof_completed_at_utc")
    return final


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--offline-preflight", action="store_true")
    args = parser.parse_args()
    try:
        if args.offline_preflight:
            print(json.dumps(offline_preflight(args.run_dir.resolve()), indent=2))
            raise SystemExit(0)
        print(json.dumps(main(args.run_dir), indent=2))
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
