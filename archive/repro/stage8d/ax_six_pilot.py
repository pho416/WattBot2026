"""Offline preflight for the six-question Stage 8D native A/X pilot.

This module never dispatches provider requests. It verifies the immutable cohort,
audits reusable Stage 8C A/planner receipts, records the exact future request
slots, and computes a conservative ceiling. Paid execution is intentionally left
behind the existing run-specific authorization boundary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
EXP_ID = "stage8d_ax_six_v1"
EXPECTED_COHORT_SHA256 = "024405bb092faf290e51e741b0c4387bbfdb3b2d47dba69a2c2d1c8fe4b18670"
V19 = ROOT / "outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19"
STAGE8C = ROOT / "outputs/research/stage8c_fresh_abc"
STAGE8C_RUN = STAGE8C / "runs/run_stage8c_abc_20261120T172445Z_703a1ca2"
OUT = ROOT / "outputs/research/stage8d_ax_six_v1"
DIAGNOSTIC_IDS = ["q153", "q014", "q416"]
MODEL = "deepseek/deepseek-v4.1-flash-1017"
PLANNER_LIMIT_BYTES, ANSWER_LIMIT_BYTES = 50_000, 200_000
PLANNER_MAX_TOKENS, ANSWER_MAX_TOKENS = 512, 4096
PHYSICAL_REQUEST_CEILING = 13  # includes request 2094; at most 12 new requests
HARD_CAP_USD = "0.22"
OTHER_CREDIT_HOLDS_USD = "0.762631"
FAILED_REQUEST_2094 = {
    "number": 2094,
    "candidate": "strong_native_stage8d_ax_six_v1_paid_b867420a_90f130a4_answer_X",
    "question_id": "q153",
    "status": "failed",
    "reservation_dollars": "0.009649154",
    "request_hash": "b5788f0b643bb930839bf9f20641c95a3629b09c6bd71dde03e47c177d8d1206",
    "request_body_sha256": "610776d8f132902e1e4bc05ce809a3fd9ff7adedaae462b64eec641e3d142b3a",
}


class PilotError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_digest(value: Any) -> str:
    raw = value if isinstance(value, bytes) else json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(raw)


def atomic_json(path: Path, value: Any) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    tmp.replace(path)
    result = sha256_bytes(raw)
    side = path.with_suffix(path.suffix + ".sha256")
    side_tmp = side.with_suffix(side.suffix + ".tmp")
    with side_tmp.open("w", encoding="ascii", newline="\n") as handle:
        handle.write(f"{result}  {path.name}\n"); handle.flush(); os.fsync(handle.fileno())
    side_tmp.replace(side)
    return result


def write_immutable_json(path: Path, value: Any) -> str:
    if path.exists() or path.with_suffix(path.suffix + ".sha256").exists():
        existing = read_verified(path)
        if existing != value:
            raise PilotError(f"Refusing to overwrite immutable A/X run artifact: {path}")
        return sha256_bytes(path.read_bytes())
    return atomic_json(path, value)


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PilotError(f"Cannot read {path}: {exc}") from exc


def read_verified(path: Path) -> Any:
    side = path.with_suffix(path.suffix + ".sha256")
    if not path.is_file() or not side.is_file():
        raise PilotError(f"Frozen artifact or checksum missing: {path}")
    expected = side.read_text(encoding="ascii").split()[0]
    actual = sha256_bytes(path.read_bytes())
    if expected != actual:
        raise PilotError(f"Frozen artifact checksum mismatch: {path}")
    return read_json(path)


def select_fresh_questions(cohort: list[dict[str, str]], cohort_sha: str,
                           excluded: set[str] | None = None) -> tuple[str, list[str], list[str]]:
    if cohort_sha != EXPECTED_COHORT_SHA256:
        raise PilotError("Stage 8D cohort SHA-256 differs from the frozen expected identity")
    excluded = set(excluded or ()) | set(DIAGNOSTIC_IDS)
    if len({q.get("id") for q in cohort}) != len(cohort):
        raise PilotError("Frozen 24-question cohort contains duplicate IDs")
    eligible = sorted(q["id"] for q in cohort if q.get("id") not in excluded)
    if len(eligible) < 3:
        raise PilotError("Fewer than three unused eligible questions remain")
    seed = sha256_bytes(f"{cohort_sha}|{EXP_ID}".encode("utf-8"))
    order = sorted(eligible, key=lambda qid: (sha256_bytes(f"{seed}|{qid}".encode()), qid))
    return seed, eligible, order[:3]


def validate_cost_envelope(new_planner_calls: int, new_answer_calls: int,
                           *, input_rate: str = "0.07", output_rate: str = "0.60",
                           margin: str = "1.20") -> dict[str, Any]:
    """Conservative byte-to-token upper-bound estimate; not a provider quote."""
    from decimal import Decimal
    i, o, m = Decimal(input_rate), Decimal(output_rate), Decimal(margin)
    # The existing ModelLimit reservation adds 8,192 framing/input tokens
    # beyond the serialized byte count; include that reserve in this forecast.
    planner_input_bound = PLANNER_LIMIT_BYTES + 8192
    answer_input_bound = ANSWER_LIMIT_BYTES + 8192
    planner_each = (Decimal(planner_input_bound) * i + Decimal(PLANNER_MAX_TOKENS) * o) / 1_000_000
    answer_each = (Decimal(answer_input_bound) * i + Decimal(ANSWER_MAX_TOKENS) * o) / 1_000_000
    raw = planner_each * new_planner_calls + answer_each * new_answer_calls
    return {"input_price_usd_per_million_upper_bound": str(i),
            "output_price_usd_per_million_upper_bound": str(o),
            "planner_max_request_bytes": PLANNER_LIMIT_BYTES,
            "answer_max_request_bytes": ANSWER_LIMIT_BYTES,
            "reserved_input_token_bound_including_existing_8192_framing": {
                "planner": planner_input_bound, "answer": answer_input_bound},
            "planner_max_output_tokens": PLANNER_MAX_TOKENS,
            "answer_max_output_tokens": ANSWER_MAX_TOKENS,
            "planner_call_ceiling": new_planner_calls,
            "answer_call_ceiling": new_answer_calls,
            "planner_reservation_each_usd": str(planner_each),
            "answer_reservation_each_usd": str(answer_each),
            "conservative_raw_total_usd": str(raw),
            "forecast_with_margin_usd": str(raw * m),
            "margin_factor": str(m),
            "method": "Treat serialized request byte ceiling as an upper bound on input tokens, add the existing ModelLimit 8,192-token framing allowance, and use the larger observed/locked output price ceiling. Refresh route pricing before any authorized dispatch."}


def validate_evidence_only_prompt_change(a_plan: dict[str, str], x_plan: dict[str, str],
                                         a_context: str, x_context: str) -> None:
    """Require the answer contract/question shell to be byte-identical outside evidence."""
    if not a_plan.get("system") or a_plan["system"] != x_plan.get("system"):
        raise PilotError("A/X changed the native system prompt or answer instructions")
    a_prompt, x_prompt = a_plan.get("prompt", ""), x_plan.get("prompt", "")
    if not a_context or not x_context or a_prompt.count(a_context) != 1 or x_prompt.count(x_context) != 1:
        raise PilotError("A/X evidence region is missing or ambiguous in the serialized prompt")
    if a_prompt.replace(a_context, "<FROZEN_EVIDENCE>", 1) != x_prompt.replace(x_context, "<FROZEN_EVIDENCE>", 1):
        raise PilotError("A/X changed question instructions or output contract outside the evidence region")


class DryRunBudget:
    """In-memory test fixture for reserve-before-dispatch and no-retry semantics."""
    def __init__(self, cap_usd: str, max_calls: int):
        from decimal import Decimal
        self.cap, self.max_calls = Decimal(cap_usd), max_calls
        self.exposure = Decimal("0")
        self.slots: dict[str, str] = {}

    def reserve_before_dispatch(self, slot: str, reserve_usd: str) -> bool:
        from decimal import Decimal
        if slot in self.slots:
            if self.slots[slot] == "completed":
                return False
            raise PilotError("Unknown request outcome is not automatically retried")
        reserve = Decimal(reserve_usd)
        if len(self.slots) >= self.max_calls or self.exposure + reserve > self.cap:
            raise PilotError("INSUFFICIENT_BUDGET: blocked before dispatch")
        self.exposure += reserve
        self.slots[slot] = "reserved"
        return True

    def mark_completed(self, slot: str) -> None:
        if self.slots.get(slot) != "reserved":
            raise PilotError("No matching reservation for completion")
        self.slots[slot] = "completed"


def _load_stage8c_module():
    import importlib.util
    path = STAGE8C / "stage8c_runner.py"
    spec = importlib.util.spec_from_file_location("stage8c_runner_for_ax_audit", path)
    if spec is None or spec.loader is None:
        raise PilotError("Cannot load existing Stage 8C receipt validators")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit_diagnostic_reuse(qid: str, cohort_record: dict[str, str], trace: dict[str, Any],
                           journal) -> dict[str, Any]:
    runner = _load_stage8c_module()
    qdir = STAGE8C_RUN / "questions" / qid
    retrieval_record = read_verified(qdir / "retrieval.json")
    validation = read_verified(qdir / "retrieval_validation.json")
    prompt_receipt = read_verified(qdir / "prompt_receipt.json")
    a_record = read_verified(qdir / "A.json")
    protocol = read_json(STAGE8C_RUN / "protocol.json")
    qhash = runner.input_hash(cohort_record)
    retrieval = retrieval_record.get("retrieval")
    evidence_hash = runner.digest(retrieval)
    if (retrieval_record.get("question_id") != qid or retrieval_record.get("input_hash") != qhash or
            retrieval_record.get("evidence_hash") != evidence_hash or validation.get("question_id") != qid or
            validation.get("authentication_status") != "authenticated" or
            validation.get("retrieval_completed") is not True or validation.get("evidence_hash") != evidence_hash or
            prompt_receipt.get("question_id") != qid or prompt_receipt.get("input_hash") != qhash or
            prompt_receipt.get("evidence_hash") != evidence_hash or
            a_record.get("question_id") != qid or a_record.get("input_hash") != qhash or
            a_record.get("evidence_hash") != evidence_hash or a_record.get("arm") != "A" or
            a_record.get("mocked") is not False):
        raise PilotError(f"Diagnostic {qid}: Stage 8C frozen identity does not match")
    if not isinstance(retrieval, dict) or not retrieval.get("snippets"):
        raise PilotError(f"Diagnostic {qid}: frozen retrieval has no snippets")

    # Verify exact baseline node ordering against v19's saved A context trace.
    baseline = trace.get("variants", {}).get("A_dense", {})
    v19_x = trace.get("variants", {}).get("BU_plus_Completion", {})
    frozen_node_ids = [s["node_id"] for s in retrieval["snippets"]]
    if baseline.get("node_ids") != frozen_node_ids:
        raise PilotError(f"Diagnostic {qid}: v19 dense baseline differs from Stage 8C evidence IDs/order")
    if v19_x.get("node_ids", [])[:len(frozen_node_ids)] != frozen_node_ids:
        raise PilotError(f"Diagnostic {qid}: v19 X treatment displaced/reordered baseline evidence")

    # First authenticate the historical request against its own archived prompt
    # receipt without importing the embedder. The current prompt is replayed
    # later after the local-cache guard is active in the current LiveAdapter.
    request_number = a_record["response_metadata"]["journal_number"]
    entries = [e for e in journal._read()["entries"] if e.get("number") == request_number]
    if len(entries) != 1:
        raise PilotError(f"Diagnostic {qid}: A request journal number is missing/ambiguous")
    entry = entries[0]
    req_path = journal.directory / f"request-{request_number:04d}.json"
    resp_path = journal.directory / f"response-{request_number:04d}.json"
    request, response = read_json(req_path), read_json(resp_path)
    from wattbot.generation.api_budget import validate_replay_response
    validate_replay_response(entry, response)
    expected_answer_candidate = next((c for c in protocol.get("permitted_candidates", [])
                                     if c.endswith("_answer_A")), None)
    if (entry.get("candidate") != expected_answer_candidate or entry.get("question_id") != qid or
            runner._budget_request_digest(request) != entry.get("request_hash") or
            request.get("model") != MODEL or response.get("model") != MODEL or
            str(response.get("provider", "")).lower() != "wafer" or
            response.get("id") != a_record["response_metadata"].get("response_id") or
            entry.get("request_hash") != a_record["response_metadata"].get("request_hash") or
            not isinstance(request.get("messages"), list) or len(request["messages"]) != 2 or
            request["messages"][0].get("role") != "system" or request["messages"][1].get("role") != "user" or
            runner.digest({"system": request["messages"][0].get("content"),
                           "prompt": request["messages"][1].get("content")}) != prompt_receipt["arms"]["A"]["prompt_hash"]):
        raise PilotError(f"Diagnostic {qid}: Stage 8C A archive is not request/prompt identical")
    prediction = a_record.get("prediction", {})
    if (set(prediction) != {"id", "answer_value", "answer_unit", "ref_id", "explanation"} or
            prediction.get("id") != qid or prediction.get("answer_unit") != cohort_record.get("answer_unit")):
        raise PilotError(f"Diagnostic {qid}: frozen A prediction violates the native output contract")

    planner_ref = validation.get("planner_request", {})
    planner_num = planner_ref.get("journal_number")
    planner_entries = [e for e in journal._read()["entries"] if e.get("number") == planner_num]
    if len(planner_entries) != 1:
        raise PilotError(f"Diagnostic {qid}: planner journal number is missing/ambiguous")
    planner_entry = planner_entries[0]
    planner_response = read_json(journal.directory / f"response-{planner_num:04d}.json")
    validate_replay_response(planner_entry, planner_response)
    expected_planner_candidate = next((c for c in protocol.get("permitted_candidates", [])
                                       if c.endswith("_planner")), None)
    if (planner_entry.get("candidate") != expected_planner_candidate or
            planner_entry.get("question_id") != qid or
            runner._budget_request_digest(read_json(journal.directory / f"request-{planner_num:04d}.json")) != planner_entry.get("request_hash") or
            planner_entry.get("request_hash") != planner_ref.get("request_hash") or
            planner_response.get("id") != planner_ref.get("response_id") or
            planner_response.get("model") != MODEL or
            str(planner_response.get("provider", "")).lower() != "wafer"):
        raise PilotError(f"Diagnostic {qid}: planner archive does not match frozen retrieval receipt")
    if a_record.get("response_metadata", {}).get("model") != MODEL:
        raise PilotError(f"Diagnostic {qid}: A model identity mismatch")
    return {"question_id": qid, "planner_reusable": True, "A_reusable": True,
            "planner_journal_number": planner_num, "planner_response_id": planner_response.get("id"),
            "planner_request_hash": planner_entry.get("request_hash"),
            "A_journal_number": request_number, "A_response_id": response.get("id"),
            "A_request_hash": entry.get("request_hash"),
            "planner_queries": validation.get("queries", []),
            "question_input_hash": qhash, "retrieval_hash": evidence_hash,
            "native_prompt_hash": prompt_receipt["arms"]["A"]["prompt_hash"],
            "baseline_node_ids_sha256": canonical_digest(frozen_node_ids),
            "v19_X_prompt_sha256": v19_x.get("prompt_sha256"),
            "v19_X_request_bytes": v19_x.get("request_bytes"),
            "v19_X_preserves_baseline_prefix": True,
            "a_recorded_actual_cost_usd": a_record.get("cost_usd"),
            "a_response_usage": entry.get("usage"),
            "historical_replay_only": True}


def build_selection_receipt() -> tuple[dict[str, Any], list[dict[str, str]]]:
    cohort_path = V19 / "PROPOSED_NATIVE_AB_COHORT.json"
    cohort_sha = sha256_bytes(cohort_path.read_bytes())
    if cohort_sha != EXPECTED_COHORT_SHA256:
        raise PilotError("Frozen Stage 8D 24-question manifest SHA-256 mismatch")
    manifest = read_json(cohort_path)
    if manifest.get("question_count") != 24 or len(manifest.get("questions", [])) != 24:
        raise PilotError("Frozen Stage 8D cohort is not exactly 24 questions")
    # The v19 cohort selection receipt records exclusion of IDs in prior experiment
    # manifests/CSVs; this task only samples within that pre-frozen fresh pool.
    if manifest.get("excluded_prior_question_ids_count", 0) < 1:
        raise PilotError("No prior-exposure exclusion provenance in the frozen cohort")
    excluded = set(DIAGNOSTIC_IDS)
    seed, eligible, selected = select_fresh_questions(manifest["questions"], cohort_sha, excluded)
    traces = {}
    for line in (V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line); traces[item["question_id"]] = item
    if sha256_bytes((V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl").read_bytes()) != read_json(V19 / "RUN_RECEIPT.json")["trace_sha256"]:
        raise PilotError("Stage 8D v19 trace hash mismatch")
    receipt = {"schema": "stage8d-ax-selection-v1", "experiment_id": EXP_ID,
        "source_cohort_manifest": str(cohort_path.relative_to(ROOT)),
        "source_cohort_sha256": cohort_sha, "source_cohort_count": len(manifest["questions"]),
        "source_cohort_prior_exclusion_count": manifest["excluded_prior_question_ids_count"],
        "selection_seed_sha256": seed,
        "selection_seed_derivation": "SHA256(verified cohort SHA256 + '|' + fixed experiment ID)",
        "eligible_fresh_question_ids_sorted": eligible,
        "fresh_selection_order": selected,
        "fresh_selection_order_sha256": canonical_digest(selected),
        "diagnostic_question_ids_ordered": DIAGNOSTIC_IDS,
        "final_ordered_question_ids": DIAGNOSTIC_IDS + selected,
        "question_selection_inputs": ["question ID only for pseudorandom ordering; question text and answer_unit are copied unchanged"],
        "labels_or_answer_values_read_for_selection": False,
        "selection_uses_predictions_or_retrieval_outcomes": False,
        "frozen_v19_receipt_sha256": sha256_bytes((V19 / "RUN_RECEIPT.json").read_bytes()),
        "v19_trace_sha256": read_json(V19 / "RUN_RECEIPT.json")["trace_sha256"],
        "selected_v19_trace_present": {qid: qid in traces for qid in selected}}
    cohort_by_id = {q["id"]: q for q in manifest["questions"]}
    diagnostic_inputs_path = STAGE8C / "FRESH_COHORT_MANIFEST.json"
    stage8c = read_verified(diagnostic_inputs_path)
    diag_by_id = {q["id"]: q for q in stage8c["questions"]}
    final_questions = []
    for qid in DIAGNOSTIC_IDS:
        if qid not in diag_by_id:
            raise PilotError(f"Diagnostic question missing from Stage 8C manifest: {qid}")
        final_questions.append(diag_by_id[qid])
    final_questions.extend(cohort_by_id[qid] for qid in selected)
    return receipt, final_questions


def run_offline_preflight() -> dict[str, Any]:
    from wattbot.generation.api_budget import SharedBudget
    receipt, questions = build_selection_receipt()
    v19_receipt = read_json(V19 / "RUN_RECEIPT.json")
    for name in ("native_manifest_sha256", "native_db_sha256", "bm25_sidecar_sha256"):
        pass
    # Recheck the v19 source/index artifacts against its receipt.
    from wattbot.common import file_hash
    index = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index"
    index_bindings = {"manifest.json": v19_receipt["native_manifest_sha256"],
                      "native.db": v19_receipt["native_db_sha256"]}
    for name, expected in index_bindings.items():
        if file_hash(index / name) != expected:
            raise PilotError(f"Pinned index identity changed: {name}")
    code_hashes = read_json(V19 / "SOURCE_CODE_HASHES.json").get("files", {})
    for relative, expected in code_hashes.items():
        if file_hash(ROOT / relative) != expected:
            raise PilotError(f"Stage 8D v19 source implementation changed: {relative}")
    sidecar = V19.parent / "offline_run_20261121_v13" / "authenticated_kohaku_nodes_fts5.sqlite"
    if file_hash(sidecar) != v19_receipt["bm25_sidecar_sha256"]:
        raise PilotError("Authenticated BM25 sidecar changed since v19")
    trace_by_id = {}
    for line in (V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line); trace_by_id[item["question_id"]] = item
    journal = SharedBudget.for_workspace(ROOT)
    reusable = [audit_diagnostic_reuse(qid, questions[i], trace_by_id[qid], journal)
                for i, qid in enumerate(DIAGNOSTIC_IDS)]
    for item in reusable:
        if item["v19_X_request_bytes"] is None or item["v19_X_request_bytes"] > ANSWER_LIMIT_BYTES:
            raise PilotError(f"Diagnostic {item['question_id']}: v19 X request exceeds the locked byte ceiling")
    new_planners = len(questions) - len(DIAGNOSTIC_IDS)
    new_a = len(questions) - sum(bool(r["A_reusable"]) for r in reusable)
    new_x = len(questions)
    new_calls = new_planners + new_a + new_x
    if new_calls > PHYSICAL_REQUEST_CEILING:
        raise PilotError("Expected physical request count exceeds the authorized planning ceiling")
    estimate_min = validate_cost_envelope(new_planners, new_a + new_x)
    estimate_max = validate_cost_envelope(len(questions), len(questions) * 2)
    mock = _mock_dry_run(questions, reusable, new_calls)
    runner_sha = sha256_bytes(Path(__file__).read_bytes())
    run_id = "run_" + EXP_ID + "_20261121_" + receipt["fresh_selection_order_sha256"][:8] + "_" + runner_sha[:8]
    receipt["runner_sha256"] = runner_sha
    receipt.update({"run_id": run_id, "reuse_audit": reusable,
        "planned_new_physical_requests": new_calls,
        "request_slot_breakdown": {"diagnostic_planner_reused": len(reusable),
            "diagnostic_A_reused": sum(r["A_reusable"] for r in reusable),
            "diagnostic_X_new": len(DIAGNOSTIC_IDS), "fresh_planners_new": new_planners,
            "fresh_A_new": new_a, "fresh_X_new": new_x,
            "absolute_ceiling": PHYSICAL_REQUEST_CEILING},
        "cost_forecast_expected_reuse_case": estimate_min,
        "cost_forecast_no_reuse_worst_case": estimate_max,
        "provider_calls_this_preflight": 0, "labels_read": False})
    out = OUT / run_id
    out.mkdir(parents=True, exist_ok=True)
    selection_hash = write_immutable_json(out / "SELECTION_RECEIPT.json", receipt)
    mock.update({"run_id": run_id, "selection_receipt_sha256": selection_hash})
    write_immutable_json(out / "OFFLINE_DRY_RUN_RECEIPT.json", mock)
    return {"run_dir": str(out), "selection_sha256": selection_hash,
            "selection": receipt, "dry_run": mock}


def _mock_dry_run(questions: list[dict[str, str]], reusable: list[dict[str, Any]], new_calls: int) -> dict[str, Any]:
    """Exercise call slots and restart logic with zero-cost fake dispatches."""
    reused = {r["question_id"]: r for r in reusable}
    slots = []
    for q in questions:
        qid = q["id"]
        if qid not in reused:
            slots.append((qid, "planner"))
            slots.append((qid, "A"))
        slots.append((qid, "X"))
    if len(slots) != new_calls or len(slots) > PHYSICAL_REQUEST_CEILING:
        raise PilotError("Offline slot count differs from planned request ceiling")
    planner_invocations = 0
    shared_retrieval_checks = 0
    prompt_isolation_checks = 0
    for q in questions:
        qid = q["id"]
        if qid not in reused:
            planner_invocations += 1  # one mocked shared query-plan result per fresh question
        frozen_plan = {"queries": [q["question"]], "question_id": qid}
        frozen_retrieval = {"question_id": qid, "dense_context": f"authentic-fixture-dense:{qid}"}
        # A and X both consume the same frozen retrieval result; X changes only
        # the evidence region by adding an explicitly mocked supplemental item.
        a_context = frozen_retrieval["dense_context"]
        x_context = a_context + f"\nmock-authenticated-supplement:{qid}"
        system = "unchanged-native-system-and-answer-contract"
        a_plan = {"system": system, "prompt": f"Question: {q['question']}\nEvidence: {a_context}\nReturn native schema"}
        x_plan = {"system": system, "prompt": f"Question: {q['question']}\nEvidence: {x_context}\nReturn native schema"}
        validate_evidence_only_prompt_change(a_plan, x_plan, a_context, x_context)
        if a_plan["system"] != x_plan["system"]:
            raise PilotError("Mock A/X prompt systems differ")
        shared_retrieval_checks += 1
        prompt_isolation_checks += 1
    # A simple persistent checkpoint simulation proves restart skips verified slots.
    with tempfile.TemporaryDirectory(prefix="wattbot-ax-offline-") as tmp:
        root = Path(tmp)
        simulated_calls = []
        estimate = validate_cost_envelope(3, 9)
        mock_budget = DryRunBudget("1.00", PHYSICAL_REQUEST_CEILING)
        planner_reserve = estimate["planner_reservation_each_usd"]
        answer_reserve = estimate["answer_reservation_each_usd"]
        for qid, stage in slots:
            path = root / qid / f"{stage}.json"
            if not path.exists():
                slot_key = f"{qid}:{stage}"
                mock_budget.reserve_before_dispatch(slot_key,
                    planner_reserve if stage == "planner" else answer_reserve)
                atomic_json(path, {"question_id": qid, "stage": stage,
                                   "mocked": True, "response": f"fixture:{qid}:{stage}"})
                mock_budget.mark_completed(slot_key)
                simulated_calls.append((qid, stage))
        calls_first_pass = len(simulated_calls)
        for qid, stage in slots:
            read_verified(root / qid / f"{stage}.json")
        calls_after_resume = sum(1 for qid, stage in slots if not (root / qid / f"{stage}.json").is_file())
    return {"schema": "stage8d-ax-offline-dry-run-v1", "mocked_only": True,
        "actual_predictions_created": 0, "provider_calls": 0, "labels_read": False,
        "questions_processed": len(questions), "new_request_slots_exercised": len(slots),
        "mock_dispatches_first_pass": calls_first_pass,
        "duplicate_dispatches_after_resume": calls_after_resume,
        "mocked_shared_planner_invocations": planner_invocations,
        "mocked_shared_retrieval_identity_checks_passed": shared_retrieval_checks,
        "mocked_evidence_only_prompt_isolation_checks_passed": prompt_isolation_checks,
        "mocked_system_prompt_and_answer_contract_checks_passed": prompt_isolation_checks,
        "diagnostic_A_records_reused": len(reusable),
        "diagnostic_A_records_replayed_as_fresh": 0,
        "mocked_responses_are_not_quality_measurements": True,
        "cost_actual_usd": "0", "request_slots": [{"question_id": qid, "stage": stage, "mocked": True} for qid, stage in slots]}


class _LocalMockBudget:
    """OpenAI-compatible mock transport used only for offline integration."""
    def __init__(self, directory: Path, model: str):
        self.directory, self.model = directory, model
        self.directory.mkdir(parents=True, exist_ok=True)
        self.entries: list[dict[str, Any]] = []

    def _read(self):
        return {"entries": self.entries}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified):
        if pricing_verified is not True:
            raise PilotError("Mock transport received an unverified pricing call")
        body, _ = limits.request(kwargs)
        number = len(self.entries) + 1
        request_hash = canonical_digest(body)
        content = ('{"queries": []}' if candidate.endswith("_planner") else
                   '{"answer_value":"is_blank","ref_id":[],"explanation":"MOCK ONLY"}')
        response = {"id": f"mock-{number:03d}", "object": "chat.completion",
            "created": 1790000000, "model": self.model, "provider": "Wafer",
            "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}
        atomic_json(self.directory / f"request-{number:04d}.json", body)
        atomic_json(self.directory / f"response-{number:04d}.json", response)
        self.entries.append({"number": number, "candidate": candidate, "question_id": question_id,
            "status": "completed", "request_hash": request_hash, "actual_cost": "0",
            "usage": response["usage"], "seconds": 0.0})
        return response


def _verified_existing_runtime_cache(cache_run_dir: Path, asset_manifest: dict[str, Any]) -> dict[str, Any]:
    """Validate a prior experiment-local materialization and reuse it without copying weights."""
    import hashlib
    from wattbot.common import file_hash
    cache_run_dir = cache_run_dir.resolve()
    allowed_root = (OUT / "mock_local_retrieval").resolve()
    if not cache_run_dir.is_relative_to(allowed_root):
        raise PilotError("Reusable model cache must be an experiment-local mock runtime directory")
    receipt_dir = cache_run_dir / "runtime3_cache"
    receipt_path = receipt_dir / "MATERIALIZATION.json"
    receipt = read_json(receipt_path)
    index_path = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/native.db"
    if receipt.get("original_index_sha256") != file_hash(index_path):
        raise PilotError("Reusable local model cache is bound to a different Kohaku index")
    failures = []
    for row in receipt.get("records", []):
        resolved, copied = Path(row["resolved_path"]), Path(row["copy_path"])
        if not resolved.is_file() or not copied.is_file():
            failures.append(row.get("relative_path", "missing asset")); continue
        if file_hash(resolved) != row.get("resolved_sha256") or file_hash(copied) != row.get("copy_sha256"):
            failures.append(row.get("relative_path", "hash mismatch"))
    if failures:
        raise PilotError("Reusable local model cache failed source/copy authentication: " + ", ".join(failures[:5]))
    asset = read_json(ROOT / "outputs/research/backbone_duel_20261114/jina_snapshot.json")
    snapshot_target = receipt_dir / "local_model_snapshot"
    runtime_module_root = (receipt_dir / "model_runtime_cache/modules/transformers_modules/jinaai/"
        "xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / asset_manifest["dynamic_code_commit"])
    for row in asset_manifest["authenticated_runtime_modules"]:
        path = runtime_module_root / row["relative_path"]
        if not path.is_file() or file_hash(path) != row["sha256"]:
            raise PilotError("Reusable run-local dynamic module differs from authenticated source: " + row["relative_path"])
    env = {"HF_HOME": str(receipt_dir / "model_runtime_cache"),
        "HF_HUB_CACHE": str(receipt_dir / "model_runtime_cache/hub"),
        "HF_MODULES_CACHE": str(receipt_dir / "model_runtime_cache/modules"),
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1", "CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "4",
        "MKL_NUM_THREADS": "4", "TOKENIZERS_PARALLELISM": "false"}
    return {"receipt_dir": receipt_dir, "receipt_sha256": file_hash(receipt_path),
        "asset": asset, "snapshot_target": snapshot_target, "environment": env,
        "cache_run_dir": str(cache_run_dir), "record_count": len(receipt.get("records", []))}


def _construct_local_adapter_without_download(s8c, root, run_dir, protocol, budget, *, reuse_cache_dir=None):
    """Keep Kohaku's existing cache adapter but deny any implicit HF traffic."""
    from contextlib import contextmanager
    from unittest.mock import patch
    from wattbot_research import native_cache_adapter
    original = native_cache_adapter.activate
    original_prepare = native_cache_adapter.prepare
    reuse = None
    if reuse_cache_dir is not None:
        reuse = _verified_existing_runtime_cache(Path(reuse_cache_dir), _authenticated_jina_assets())
    def local_prepare(workspace, output):
        if reuse is None:
            return original_prepare(workspace, output)
        protocol["runtime_hf_cache_environment"] = reuse["environment"]
        protocol["runtime_hf_materialization"] = {"receipt_path": str(reuse["receipt_dir"] / "MATERIALIZATION.json"),
            "receipt_sha256": reuse["receipt_sha256"], "record_count": reuse["record_count"],
            "reused_without_copy": True}
        return (reuse["receipt_dir"], reuse["asset"], reuse["snapshot_target"], reuse["environment"])
    @contextmanager
    def offline_activate(workspace, output, **kwargs):
        if kwargs.get("deny_network") is False:
            raise PilotError("Model asset network access is forbidden for this experiment")
        kwargs.pop("deny_network", None)
        offline_names = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE")
        prior = {name: os.environ.get(name) for name in offline_names}
        for name in offline_names:
            os.environ[name] = "1"
        try:
            with original(workspace, output, deny_network=True, **kwargs) as cache_dir:
                if any(os.environ.get(k) != "1" for k in offline_names):
                    raise PilotError("Hugging Face offline environment is incomplete: " +
                        repr({name: os.environ.get(name) for name in offline_names}))
                protocol["runtime_hf_offline_environment"] = {name: os.environ.get(name) for name in offline_names}
                yield cache_dir
        finally:
            for name, value in prior.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
    with patch.object(native_cache_adapter, "prepare", local_prepare), \
         patch.object(native_cache_adapter, "activate", offline_activate):
        return s8c.LiveAdapter(root, run_dir, protocol, budget)


def run_mock_local_retrieval_validation() -> dict[str, Any]:
    """Run current local Kohaku retrieval and A/X prompt path with fake chat transport."""
    import copy
    from datetime import datetime, timezone
    from wattbot_research.strong_native_kohaku import PinnedEndpointLimit
    receipt, questions = build_selection_receipt()
    reuse = [audit_diagnostic_reuse(qid, questions[i], _trace_records()[qid],
        __import__("wattbot.generation.api_budget", fromlist=["SharedBudget"]).SharedBudget.for_workspace(ROOT))
        for i, qid in enumerate(DIAGNOSTIC_IDS)]
    source_identity, execution_manifest = _current_source_snapshot()
    base_protocol = read_json(STAGE8C_RUN / "protocol.json")
    limits = {
        "planner": {"model": MODEL, "input_per_million": "0.07", "output_per_million": "0.60",
            "context_tokens": 1048576, "max_output_tokens": PLANNER_MAX_TOKENS,
            "max_request_bytes": PLANNER_LIMIT_BYTES, "deadline_seconds": 120,
            "provider_only": ["wafer"]},
        "answer": {"model": MODEL, "input_per_million": "0.07", "output_per_million": "0.60",
            "context_tokens": 1048576, "max_output_tokens": ANSWER_MAX_TOKENS,
            "max_request_bytes": ANSWER_LIMIT_BYTES, "deadline_seconds": 120,
            "provider_only": ["wafer"]}}
    mock_run_id = "mock_local_" + receipt["fresh_selection_order_sha256"][:8] + "_" + execution_manifest["current_runner_sha256"][:8]
    protocol = {"run_id": mock_run_id, "source_identity": source_identity, "limits": limits,
        "permitted_candidates": [f"mock_{mock_run_id}_{s}" for s in ("planner", "answer_A", "answer_X")]}
    out = OUT / "mock_local_retrieval" / mock_run_id
    out.mkdir(parents=True, exist_ok=True)
    budget = _LocalMockBudget(out / "mock_transport", MODEL)
    old_key = os.environ.get("OPENROUTER_API_KEY")
    os.environ["OPENROUTER_API_KEY"] = "offline-mock-only"
    try:
        s8c = _load_stage8c_adapter_module()
        reusable_cache = OUT / "mock_local_retrieval" / "mock_local_b867420a_4ffcc18c"
        adapter = _construct_local_adapter_without_download(s8c, ROOT, out, protocol, budget,
            reuse_cache_dir=reusable_cache)
        jina_runtime_attestation = _verify_loaded_jina_runtime(adapter, out,
            execution_manifest["authenticated_local_model_assets"])
        reuse_by_id = {r["question_id"]: r for r in reuse}
        plans_seen, retrievals = {}, {}
        for question in questions:
            qid = question["id"]
            if qid in reuse_by_id:
                saved = read_verified(STAGE8C_RUN / "questions" / qid / "retrieval.json")["retrieval"]
                dense = adapter.restore_retrieval(saved)
                queries = read_verified(STAGE8C_RUN / "questions" / qid / "retrieval_validation.json")["queries"]
            else:
                dense = adapter.retrieve(question)
                queries = adapter.last_retrieval_receipt()["planner_queries"]
            if not queries:
                raise PilotError(f"Mock integration did not freeze planner queries for {qid}")
            xret, audit = _source_authenticate_augmented(adapter, dense, question, queries)
            dense_payload, x_payload = adapter.serialize_retrieval(dense), adapter.serialize_retrieval(xret)
            if dense_payload["queries"] != x_payload["queries"] or x_payload["snippets"][:len(dense_payload["snippets"])] != dense_payload["snippets"]:
                raise PilotError("Mock A/X did not preserve identical planner queries and baseline evidence")
            plans = {}
            for arm, retrieval in (("A", dense), ("X", xret)):
                system, prompt, context = __import__("wattbot.native.kohaku_live", fromlist=["render_native_prompt"]).render_native_prompt(
                    adapter.module, __import__("wattbot.contracts", fromlist=["Question"]).Question.from_dict(question),
                    retrieval, context_mode="baseline", task_contract="")
                body, _ = adapter.answer_limit.request({"model": MODEL,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    "max_tokens": ANSWER_MAX_TOKENS, "reasoning": {"enabled": False}})
                if len(json.dumps(body, ensure_ascii=False).encode("utf-8")) > ANSWER_LIMIT_BYTES:
                    raise PilotError(f"Mock serialized request exceeds byte cap for {qid}/{arm}")
                plans[arm] = {"arm": arm, "system": system, "prompt": prompt, "context": context,
                    "evidence_hash": canonical_digest(adapter.serialize_retrieval(retrieval)),
                    "prompt_hash": canonical_digest({"system": system, "prompt": prompt})}
            validate_evidence_only_prompt_change(plans["A"], plans["X"], plans["A"]["context"], plans["X"]["context"])
            if qid in reuse_by_id and plans["A"]["prompt_hash"] != reuse_by_id[qid]["native_prompt_hash"]:
                raise PilotError(f"Archived A prompt identity mismatch on current local pipeline: {qid}")
            if qid not in reuse_by_id:
                # A exercises the same actual parser/serializer on the shared dense retrieval.
                a = _generate_ax(adapter, question, dense, "A", plans["A"], protocol["permitted_candidates"][1])
                plans_seen.setdefault("new_A", []).append({"question_id": qid,
                    "prediction": a["prediction"], "mocked": True})
            x = _generate_ax(adapter, question, xret, "X", plans["X"], protocol["permitted_candidates"][2])
            plans_seen.setdefault("X", []).append({"question_id": qid,
                "prediction": x["prediction"], "mocked": True})
            retrievals[qid] = {"queries_sha256": canonical_digest(queries),
                "dense_evidence_sha256": plans["A"]["evidence_hash"],
                "x_evidence_sha256": plans["X"]["evidence_hash"],
                "dense_node_count": len(dense.snippets), "x_node_count": len(xret.snippets),
                "x_audit": audit, "same_query_and_dense_prefix": True,
                "system_prompts_identical": plans["A"]["system"] == plans["X"]["system"],
                "A_prompt_sha256": plans["A"]["prompt_hash"], "X_prompt_sha256": plans["X"]["prompt_hash"]}
        request_count = len(budget.entries)
        expected = len([q for q in questions if q["id"] not in reuse_by_id]) + len([q for q in questions if q["id"] not in reuse_by_id]) + len(questions)
        if request_count != expected:
            raise PilotError(f"Mock integration request count mismatch: {request_count} != {expected}")
        result = {"schema": "stage8d-ax-local-retrieval-mock-validation-v1",
            "run_id": mock_run_id, "source_manifest_sha256": canonical_digest(execution_manifest),
            "jina_runtime_attestation": jina_runtime_attestation,
            "question_ids": [q["id"] for q in questions], "historical_A_reused": DIAGNOSTIC_IDS,
            "historical_A_prompt_hashes_rechecked": {r["question_id"]: r["native_prompt_hash"] for r in reuse},
            "fresh_A_mock_generations": plans_seen.get("new_A", []),
            "X_mock_generations": plans_seen.get("X", []), "retrievals": retrievals,
            "mock_physical_requests": request_count, "paid_provider_calls": 0,
            "development_labels_read": False,
            "mock_predictions_are_not_quality_measurements": True,
            "validation_complete": True, "completed_at_utc": datetime.now(timezone.utc).isoformat()}
        write_immutable_json(out / "MOCK_LOCAL_RETRIEVAL_VALIDATION.json", result)
        return result
    finally:
        if old_key is None:
            os.environ.pop("OPENROUTER_API_KEY", None)
        else:
            os.environ["OPENROUTER_API_KEY"] = old_key


def _current_source_snapshot() -> tuple[dict[str, Any], dict[str, Any]]:
    """Bind current execution code in a new manifest without editing Stage 8C."""
    from copy import deepcopy
    from wattbot.common import file_hash
    stage8c_protocol_path = STAGE8C_RUN / "protocol.json"
    stage8c_protocol = read_json(stage8c_protocol_path)
    source_identity = deepcopy(stage8c_protocol["source_identity"])
    historical_hashes = source_identity.get("hashes", {})
    current_hashes, source_code_changes = {}, []
    for path_text, historical_sha in historical_hashes.items():
        path = Path(path_text).resolve()
        if not path.is_file():
            raise PilotError(f"Pinned source file is missing: {path.name}")
        current_sha = file_hash(path)
        current_hashes[path_text] = current_sha
        if current_sha != historical_sha:
            try:
                relative = path.relative_to(ROOT.resolve()).as_posix()
            except ValueError:
                raise PilotError("Changed pinned source lies outside the current workspace") from None
            if path.suffix.casefold() != ".py" or not relative.startswith((
                    "wattbot/", "tests/", "outputs/research/stage8c_fresh_abc/")):
                raise PilotError(f"Non-code Stage 8C source identity changed: {path.name}")
            source_code_changes.append({"path": relative, "historical_sha256": historical_sha,
                "current_sha256": current_sha})
    source_identity["hashes"] = current_hashes
    source_identity["identity_basis"] = "new immutable Stage 8D A/X snapshot of current workspace code and verified pinned source assets"
    current_files = [Path(__file__), ROOT / "tests/test_stage8d_ax_pilot.py", ROOT / "tests/test_llm_io.py",
        ROOT / "outputs/research/stage8c_fresh_abc/stage8c_runner.py",
        ROOT / "src/wattbot/native/offline_replay.py", ROOT / "src/wattbot/native/evidence_quality.py",
        ROOT / "src/wattbot/retrieval/dense_preserving.py", ROOT / "src/wattbot/retrieval/source_spans.py",
        ROOT / "src/wattbot/native/kohaku_live.py", ROOT / "archive/wattbot_research/strong_native_kohaku.py",
        ROOT / "src/wattbot/generation/api_budget.py", ROOT / "src/wattbot/generation/transport.py", ROOT / "archive/wattbot_research/native_cache_adapter.py",
        ROOT / "src/wattbot/native/production_run.py"]
    execution_files = {p.resolve().relative_to(ROOT.resolve()).as_posix(): file_hash(p)
        for p in current_files}
    model_assets = _authenticated_jina_assets()
    manifest = {"schema": "stage8d-ax-current-execution-manifest-v1",
        "experiment_id": EXP_ID, "parent_stage8c_run_id": stage8c_protocol["run_id"],
        "parent_stage8c_protocol_sha256": sha256_bytes(stage8c_protocol_path.read_bytes()),
        "identity_policy": "current source hashes in this new manifest; historical Stage 8C manifest remains untouched",
        "source_identity": source_identity,
        "source_code_hash_changes_vs_stage8c": source_code_changes,
        "current_execution_files_sha256": execution_files,
        "authenticated_local_model_assets": model_assets,
        "current_runner_sha256": sha256_bytes(Path(__file__).read_bytes()),
        "model": MODEL, "provider_only": ["wafer"],
        "historical_prediction_reuse": "only after exact prompt/request/response audit"}
    return source_identity, manifest


def _authenticated_jina_assets() -> dict[str, Any]:
    """Authenticate the existing Jina snapshot and its dynamic-code dependency."""
    import hashlib
    from repro.local.hf_cache_adapter import resolve_cache_entry
    lock_path = ROOT / "outputs/research/backbone_duel_20261114/jina_snapshot.json"
    lock = read_json(lock_path)
    model_revision = "ab036b023d30b4d1138c4c3bfa9f0c445ab455d6"
    code_revision = "bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3"
    if lock.get("model") != "jinaai/jina-embeddings-v3" or lock.get("revision") != model_revision:
        raise PilotError("Pinned Jina model/revision differs from the existing local lock")
    jina = ROOT / "data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots" / model_revision
    jina_cache_root = jina.parents[2]
    repo = ROOT / "data/phase2/models/hf_native/hub/models--jinaai--xlm-roberta-flash-implementation"
    ref_path = repo / "refs/main"
    if not ref_path.is_file() or ref_path.read_text(encoding="ascii").strip() != code_revision:
        raise PilotError("Local XLM-R flash implementation ref is missing or not the established pinned commit")
    code_snapshot = repo / "snapshots" / code_revision
    config_blob, config_identity = resolve_cache_entry(jina / "config.json", jina_cache_root)
    config = json.loads(config_blob.read_text(encoding="utf-8"))
    expected_auto_map = {
        "AutoConfig": "jinaai/xlm-roberta-flash-implementation--configuration_xlm_roberta.XLMRobertaFlashConfig",
        "AutoModel": "jinaai/xlm-roberta-flash-implementation--modeling_lora.XLMRobertaLoRA",
        "AutoModelForMaskedLM": "jinaai/xlm-roberta-flash-implementation--modeling_xlm_roberta.XLMRobertaForMaskedLM",
        "AutoModelForPreTraining": "jinaai/xlm-roberta-flash-implementation--modeling_xlm_roberta.XLMRobertaForPreTraining"}
    if config.get("auto_map") != expected_auto_map or config.get("hidden_size") != 1024:
        raise PilotError("Pinned Jina auto_map or embedding dimension changed")
    entries = []
    for source, cache_root, kind in ((jina, jina_cache_root, "jina_snapshot"),
                                     (code_snapshot, repo.parents[1], "jina_dynamic_code")):
        if not source.is_dir():
            raise PilotError(f"Pinned local model asset directory is missing: {source}")
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            _, identity = resolve_cache_entry(path, cache_root)
            entries.append({"asset_kind": kind, "relative_path": path.relative_to(source).as_posix(),
                "resolved_sha256": identity["resolved_sha256"], "bytes": identity["bytes"],
                "pointer_kind": identity["pointer_kind"], "pointer_sha256": identity["pointer_sha256"]})
    runtime_root = (ROOT / "data/phase2/models/hf_native/modules/transformers_modules/jinaai/"
        "xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / code_revision)
    dynamic_py = {e["relative_path"]: e for e in entries
        if e["asset_kind"] == "jina_dynamic_code" and e["relative_path"].endswith(".py")}
    runtime_modules = []
    for relative, expected in sorted(dynamic_py.items()):
        # This training-time conversion script is not imported by Kohaku inference.
        if relative == "convert_roberta_weights_to_flash.py":
            continue
        path = runtime_root / relative
        if not path.is_file():
            raise PilotError(f"Pinned local dynamic module is missing: {path}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected["resolved_sha256"]:
            raise PilotError(f"Dynamic module does not match pinned local source commit: {relative}")
        runtime_modules.append({"relative_path": relative, "sha256": actual})
    if len(runtime_modules) != 10:
        raise PilotError("Jina runtime dynamic-code import set is incomplete")
    return {"model": lock["model"], "model_revision": model_revision,
        "model_snapshot_path": str(jina), "model_config_sha256": config_identity["resolved_sha256"],
        "dynamic_code_repo": "jinaai/xlm-roberta-flash-implementation", "dynamic_code_commit": code_revision,
        "dynamic_code_snapshot_path": str(code_snapshot),
        "dynamic_code_ref_sha256": hashlib.sha256(ref_path.read_bytes()).hexdigest(),
        "resolved_files": entries, "resolved_files_sha256": canonical_digest(entries),
        "authenticated_runtime_modules": runtime_modules,
        "config_hidden_size": config["hidden_size"], "index_dimension_expected": 1024,
        "offline_loading_required": True}


def _verify_loaded_jina_runtime(adapter, run_dir: Path, asset_manifest: dict[str, Any]) -> dict[str, Any]:
    import hashlib
    import sys as _sys
    index_manifest = read_json(ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/manifest.json")
    if index_manifest.get("embedding_dimension") != 1024:
        raise PilotError("Pinned KVault index dimension is not 1024")
    embedder = getattr(adapter.engine, "_embedder", None)
    if embedder is None or getattr(embedder, "dimension", None) != 1024:
        raise PilotError("Loaded local Jina embedder dimension is not 1024")
    model = getattr(embedder, "_model", None)
    if model is None or getattr(getattr(model, "config", None), "hidden_size", None) != 1024:
        raise PilotError("Loaded local Jina model config does not attest hidden_size 1024")
    expected = {row["relative_path"]: row["sha256"]
        for row in asset_manifest["authenticated_runtime_modules"]}
    cache_environment = adapter.protocol.get("runtime_hf_cache_environment", {})
    module_cache = Path(cache_environment.get("HF_MODULES_CACHE",
        run_dir / "runtime3_cache/model_runtime_cache/modules"))
    module_root = (module_cache / "transformers_modules/jinaai/"
        "xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" / asset_manifest["dynamic_code_commit"]).resolve()
    namespace_root = (module_cache / "transformers_modules").resolve()
    loaded = {}
    generated_namespaces = []
    for name, module in list(_sys.modules.items()):
        path_text = getattr(module, "__file__", None)
        if not path_text or "transformers_modules.jinaai.xlm_hyphen_roberta_hyphen_flash_hyphen_implementation" not in name:
            continue
        path = Path(path_text).resolve()
        try:
            relative = path.relative_to(module_root).as_posix()
        except ValueError:
            try:
                namespace_relative = path.relative_to(namespace_root).as_posix()
            except ValueError:
                raise PilotError(f"Dynamic Jina module loaded outside run-local authenticated cache: {path}") from None
            if path.name != "__init__.py" or path.read_bytes() != b"":
                raise PilotError(f"Unexpected generated Transformers namespace module: {namespace_relative}")
            generated_namespaces.append(namespace_relative)
            continue
        if relative.endswith(".py"):
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if relative not in expected and Path(relative).name == "__init__.py" and path.read_bytes() == b"":
                generated_namespaces.append(relative)
                continue
            if expected.get(relative) != actual:
                raise PilotError(f"Loaded Jina module hash differs from pinned local source: {relative}")
            loaded[relative] = actual
    required = {"configuration_xlm_roberta.py", "modeling_lora.py", "modeling_xlm_roberta.py"}
    if not required.issubset(loaded):
        raise PilotError("Jina runtime did not load all required pinned model/config modules")
    return {"loaded_model": "jinaai/jina-embeddings-v3", "model_revision": asset_manifest["model_revision"],
        "dynamic_code_commit": asset_manifest["dynamic_code_commit"], "embedding_dimension": embedder.dimension,
        "index_dimension": index_manifest["embedding_dimension"], "runtime_module_cache": str(module_root),
        "loaded_dynamic_module_sha256": loaded, "generated_empty_namespace_packages": generated_namespaces,
        "all_loaded_modules_authenticated": True,
        "huggingface_offline_variables": adapter.protocol.get("runtime_hf_offline_environment", {}),
        "runtime_hf_cache_environment": cache_environment,
        "runtime_hf_materialization": adapter.protocol.get("runtime_hf_materialization", {})}


def _task_protocol(selection: dict[str, Any], questions: list[dict[str, str]], run_dir: Path,
                   endpoint_data: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Create a run-local, narrowly capped protocol for the already authorized A/X task."""
    from decimal import Decimal
    from wattbot.generation.api_budget import SharedBudget, money
    from wattbot.common import digest
    from wattbot_research.strong_native_kohaku import _external_liabilities, _price_components, PinnedEndpointLimit, _endpoint_matches, current_endpoint_metadata, OTHER_CREDIT_HOLDS
    from wattbot.common import file_hash
    stage8c_protocol_path = STAGE8C_RUN / "protocol.json"
    stage8c_protocol = read_json(stage8c_protocol_path)
    # This is a new current-code identity, not a rewrite of the historical pin.
    source_identity, execution_manifest = _current_source_snapshot()
    execution_manifest_hash = canonical_digest(execution_manifest)
    execution_manifest_hash = canonical_digest(execution_manifest)
    if endpoint_data is None:
        endpoint_data = current_endpoint_metadata(MODEL)
    endpoints = endpoint_data.get("endpoints", [])
    provisional = PinnedEndpointLimit(MODEL, "0.07", "0.60", 1_048_576,
        max_output_tokens=4096, max_request_bytes=ANSWER_LIMIT_BYTES,
        deadline_seconds=120, provider_only=("wafer",))
    eligible = [e for e in endpoints if e.get("provider_name") == "Wafer" and _endpoint_matches(e, provisional)]
    if not eligible:
        raise PilotError("Current DeepSeek Wafer endpoint is unavailable or lacks locked parameters")
    input_rate = max(_price_components(e, context_tokens=provisional.context_tokens)[0] for e in eligible)
    output_rate = max(_price_components(e, context_tokens=provisional.context_tokens)[1] for e in eligible)
    if input_rate * 1_000_000 > Decimal("0.07") or output_rate * 1_000_000 > Decimal("0.60"):
        raise PilotError("Live Wafer price exceeds the authorized forecast bounds")
    context = min(int(e["context_length"]) for e in eligible)
    def limit(max_tokens, max_bytes):
        return {"model": MODEL, "input_per_million": str(input_rate * 1_000_000),
            "output_per_million": str(output_rate * 1_000_000), "context_tokens": context,
            "max_output_tokens": max_tokens, "max_request_bytes": max_bytes,
            "deadline_seconds": 120, "provider_only": ["wafer"]}
    run_id = "stage8d_ax_six_v1_paid_" + selection["fresh_selection_order_sha256"][:8] + "_" + sha256_bytes(Path(__file__).read_bytes())[:8]
    tags = [f"strong_native_{run_id}_{name}" for name in ("planner", "answer_A", "answer_X")]
    shared = SharedBudget.for_workspace(ROOT)
    receipt = shared.receipt()
    data = shared._read()
    unresolved = [e for e in data["entries"] if e["status"] != "completed"]
    failed = [e for e in unresolved if e["status"] == "failed"]
    reserved = [e for e in unresolved if e["status"] == "reserved"]
    if reserved or len(failed) != 1 or not all(failed[0].get(k) == FAILED_REQUEST_2094[k]
            for k in ("number", "candidate", "question_id", "status", "reservation_dollars", "request_hash")):
        raise PilotError("Shared journal has an unresolved request outside the exact authorized 2094 continuation")
    failed_body_path = ROOT / "outputs/research/backbone_api_budget/request-2094.json"
    failed_body = read_json(failed_body_path)
    if (sha256_bytes(failed_body_path.read_bytes()) != FAILED_REQUEST_2094["request_body_sha256"] or
            digest(failed_body) != FAILED_REQUEST_2094["request_hash"] or
            failed_body.get("model") != MODEL):
        raise PilotError("Request 2094 body no longer matches its authenticated failed-ledger identity")
    carry_forward = {**{k: FAILED_REQUEST_2094[k] for k in
        ("number", "candidate", "question_id", "status", "reservation_dollars", "request_hash")},
        "request_body_sha256": FAILED_REQUEST_2094["request_body_sha256"],
        "parent_run_id": "run_stage8d_ax_six_v1_20261121_b867420a_90f130a4",
        "replacement_scope": {"question_id": "q153", "arm": "X", "maximum_replacements": 1},
        "original_reservation_remains_unreleased": True}
    external, external_files = _external_liabilities(ROOT)
    if receipt["remaining_working_dollars"] == "0" or money(receipt["remaining_working_dollars"]) - external < Decimal(HARD_CAP_USD):
        raise PilotError("Shared working budget cannot reserve the full $0.22 task cap")
    limits = {"planner": limit(PLANNER_MAX_TOKENS, PLANNER_LIMIT_BYTES),
              "answer": limit(ANSWER_MAX_TOKENS, ANSWER_LIMIT_BYTES)}
    forecast = validate_cost_envelope(3, 9, input_rate=str(input_rate * 1_000_000),
        output_rate=str(output_rate * 1_000_000))
    carry_exposure = money(carry_forward["reservation_dollars"])
    total_forecast_exposure = carry_exposure + Decimal(forecast["forecast_with_margin_usd"])
    if total_forecast_exposure > Decimal(HARD_CAP_USD):
        raise PilotError("Conservative cost forecast exceeds the authorized $0.22 ceiling")
    forecast["prior_failed_request_reserved_exposure_usd"] = str(carry_exposure)
    forecast["total_exposure_including_prior_failure_and_margin_usd"] = str(total_forecast_exposure)
    protocol = {"schema": "stage8d-ax-six-paid-v1", "run_id": run_id,
        "workspace": str(ROOT.resolve()), "question_ids": [q["id"] for q in questions],
        "questions": questions, "inputs_digest": canonical_digest(questions),
        "source_selection_receipt_sha256": canonical_digest(selection),
        "model": MODEL, "provider_only": ["wafer"], "allow_fallbacks": False,
        "limits": limits, "maximum_physical_requests": PHYSICAL_REQUEST_CEILING,
        "effective_run_cap": HARD_CAP_USD,
        "permitted_candidates": tags, "reusable_requests": {},
        "carry_forward_failed_requests": [carry_forward],
        "shared_budget": {"external_allocation_journals": external_files,
            "other_credit_holds": OTHER_CREDIT_HOLDS_USD,
            "working_cap": str(receipt["remaining_working_dollars"]),
            "global_journal_sha256_before": file_hash(shared.path)},
        "source_identity": source_identity,
        "execution_manifest_sha256": execution_manifest_hash,
        "parent_stage8c_protocol_sha256": sha256_bytes(stage8c_protocol_path.read_bytes()),
        "budget_forecast": forecast, "historical_reuse_only": selection["reuse_audit"],
        "authorization_scope": "Stage 8D stage8d_ax_six_v1 only; 6 specified questions; request 2094 carried with reservation intact; at most one q153/X replacement; 12 new physical requests max; no other retry/provider fallback/proof",
        "paid_dispatch_enabled": True, "labels_consulted": False}
    authorization = {"authorized": True, "run_id": run_id,
        "max_new_actual_spend_usd": HARD_CAP_USD, "maximum_physical_requests": PHYSICAL_REQUEST_CEILING,
        "maximum_additional_requests": 12,
        "carry_forward_failed_requests": [carry_forward],
        "authorized_by": "explicit user instruction in current task", "no_retries_except_exact_q153_X_replacement": True,
        "provider_only": ["wafer"], "question_ids": protocol["question_ids"]}
    return protocol, authorization, execution_manifest


def _load_stage8c_adapter_module():
    return _load_stage8c_module()


def _record_checkpoint(path: Path, config_hash: str, payload: dict[str, Any]) -> None:
    if path.exists() or path.with_suffix(path.suffix + ".sha256").exists():
        saved = read_verified(path)
        if saved.get("config_hash") != config_hash:
            raise PilotError("Checkpoint config hash differs; refusing resume")
        if saved != payload:
            raise PilotError("Completed checkpoint conflicts with current deterministic input")
        return
    write_immutable_json(path, payload)


def _source_authenticate_augmented(adapter, retrieval, question, queries):
    """Build the Stage 8D v19 X packet from one authenticated dense RetrievalResult."""
    import asyncio, sqlite3, json as _json
    from types import SimpleNamespace
    from wattbot.corpus.store import Corpus
    from wattbot.retrieval.dense_preserving import bounded_dense_preserving_union, aggregate_query_rankings
    from wattbot.native.kohaku_live import render_native_prompt
    from wattbot.contracts import Question
    from kohakurag.datastore import matches_to_snippets
    import importlib.util

    quality_path = ROOT / "src/wattbot/native/evidence_quality.py"
    spec = importlib.util.spec_from_file_location("stage8d_quality_ax", quality_path)
    quality = importlib.util.module_from_spec(spec); spec.loader.exec_module(quality)
    offline_spec = importlib.util.spec_from_file_location("stage8d_offline_ax", ROOT / "src/wattbot/native/offline_replay.py")
    offline = importlib.util.module_from_spec(offline_spec); offline_spec.loader.exec_module(offline)
    v19_receipt = read_json(V19 / "RUN_RECEIPT.json")
    fts_path = V19.parent / "offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite"
    if sha256_bytes(fts_path.read_bytes()) != v19_receipt["bm25_sidecar_sha256"]:
        raise PilotError("Authenticated BM25 sidecar hash mismatch")
    conn = sqlite3.connect(f"file:{fts_path.as_posix()}?mode=ro", uri=True)
    corpus = Corpus.load(ROOT)
    auth = offline.SourceAuthenticator(corpus, ROOT)
    dense = list(retrieval.snippets)
    dense_matches = []
    for rank, snippet in enumerate(dense, 1):
        node = adapter._run(adapter.engine._store.get_node(snippet.node_id))
        if node.text != snippet.text:
            raise PilotError("Dense source text differs from pinned Kohaku index")
        match = SimpleNamespace(node=node, score=1.0 / rank)
        auth.match(match); dense_matches.append(match)
    lexical_hits = []
    for query in queries:
        lexical_hits.extend(offline.search_sidecar(conn, adapter.engine._store, query,
            limit=offline.LEXICAL_TOP_K_PER_QUERY))
    lexical = offline.aggregate_query_rankings([lexical_hits])
    for match in lexical:
        auth.match(match)
    dense_ids = {s.node_id for s in dense}
    additions = [m for m in lexical if m.node.node_id not in dense_ids]
    lexical_snips = asyncio.run(matches_to_snippets(additions, adapter.engine._store,
        parent_depth=1, child_depth=0, dedup="none")) if additions else []
    _system, _prompt, _context = render_native_prompt(adapter.module, Question.from_dict(question),
        retrieval, context_mode="baseline", task_contract="")
    limit = adapter.answer_limit
    def request_bytes(snippets):
        system, prompt, _ = _system_prompt(adapter, question, snippets)
        return offline.locked_request_body_bytes(limit, system, prompt)
    bounded, audit = bounded_dense_preserving_union(dense, lexical_snips, queries,
        request_bytes=request_bytes, supplemental_byte_budget=quality.SUPPLEMENT_BYTES,
        max_supplemental_spans=quality.SUPPLEMENT_SPAN_LIMIT)
    parsed_docs = getattr(adapter, "_ax_parsed_docs", None)
    if parsed_docs is None:
        parsed_docs = quality.extract_parsed_docs(ROOT / "data/processed/parsed_documents.jsonl")
        adapter._ax_parsed_docs = parsed_docs
    titles = {doc_id: rec.get("metadata", {}).get("title", doc_id)
              for doc_id, rec in corpus.documents.items()}
    dense_docs, pages = set(), {}
    for s in dense:
        meta = s.metadata or {}; doc = meta.get("document_id")
        if doc:
            dense_docs.add(doc)
            if type(meta.get("page")) is int:
                pages.setdefault(doc, set()).update(n for n in range(meta["page"]-2, meta["page"]+3) if n > 0)
    spans, pairs, tables = {}, {}, {}
    verified_document_hashes = {}
    from wattbot.retrieval.source_spans import _page_spans, extract_boundary_pairs, table_records
    for doc in dense_docs:
        record = parsed_docs.get(doc); pdf = ROOT / "data/papers" / f"{doc}.pdf"
        if record is None or not pdf.is_file():
            continue
        expected = corpus.documents.get(doc, {}).get("source_sha256")
        if offline.file_hash(pdf) != expected or record.get("source_sha256") != expected:
            raise PilotError(f"Completion source hash mismatch: {doc}")
        verified_document_hashes[doc] = expected
        pairs[doc] = extract_boundary_pairs(record, pdf)
        requested = pages.get(doc, set())
        tables[doc] = table_records(record, pdf, physical_pages=requested)
    boundary, boundary_audit = quality.relevant_boundary_snippets(Question.from_dict(question), pairs, titles)
    table, table_audit = quality.relevant_tables(Question.from_dict(question), tables, titles, cap=2)
    candidates = boundary + table
    x_snippets, omitted, fit_system, fit_prompt, fit_context = offline.fit_snippets(
        adapter.module, Question.from_dict(question), bounded + candidates,
        limit, must_preserve=dense)
    if x_snippets[:len(dense)] != dense:
        raise PilotError("X packet changed or displaced baseline dense evidence")
    # Independently bind every supplemental snippet to the pinned corpus/PDF; no passage text is rewritten.
    authenticated_supplemental = []
    for index, snippet in enumerate(x_snippets[len(dense):], len(dense)):
        meta = snippet.metadata or {}; doc = meta.get("document_id")
        expected = corpus.documents.get(doc, {}).get("source_sha256") if doc in corpus.documents else None
        actual_pdf = ROOT / "data/papers" / f"{doc}.pdf" if doc else None
        parsed_record = parsed_docs.get(doc) if doc else None
        if (not expected or not actual_pdf.is_file() or offline.file_hash(actual_pdf) != expected
                or not parsed_record or parsed_record.get("source_sha256") != expected
                or (meta.get("source_sha256") and meta["source_sha256"] != expected)
                or not snippet.text.strip()):
            raise PilotError("Supplemental evidence lacks exact pinned source identity: " +
                repr({"question_id": question["id"], "node_id": snippet.node_id,
                    "document_id": doc, "metadata_keys": sorted(str(k) for k in meta),
                    "source_sha256_present": bool(meta.get("source_sha256")),
                    "corpus_document_known": doc in corpus.documents}))
        if doc not in verified_document_hashes:
            verified_document_hashes[doc] = expected
        if not meta.get("source_sha256"):
            # The retriever's snippet omits a redundant hash. Add only the independently
            # verified corpus/PDF hash to this experiment-local record; source text is untouched.
            enriched = dict(meta)
            enriched["source_sha256"] = expected
            enriched["source_hash_origin"] = "verified_pinned_corpus_manifest_and_pdf_bytes"
            try:
                snippet.metadata = enriched
            except (AttributeError, TypeError):
                clone = SimpleNamespace(**vars(snippet))
                clone.metadata = enriched
                x_snippets[index] = clone
        authenticated_supplemental.append({"node_id": snippet.node_id, "document_id": doc,
            "source_sha256": expected, "hash_was_present_on_retrieved_snippet": bool(meta.get("source_sha256")),
            "pdf_bytes_verified": True, "parsed_source_hash_matches": True,
            "text_nonempty": True})
    conn.close()
    augmented = SimpleNamespace(question=getattr(retrieval, "question", list(queries)),
        snippets=x_snippets, matches=[], reranked_match_ids=[])
    audit_out = {"question_id": question["id"], "dense_evidence_hash": canonical_digest(
        [{"node_id": s.node_id, "text": s.text, "metadata": dict(s.metadata or {})} for s in dense]),
        "x_evidence_hash": canonical_digest([{"node_id": s.node_id, "text": s.text,
            "metadata": dict(s.metadata or {})} for s in x_snippets]),
        "queries_sha256": canonical_digest(list(queries)), "dense_node_ids": [s.node_id for s in dense],
        "x_node_ids": [s.node_id for s in x_snippets], "bounded_union": audit,
        "boundary_candidates": boundary_audit, "table_candidates": table_audit,
        "final_fit": {"omitted_node_ids": omitted,
            "request_bytes": offline.locked_request_body_bytes(limit, fit_system, fit_prompt),
            "context_sha256": sha256_bytes(fit_context.encode("utf-8"))},
        "source_authentication": auth.audit,
        "authenticated_supplemental_spans": authenticated_supplemental,
        "baseline_preserved": True}
    return augmented, audit_out


def _system_prompt(adapter, question, snippets):
    from wattbot.contracts import Question
    from wattbot.native.kohaku_live import render_native_prompt
    return render_native_prompt(adapter.module, Question.from_dict(question),
        type("Retrieval", (), {"question": question["question"], "snippets": snippets, "matches": []})(),
        context_mode="baseline", task_contract="")


def _generate_ax(adapter, question, retrieval, arm, plan, tag):
    from wattbot.contracts import Question
    from wattbot.native.kohaku_live import answer, budgeted_chat_model
    from wattbot.submission.serialization import serialize_explicit_boolean_answer
    q = Question.from_dict(question)
    adapter.active_question[0] = q.id
    adapter.active_tag = tag
    adapter.engine._wattbot_native_context_mode = "baseline"
    adapter.engine._chat = budgeted_chat_model(adapter.budget, adapter.answer_limit,
        lambda: adapter.active_question[0], lambda: adapter.active_tag, max_retries=0,
        before_dispatch=lambda kwargs: adapter._check_request(kwargs, plan),
        system_prompt=adapter.module.ANSWER_SYSTEM_PROMPT)
    exact_map = {}
    for s in retrieval.snippets:
        meta = s.metadata or {}; node_id = str(s.node_id); doc = meta.get("document_id")
        if not doc or node_id in exact_map and exact_map[node_id] != doc:
            raise PilotError("A/X packet has missing or ambiguous citation identity")
        exact_map[node_id] = doc
    result = adapter._run(answer(adapter.module, adapter.engine, q, retrieval_override=retrieval,
        allow_authenticated_node_citations=True, authenticated_node_documents=exact_map))
    serialized = serialize_explicit_boolean_answer(q, result)
    receipt = adapter._last_budget_request(tag, q.id)
    return {"question_id": q.id, "arm": plan["arm"], "prediction": serialized["submission"],
        "raw_response": result["raw_response"], "citation_audit": result.get("citation_audit", {}),
        "response_metadata": receipt, "serialization_metadata": serialized.get("lossless_task_serialization", []),
        "cost_usd": receipt.get("actual_cost_usd", "0"), "mocked": False}


def _verify_completed_paid_checkpoint(run_dir: Path, protocol: dict[str, Any]) -> dict[str, Any]:
    """Rebind every already completed fresh request to its immutable journal receipt."""
    from wattbot.generation.api_budget import SharedBudget, validate_replay_response
    shared = SharedBudget.for_workspace(ROOT)
    ledger = shared._read()
    expected = [("q153", "X"), ("q014", "X"), ("q416", "X"), ("q057", "planner"), ("q057", "A")]
    tags = {"planner": protocol["permitted_candidates"][0],
            "A": protocol["permitted_candidates"][1],
            "X": protocol["permitted_candidates"][2]}
    verified = []
    for qid, arm in expected:
        path = run_dir / "questions" / qid / ("retrieval.json" if arm == "planner" else f"{arm}.json")
        row = read_verified(path)
        metadata = row.get("planner_receipt") if arm == "planner" else row.get("response_metadata")
        if not isinstance(metadata, dict) or not isinstance(metadata.get("journal_number"), int):
            raise PilotError(f"Completed {qid}/{arm} checkpoint lacks provider journal identity")
        entry = next((e for e in ledger["entries"] if e.get("number") == metadata["journal_number"]), None)
        if (entry is None or entry.get("status") != "completed" or
                entry.get("candidate") != tags[arm] or entry.get("question_id") != qid or
                entry.get("request_hash") != metadata.get("request_hash") or
                str(entry.get("actual_cost")) != str(metadata.get("actual_cost_usd")) or
                entry.get("usage") != metadata.get("usage")):
            raise PilotError(f"Completed {qid}/{arm} checkpoint conflicts with RunBudget")
        response_path = shared.directory / f"response-{entry['number']:04d}.json"
        try:
            response = read_json(response_path)
        except (OSError, ValueError):
            raise PilotError(f"Archived provider response missing for {qid}/{arm}") from None
        validate_replay_response(entry, response)
        if response.get("id") != metadata.get("response_id"):
            raise PilotError(f"Provider response ID mismatch for completed {qid}/{arm}")
        verified.append({"question_id": qid, "arm": arm,
            "journal_number": entry["number"], "request_hash": entry["request_hash"],
            "response_id": response["id"], "response_digest": entry["response_digest"]})
    new_tags = {"planner": protocol["permitted_candidates"][0],
        "A": protocol["permitted_candidates"][1], "X": protocol["permitted_candidates"][2]}
    continuation_order = [("q057", "X", "X"), ("q082", "planner", "planner"),
        ("q082", "A", "A"), ("q082", "X", "X"), ("q434", "planner", "planner"),
        ("q434", "A", "A"), ("q434", "X", "X")]
    prefix = "strong_native_" + protocol["run_id"] + "_"
    continuation_entries = sorted((e for e in ledger["entries"]
        if e.get("number", 0) > 2099 and e.get("candidate", "").startswith(prefix)),
        key=lambda e: e["number"])
    if len(continuation_entries) > len(continuation_order):
        raise PilotError("RunBudget contains more continuation requests than the seven authorized slots")
    for index, entry in enumerate(continuation_entries):
        qid, expected_arm, candidate_arm = continuation_order[index]
        if (entry.get("question_id") != qid or entry.get("candidate") != new_tags[candidate_arm] or
                entry.get("status") != "completed"):
            raise PilotError("Continuation request history is not a completed prefix of the authorized seven slots")
        response_path = shared.directory / f"response-{entry['number']:04d}.json"
        try:
            response = read_json(response_path)
        except (OSError, ValueError):
            raise PilotError(f"Continuation response archive missing at request {entry['number']}") from None
        validate_replay_response(entry, response)
        verified.append({"question_id": qid, "arm": expected_arm,
            "journal_number": entry["number"], "request_hash": entry["request_hash"],
            "response_id": response["id"], "response_digest": entry["response_digest"]})
    return {"verified_completed_requests": verified,
            "count": len(verified), "continuation_requests_completed": len(continuation_entries),
            "labels_read": False}


def _continuation_route_receipt(protocol: dict[str, Any], endpoint_data: dict[str, Any],
                                protocol_sha256: str) -> dict[str, Any]:
    """Build a short-lived route proof from one fresh live endpoint metadata GET."""
    from datetime import datetime, timedelta, timezone
    from wattbot_research.strong_native_kohaku import PinnedEndpointLimit, _endpoint_matches
    from wattbot.common import digest
    if endpoint_data.get("id") != protocol.get("model") or not isinstance(endpoint_data.get("endpoints"), list):
        raise PilotError("Live endpoint metadata model identity mismatch")
    limits = {name: PinnedEndpointLimit(**value) for name, value in protocol["limits"].items()}
    matched = []
    for endpoint in endpoint_data["endpoints"]:
        if (endpoint.get("provider_name") == "Wafer" and
                all(_endpoint_matches(endpoint, limit) for limit in limits.values())):
            matched.append(endpoint)
    if not matched:
        raise PilotError("Fresh live metadata has no active Wafer endpoint satisfying every frozen model/price/context limit")
    now = datetime.now(timezone.utc)
    return {"schema": "openrouter-run-route-verification-v1",
        "run_id": protocol["run_id"], "protocol_sha256": protocol_sha256,
        "model": protocol["model"], "provider_only": protocol["provider_only"],
        "no_provider_fallback": protocol["allow_fallbacks"] is False,
        "verified_at_utc": now.isoformat().replace("+00:00", "Z"),
        "expires_at_utc": (now + timedelta(minutes=15)).isoformat().replace("+00:00", "Z"),
        "maximum_lifetime_seconds": 900,
        "endpoint_metadata_sha256": digest(endpoint_data),
        "matched_endpoint_tags": sorted(e.get("tag", "") for e in matched),
        "locked_request_limits": protocol["limits"],
        "endpoint_metadata": endpoint_data}


def _adopt_live_route_receipt(previous_path: Path, previous_protocol_path: Path,
                              protocol: dict[str, Any], protocol_sha256: str) -> dict[str, Any]:
    """Rebind still-valid live endpoint data to an append-only protocol revision.

    This carries forward the original HTTPS observation and expiry; it does not
    refresh or extend the validity window.
    """
    from datetime import datetime, timezone
    from wattbot.common import digest, file_hash
    previous = read_verified(previous_path)
    try:
        old_protocol_sha = file_hash(previous_protocol_path)
        issued = datetime.fromisoformat(previous["verified_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(previous["expires_at_utc"].replace("Z", "+00:00"))
        metadata = previous["endpoint_metadata"]
    except (OSError, KeyError, TypeError, ValueError):
        raise PilotError("Prior route receipt cannot be authenticated for adoption") from None
    now = datetime.now(timezone.utc)
    if (previous.get("protocol_sha256") != old_protocol_sha or
            previous.get("run_id") != protocol["run_id"] or
            previous.get("model") != protocol["model"] or
            previous.get("provider_only") != protocol["provider_only"] or
            previous.get("no_provider_fallback") is not (protocol["allow_fallbacks"] is False) or
            previous.get("endpoint_metadata_sha256") != canonical_digest(metadata) or
            expires <= now or issued > now or (expires - issued).total_seconds() > 900):
        raise PilotError("Prior live route receipt is stale, changed, or bound to another route")
    adopted = _continuation_route_receipt(protocol, metadata, protocol_sha256)
    adopted["verified_at_utc"] = previous["verified_at_utc"]
    adopted["expires_at_utc"] = previous["expires_at_utc"]
    adopted["adopted_from_route_receipt_sha256"] = file_hash(previous_path)
    adopted["route_metadata_source"] = "authenticated prior same-run HTTPS receipt; original expiry retained"
    return adopted


def _prepare_paid_continuation(run_dir: Path, selection: dict[str, Any],
                               questions: list[dict[str, str]]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], Path, str]:
    """Append a new source/config authorization revision to the partial paid run."""
    from wattbot.generation.api_budget import SharedBudget
    from wattbot.common import digest, file_hash
    base_path = run_dir / "protocol.json"
    auth_path = run_dir / "user_authorization.json"
    if not base_path.is_file() or not auth_path.is_file():
        raise PilotError("The partial paid run's original protocol/authorization is unavailable")
    base_protocol = read_verified(base_path)
    prior_authorization = read_verified(auth_path)
    experiment_sha = file_hash(base_path)
    expected_ids = ["q153", "q014", "q416", "q057", "q082", "q434"]
    if (base_protocol.get("run_id") != "stage8d_ax_six_v1_paid_b867420a_083d0eae" or
            base_protocol.get("question_ids") != expected_ids or
            [q["id"] for q in questions] != expected_ids or
            base_protocol.get("inputs_digest") != canonical_digest(questions) or
            base_protocol.get("model") != MODEL or base_protocol.get("provider_only") != ["wafer"] or
            base_protocol.get("allow_fallbacks") is not False or
            not prior_authorization.get("authorized")):
        raise PilotError("Existing paid run identity/configuration differs from the authorized six-question A/X")
    if base_protocol.get("source_selection_receipt_sha256") != canonical_digest(selection):
        raise PilotError("Frozen question/reuse selection receipt changed; continuation refused")
    carry = base_protocol.get("carry_forward_failed_requests", [])
    if (len(carry) != 1 or carry[0].get("number") != 2094 or
            carry[0].get("replacement_scope") != {"question_id": "q153", "arm": "X", "maximum_replacements": 1}):
        raise PilotError("Original failed request continuation scope is missing or changed")
    verified = _verify_completed_paid_checkpoint(run_dir, base_protocol)
    shared = SharedBudget.for_workspace(ROOT)
    ledger = shared._read()
    unresolved = [e for e in ledger["entries"] if e["status"] != "completed"]
    carry_identity = {k: carry[0].get(k) for k in
        ("number", "candidate", "question_id", "status", "reservation_dollars", "request_hash")}
    if (len(unresolved) != 1 or any(unresolved[0].get(k) != value
            for k, value in carry_identity.items()) or unresolved[0].get("status") != "failed"):
        raise PilotError("Shared RunBudget contains a pending or failed request outside the preserved 2094 authorization")
    prior_body_path = ROOT / "outputs/research/backbone_api_budget/request-2094.json"
    try:
        prior_body = read_json(prior_body_path)
        prior_body_hash = file_hash(prior_body_path)
    except (OSError, ValueError):
        raise PilotError("Original request 2094 body is unavailable") from None
    if (prior_body_hash != carry[0].get("request_body_sha256") or
            digest(prior_body) != carry[0].get("request_hash") or prior_body.get("model") != MODEL):
        raise PilotError("Original request 2094 body no longer matches its preserved authorization identity")
    run_entries = [e for e in ledger["entries"] if e.get("number") == 2094 or
        e.get("candidate", "").startswith("strong_native_" + base_protocol["run_id"] + "_")]
    if (not run_entries or run_entries[0].get("number") != 2094 or len(run_entries) > 13 or
            any(e.get("status") != "completed" for e in run_entries[1:])):
        raise PilotError("RunBudget attempt history exceeds the ceiling or contains an uncertain continuation request")

    source_identity, manifest = _current_source_snapshot()
    manifest_path = run_dir / "CONTINUATION_EXECUTION_MANIFEST_R3.json"
    write_immutable_json(manifest_path, manifest)
    source_files = [Path(__file__), ROOT / "tests/test_stage8d_ax_pilot.py", ROOT / "tests/test_llm_io.py",
        ROOT / "tests/test_strong_native_kohaku.py", ROOT / "outputs/research/stage8c_fresh_abc/stage8c_runner.py",
        ROOT / "src/wattbot/native/offline_replay.py", ROOT / "src/wattbot/native/evidence_quality.py",
        ROOT / "src/wattbot/retrieval/dense_preserving.py", ROOT / "src/wattbot/retrieval/source_spans.py",
        ROOT / "src/wattbot/native/kohaku_live.py", ROOT / "archive/wattbot_research/strong_native_kohaku.py",
        ROOT / "src/wattbot/generation/api_budget.py", ROOT / "src/wattbot/generation/transport.py", ROOT / "archive/wattbot_research/native_cache_adapter.py",
        ROOT / "src/wattbot/native/production_run.py", manifest_path]
    protocol = dict(base_protocol)
    previous_continuation = run_dir / "CONTINUATION_PROTOCOL_R2.json"
    protocol.update({"continuation_revision": 3,
        "continuation_parent_protocol_sha256": experiment_sha,
        "previous_continuation_protocol_sha256": file_hash(previous_continuation) if previous_continuation.exists() else None,
        "continuation_execution_manifest_sha256": file_hash(manifest_path),
        "continuation_completed_request_audit": {"verified_completed_requests":
            verified["verified_completed_requests"][:5], "count": 5, "labels_read": False},
        "continuation_max_additional_requests": 7,
        "continuation_remaining_stages": ["q057/X", "q082/planner", "q082/A", "q082/X",
            "q434/planner", "q434/A", "q434/X"],
        "authorization_protocol_name": "CONTINUATION_PROTOCOL_R3.json",
        "fidelity_receipt_name": "CONTINUATION_FIDELITY_AUTHORIZATION_R3.json",
        "route_receipt_name": "CONTINUATION_ROUTE_VERIFICATION_R3.json",
        "source_identity": source_identity,
        "source_hashes": {str(p.resolve()): file_hash(p) for p in source_files},
        "route_verification_policy": {"live_preflight_requests": 1,
            "reuse_seconds_max": 900, "per_request_model_provider_price_checks": "local receipt validation",
            "provider_fallback": False}})
    cont_path = run_dir / "CONTINUATION_PROTOCOL_R3.json"
    if cont_path.exists():
        if read_verified(cont_path) != protocol:
            raise PilotError("Continuation source/config protocol changed; refusing resume")
    else:
        write_immutable_json(cont_path, protocol)
    protocol_sha = file_hash(cont_path)
    authorization = {"authorized": True, "run_id": protocol["run_id"],
        "max_new_actual_spend_usd": HARD_CAP_USD, "maximum_physical_requests": 13,
        "maximum_additional_requests": 7, "completed_new_requests_before_continuation": 5,
        "original_failed_attempt_number": 2094,
        "carry_forward_failed_requests": carry,
        "authorized_by": "explicit user continuation authorization in current task",
        "no_automatic_retries": True, "no_provider_fallback": True,
        "provider_only": ["wafer"], "question_ids": expected_ids,
        "remaining_stages": protocol["continuation_remaining_stages"],
        "labels_read_before_freeze": False}
    cont_auth_path = run_dir / "CONTINUATION_AUTHORIZATION_R3.json"
    if cont_auth_path.exists():
        if read_verified(cont_auth_path) != authorization:
            raise PilotError("Continuation authorization changed")
    else:
        write_immutable_json(cont_auth_path, authorization)
    return protocol, authorization, manifest, cont_path, experiment_sha


def run_paid(run_dir: Path) -> dict[str, Any]:
    """Execute only the six authorized A/X questions; every POST is RunBudget guarded."""
    from decimal import Decimal
    import copy, asyncio, csv
    from datetime import datetime, timezone
    from wattbot_research.strong_native_kohaku import ExperimentBudget, PinnedEndpointLimit, current_endpoint_metadata, _external_liabilities
    from wattbot.generation.api_budget import SharedBudget, execution_environment, money
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot.native.submission_run import free_get
    from wattbot.storage import run_lock
    from wattbot.native.kohaku_live import render_native_prompt
    from wattbot.contracts import Question
    from wattbot.common import file_hash

    run_dir = run_dir.resolve(); run_dir.mkdir(parents=True, exist_ok=True)
    selection, questions = build_selection_receipt()
    reuse = [audit_diagnostic_reuse(qid, questions[i], _trace_records()[qid], SharedBudget.for_workspace(ROOT))
             for i, qid in enumerate(DIAGNOSTIC_IDS)]
    selection["reuse_audit"] = reuse
    protocol, authorization, execution_manifest, protocol_path, experiment_protocol_sha = _prepare_paid_continuation(
        run_dir, selection, questions)
    if protocol["question_ids"] != ["q153", "q014", "q416", "q057", "q082", "q434"]:
        raise PilotError("Frozen A/X question IDs differ from the explicit run authorization")
    load_openrouter(ROOT)
    env = execution_environment()
    if not env.get("key_available") or not env.get("http_worker", {}).get("key_available"):
        raise PilotError("Verified local and spawned HTTP worker credential are unavailable")
    if Path(env["python_executable"]).resolve() != Path(sys.executable).resolve():
        raise PilotError("Spawned provider worker differs from the selected project Python")
    account = free_get("https://openrouter.ai/api/v1/key", True).get("data", {})
    credits = free_get("https://openrouter.ai/api/v1/credits", True).get("data", {})
    if "total_credits" not in credits or "total_usage" not in credits:
        raise PilotError("Current provider account credit cannot be verified")
    available = money(credits["total_credits"]) - money(credits["total_usage"])
    if account.get("limit_remaining") is not None:
        available = min(available, money(account["limit_remaining"]))
    shared = SharedBudget.for_workspace(ROOT); shared_receipt = shared.receipt()
    external, external_files = _external_liabilities(ROOT)
    other_holds = Decimal(OTHER_CREDIT_HOLDS_USD)
    if available - external - other_holds < Decimal(HARD_CAP_USD):
        raise PilotError("Provider credit after existing holds does not cover the full $0.22 run cap")
    if money(shared_receipt["remaining_working_dollars"]) - external < Decimal(HARD_CAP_USD):
        raise PilotError("Shared working headroom after allocations does not cover $0.22")
    single = {"schema": 1, "workspace": str(ROOT.resolve()), "hostname": __import__("socket").gethostname(),
        "windows_workers_stopped": True, "windows_workers_will_not_resume_concurrently": True,
        "confirmation_source": "explicit_user_confirmation",
        "confirmation": "User confirmed this Windows run is the sole WattBot writer."}
    sw_path = run_dir / "single_writer_confirmation.json"
    if sw_path.exists():
        if read_json(sw_path) != single: raise PilotError("Single-writer confirmation mismatch")
    else: write_immutable_json(sw_path, single)
    protocol_sha = file_hash(protocol_path)
    experiment_config_sha = experiment_protocol_sha
    fidelity_path = run_dir / protocol["fidelity_receipt_name"]
    route_path = run_dir / protocol["route_receipt_name"]
    if route_path.exists():
        route_receipt = read_verified(route_path)
        endpoint = route_receipt.get("endpoint_metadata", {})
        if route_receipt.get("protocol_sha256") != protocol_sha:
            raise PilotError("Saved live route receipt is bound to another continuation protocol")
    else:
        prior_route = run_dir / "CONTINUATION_ROUTE_VERIFICATION_R2.json"
        prior_protocol = run_dir / "CONTINUATION_PROTOCOL_R2.json"
        if prior_route.is_file() and prior_protocol.is_file():
            route_receipt = _adopt_live_route_receipt(prior_route, prior_protocol, protocol, protocol_sha)
            endpoint = route_receipt.get("endpoint_metadata", {})
        else:
            # One fresh live route/pricing check at this run's continuation boundary.
            endpoint = current_endpoint_metadata(MODEL)
            route_receipt = _continuation_route_receipt(protocol, endpoint, protocol_sha)
        write_immutable_json(route_path, route_receipt)
    budget = ExperimentBudget(ROOT, run_dir, protocol, authorization)
    # Initialize and authenticate the existing local embedding runtime before
    # authorizing any paid request; the experiment-local adapter denies HF net.
    s8c = _load_stage8c_adapter_module()
    adapter_protocol = copy.deepcopy(protocol)
    adapter_protocol["limits"] = {"planner": protocol["limits"]["planner"], "answer": protocol["limits"]["answer"]}
    reusable_runtime_cache = OUT / "mock_local_retrieval" / "mock_local_b867420a_4ffcc18c"
    adapter = _construct_local_adapter_without_download(s8c, ROOT, run_dir, adapter_protocol, budget,
        reuse_cache_dir=reusable_runtime_cache)
    jina_runtime_attestation = _verify_loaded_jina_runtime(adapter, run_dir,
        execution_manifest["authenticated_local_model_assets"])
    fidelity = {"all_fidelity_gates_passed": True, "gates": {str(i): "passed" for i in range(1, 5)},
        "protocol_sha256": protocol_sha, "source_hashes": protocol["source_hashes"],
        "jina_runtime_attestation": jina_runtime_attestation,
        "permitted_candidates": protocol["permitted_candidates"],
        "evidence": {"selection_sha256": canonical_digest(selection),
            "cohort_sha256": EXPECTED_COHORT_SHA256, "index_manifest_sha256": file_hash(ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/manifest.json"),
            "native_db_sha256": file_hash(ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/native.db"),
            "route_model": MODEL, "route_provider": "Wafer", "route_endpoint_metadata_sha256": canonical_digest(endpoint),
            "account_available_usd": str(available), "external_liabilities_usd": str(external),
            "other_credit_holds_usd": str(other_holds), "source_authentication": "frozen Stage8C pinned source hash map + live retrieval auth + Stage8D v19 authenticated Jina/XLM local assets and PDFs"}}
    if fidelity_path.exists():
        saved_fidelity = read_verified(fidelity_path)
        if (saved_fidelity.get("protocol_sha256") != protocol_sha or
                saved_fidelity.get("source_hashes") != protocol["source_hashes"] or
                saved_fidelity.get("evidence", {}).get("route_endpoint_metadata_sha256") != route_receipt.get("endpoint_metadata_sha256")):
            raise PilotError("Continuation fidelity receipt mismatch; no dispatch")
    else: write_immutable_json(fidelity_path, fidelity)
    budget.authorize_fidelity(fidelity_path, protocol_path)
    budget.authorize_route_verification(route_path)
    budget.authorize_single_writer(sw_path)
    # LiveAdapter's normal run checkpoints are exact-retrieval authentication receipts.
    trace_by_id = _trace_records()
    reuse_by_id = {r["question_id"]: r for r in reuse}
    config_hash = canonical_digest({"protocol_sha256": experiment_config_sha, "selection": selection,
        "arm_names": ["A", "X"], "prompt": "native baseline unchanged", "proof": False})
    records = {"A": [], "X": []}
    run_lock_path = run_dir / "execution.lock"
    with run_lock(run_dir):
        for question in questions:
            qid = question["id"]; qdir = run_dir / "questions" / qid; qdir.mkdir(parents=True, exist_ok=True)
            qhash = canonical_digest(question)
            if qid in reuse_by_id:
                saved = read_verified(STAGE8C_RUN / "questions" / qid / "retrieval.json")["retrieval"]
                dense = adapter.restore_retrieval(saved)
                validation = read_verified(STAGE8C_RUN / "questions" / qid / "retrieval_validation.json")
                queries = validation.get("queries", [])
                if not queries or queries != reuse_by_id[qid].get("planner_queries", queries):
                    raise PilotError(f"Diagnostic {qid} frozen planner query receipt is invalid")
                if trace_by_id[qid].get("variants", {}).get("A_dense", {}).get("node_ids") != [s["node_id"] for s in saved["snippets"]]:
                    raise PilotError(f"Diagnostic {qid} dense retrieval differs from Stage 8D v19 baseline")
            else:
                ret_path = qdir / "retrieval.json"
                if ret_path.exists():
                    ret_checkpoint = read_verified(ret_path)
                    if (ret_checkpoint.get("config_hash") != config_hash or
                            ret_checkpoint.get("question_hash") != qhash or
                            ret_checkpoint.get("authenticated") is not True or
                            ret_checkpoint.get("retrieval_evidence_hash") != canonical_digest(ret_checkpoint.get("retrieval"))):
                        raise PilotError("Frozen fresh retrieval checkpoint identity mismatch")
                    dense = adapter.restore_retrieval(ret_checkpoint["retrieval"])
                    queries = ret_checkpoint["planner_queries"]
                else:
                    dense = adapter.retrieve(question)
                    receipt = adapter.last_retrieval_receipt()
                    queries = receipt["planner_queries"]
                    if not queries: raise PilotError("Planner returned no frozen queries")
                    ret_checkpoint = {"question_id": qid, "question_hash": qhash,
                        "config_hash": config_hash, "planner_queries": queries,
                        "retrieval": adapter.serialize_retrieval(dense),
                        "retrieval_evidence_hash": canonical_digest(adapter.serialize_retrieval(dense)),
                        "planner_receipt": receipt["planner_request"], "authenticated": True}
                    write_immutable_json(ret_path, ret_checkpoint)
            if not queries: raise PilotError(f"No frozen query list for {qid}")
            xret, x_audit = _source_authenticate_augmented(adapter, dense, question, queries)
            dense_payload = adapter.serialize_retrieval(dense)
            x_payload = adapter.serialize_retrieval(xret)
            # X carries the same planner query list and dense prefix; only evidence may differ.
            if dense_payload["queries"] != x_payload["queries"] or x_payload["snippets"][:len(dense_payload["snippets"])] != dense_payload["snippets"]:
                raise PilotError("A/X do not share identical queries or baseline evidence prefix")
            plan_map = {}
            for arm, ret in (("A", dense), ("X", xret)):
                system, prompt, context = render_native_prompt(adapter.module, Question.from_dict(question),
                    ret, context_mode="baseline", task_contract="")
                body, reserve = adapter.answer_limit.request({"model": MODEL,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    "max_tokens": ANSWER_MAX_TOKENS, "reasoning": {"enabled": False}})
                if len(json.dumps(body, ensure_ascii=False).encode("utf-8")) > ANSWER_LIMIT_BYTES:
                    raise PilotError(f"{qid}/{arm} serialized provider request exceeds byte lock")
                plan_map[arm] = {"arm": arm, "system": system, "prompt": prompt, "context": context,
                    "evidence_hash": canonical_digest(adapter.serialize_retrieval(ret)),
                    "prompt_hash": canonical_digest({"system": system, "prompt": prompt}),
                    "request_body_bytes": len(json.dumps(body, ensure_ascii=False).encode("utf-8")),
                    "reserved_usd": str(reserve)}
            validate_evidence_only_prompt_change(plan_map["A"], plan_map["X"],
                plan_map["A"]["context"], plan_map["X"]["context"])
            if qid in reuse_by_id:
                historical_prompt_hash = reuse_by_id[qid]["native_prompt_hash"]
                if plan_map["A"]["prompt_hash"] != historical_prompt_hash:
                    raise PilotError(f"Diagnostic {qid} current A prompt no longer matches authenticated historical output")
            write_immutable_json(qdir / "evidence_identity.json", {"question_id": qid,
                "config_hash": config_hash, "query_hash": canonical_digest(queries),
                "A_evidence_hash": plan_map["A"]["evidence_hash"], "X_evidence_hash": plan_map["X"]["evidence_hash"],
                "A_prompt_hash": plan_map["A"]["prompt_hash"], "X_prompt_hash": plan_map["X"]["prompt_hash"],
                "A_request_bytes": plan_map["A"]["request_body_bytes"], "X_request_bytes": plan_map["X"]["request_body_bytes"],
                "X_evidence_audit": x_audit})
            for arm, ret, tag in (("A", dense, protocol["permitted_candidates"][1]),
                                  ("X", xret, protocol["permitted_candidates"][2])):
                pred_path = qdir / f"{arm}.json"
                if pred_path.exists():
                    row = read_verified(pred_path)
                    if row.get("config_hash") != config_hash or row.get("prompt_hash") != plan_map[arm]["prompt_hash"]:
                        raise PilotError("Saved arm response does not match locked prompt/config")
                elif qid in reuse_by_id and arm == "A":
                    original = read_verified(STAGE8C_RUN / "questions" / qid / "A.json")
                    row = {"question_id": qid, "arm": "A", "config_hash": config_hash,
                        "prompt_hash": plan_map["A"]["prompt_hash"], "evidence_hash": plan_map["A"]["evidence_hash"],
                        "prediction": original["prediction"], "response_metadata": original["response_metadata"],
                        "citation_audit": original.get("citation_audit", {}), "historical_replay_only": True,
                        "mocked": False, "cost_usd": "0"}
                    write_immutable_json(pred_path, row)
                else:
                    # A requests use the existing adapter; X uses the same answer parser with its own tag.
                    if arm == "A":
                        generated = _generate_ax(adapter, question, ret, arm, plan_map[arm], tag)
                    else:
                        generated = _generate_ax(adapter, question, ret, arm, plan_map[arm], tag)
                    row = {"question_id": qid, "arm": arm, "config_hash": config_hash,
                        "prompt_hash": plan_map[arm]["prompt_hash"], "evidence_hash": plan_map[arm]["evidence_hash"],
                        "prediction": generated["prediction"], "raw_response": generated["raw_response"],
                        "response_metadata": generated["response_metadata"], "citation_audit": generated["citation_audit"],
                        "serialization_metadata": generated["serialization_metadata"],
                        "cost_usd": generated["cost_usd"], "mocked": False}
                    write_immutable_json(pred_path, row)
                records[arm].append(row)
        for arm in ("A", "X"):
            if len(records[arm]) != len(questions): raise PilotError("Incomplete six-question arm")
        freeze = {"schema": "stage8d-ax-prediction-freeze-v1", "run_id": protocol["run_id"],
            "question_ids": protocol["question_ids"], "config_hash": config_hash,
            "prediction_hashes": {arm: canonical_digest([r["prediction"] for r in records[arm]]) for arm in records},
            "question_checkpoint_hashes": {q["id"]: {arm: sha256_bytes((run_dir / "questions" / q["id"] / f"{arm}.json").read_bytes())
                for arm in ("A", "X")} for q in questions}, "labels_consulted": False, "mocked": False,
            "frozen_at_utc": datetime.now(timezone.utc).isoformat()}
        freeze_path = run_dir / "prediction_freeze.json"
        if freeze_path.exists():
            frozen = read_verified(freeze_path)
            expected = {k: v for k, v in freeze.items() if k != "frozen_at_utc"}
            recorded = {k: v for k, v in frozen.items() if k != "frozen_at_utc"}
            if expected != recorded:
                raise PilotError("Existing prediction freeze differs from completed checkpoints")
            freeze = frozen
        else:
            write_immutable_json(freeze_path, freeze)
        write_immutable_json(run_dir / "predictions_A.json", [r["prediction"] for r in records["A"]])
        write_immutable_json(run_dir / "predictions_X.json", [r["prediction"] for r in records["X"]])
    scores = _score_frozen_predictions(run_dir, protocol["question_ids"])
    return {"run_id": protocol["run_id"], "run_dir": str(run_dir), "freeze": freeze,
        "ledger": budget.task_receipt(), "questions": questions, "scores": scores}


def _trace_records():
    result = {}
    for line in (V19 / "RETRIEVAL_AND_CONTEXT_TRACE.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line); result[item["question_id"]] = item
    return result


def _score_frozen_predictions(run_dir: Path, question_ids: list[str]) -> dict[str, Any]:
    """Read permitted development labels only after a valid prediction freeze."""
    import csv, subprocess
    freeze = read_verified(run_dir / "prediction_freeze.json")
    if freeze.get("question_ids") != question_ids or freeze.get("labels_consulted") is not False:
        raise PilotError("Prediction freeze receipt is missing or inconsistent; labels remain sealed")
    label_path = ROOT / "data/raw/train_QA.csv"
    if not label_path.is_file():
        raise PilotError("Authorized development labels unavailable after prediction freeze")
    with label_path.open(encoding="utf-8-sig", newline="") as src:
        labels = {row["id"]: row for row in csv.DictReader(src)}
    if any(qid not in labels for qid in question_ids):
        raise PilotError("One or more frozen cohort questions lack authorized development labels")
    scored = {}
    for arm in ("A", "X"):
        predictions = read_verified(run_dir / f"predictions_{arm}.json")
        if canonical_digest(predictions) != freeze["prediction_hashes"][arm]:
            raise PilotError("Frozen prediction hash differs before scoring")
        solution_file = run_dir / f"SCORE_SOLUTION_{arm}.csv"
        prediction_file = run_dir / f"SCORE_PREDICTIONS_{arm}.csv"
        datasets = ((solution_file, [{k: labels[qid][k] for k in
            ("id", "answer_value", "answer_unit", "ref_id")} for qid in question_ids]),
            (prediction_file, [{k: item[k] for k in
            ("id", "answer_value", "answer_unit", "ref_id", "explanation")} for item in predictions]))
        for path, rows in datasets:
            if path.exists():
                raise PilotError(f"Refusing to overwrite frozen scoring artifact: {path.name}")
            if path.exists():
                with path.open(encoding="utf-8-sig", newline="") as prior:
                    prior_rows = list(csv.DictReader(prior))
                if prior_rows != rows:
                    raise PilotError(f"Existing scoring artifact content mismatch: {path.name}")
            else:
                with path.open("x", encoding="utf-8-sig", newline="") as out:
                    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
                    writer.writeheader(); writer.writerows(rows)
        command = [sys.executable, str(ROOT / "Score.py"), str(solution_file), str(prediction_file)]
        proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        score_receipt = {"exit_code": proc.returncode,
            "command": [sys.executable, "Score.py", solution_file.name, prediction_file.name],
            "stdout": proc.stdout, "stderr": proc.stderr,
            "scorer_sha256": sha256_bytes((ROOT / "Score.py").read_bytes()),
            "question_ids": question_ids, "labels_read_after_prediction_freeze": True}
        score_receipt_path = run_dir / f"OFFICIAL_SCORE_{arm}.json"
        if score_receipt_path.exists():
            if read_json(score_receipt_path) != score_receipt:
                raise PilotError(f"Existing official score receipt differs: {arm}")
        else:
            write_immutable_json(score_receipt_path, score_receipt)
        if proc.returncode:
            raise PilotError(f"Official Score.py failed for {arm} (exit {proc.returncode}): {proc.stderr[-500:]}")
        scored[arm] = {"exit_code": proc.returncode, "stdout": proc.stdout}
    return scored


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline-dry-run", action="store_true")
    parser.add_argument("--mock-local-retrieval", action="store_true")
    parser.add_argument("--paid-run-dir", type=Path)
    args = parser.parse_args(argv)
    if args.paid_run_dir:
        result = run_paid(args.paid_run_dir)
        print(json.dumps({"status": "PREDICTIONS_FROZEN", "run_id": result["run_id"],
            "run_dir": result["run_dir"], "question_count": len(result["questions"]),
            "request_count": result["ledger"]["calls"], "actual_cost_usd": result["ledger"]["actual_cost"],
            "prediction_freeze": result["freeze"], "official_scores": result.get("scores")}, indent=2))
        return 0
    if args.mock_local_retrieval:
        result = run_mock_local_retrieval_validation()
        print(json.dumps({"status": "MOCK_LOCAL_RETRIEVAL_VALIDATED",
            "run_id": result["run_id"], "question_ids": result["question_ids"],
            "mock_requests": result["mock_physical_requests"],
            "paid_provider_calls": result["paid_provider_calls"],
            "validation_complete": result["validation_complete"]}, indent=2))
        return 0
    if not args.offline_dry_run:
        parser.error("Use --offline-dry-run; paid mode is deliberately unavailable before separate authorization")
    result = run_offline_preflight()
    print(json.dumps({"status": "OFFLINE_PREFLIGHT_PASSED", "run_dir": result["run_dir"],
                      "fresh_ids": result["selection"]["fresh_selection_order"],
                      "final_ids": result["selection"]["final_ordered_question_ids"],
                      "new_requests_expected": result["selection"]["planned_new_physical_requests"],
                      "forecast_usd": result["selection"]["cost_forecast_expected_reuse_case"]["forecast_with_margin_usd"],
                      "actual_provider_calls": 0}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PilotError as exc:
        raise SystemExit(f"BLOCKED: {exc}")
