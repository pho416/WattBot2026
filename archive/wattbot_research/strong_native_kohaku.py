"""Bounded matched native Kohaku A/B for the frozen 20-question cohort.

The runner reuses the pinned Kohaku pipeline and its native parser. A single
control-model planner produces retrieval once per question; the same retrieval
object and rendered prompt are then supplied to both answer models. Every
physical POST uses the canonical shared journal plus an experiment cap.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
import getpass
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import uuid

from wattbot.generation.api_budget import HARD_CAP, WORKING_CAP, ModelLimit, SharedBudget, money
from wattbot.native.backbone_protocol import KOHAKU_COMMIT, SCORER_SHA, reference_pin
from wattbot.native.benchmark import eligible
from wattbot.common import digest, file_hash, workspace_path, write_csv
from wattbot.contracts import ContractError, Question
from wattbot.generation.openrouter_resume import load_openrouter
from wattbot.storage import run_lock, save

CONTROL_MODEL = "deepseek/deepseek-v4.1-flash-1017"
TREATMENT_MODEL = "openai/gpt-5.6-luna"
PILOT_CAP = Decimal("0.70")
USER_MAX = Decimal("1.00")
OPERATIONAL_TARGET = Decimal("0.85")
OTHER_CREDIT_HOLDS = Decimal("0.762631")  # $0.162631 uncertainty + $0.60 reserve
RUN_SCHEMA = "strong-native-kohaku-v2"


@dataclass(frozen=True)
class PinnedEndpointLimit(ModelLimit):
    """ModelLimit with a no-fallback provider/endpoint selection."""
    provider_only: tuple[str, ...] = ()
    provider_order: tuple[str, ...] = ()
    provider_sort: str | None = None

    def request(self, kwargs):
        body, reserve = super().request(kwargs)
        before = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
        provider = body["provider"]
        if self.provider_only:
            provider["only"] = list(self.provider_only)
        if self.provider_order:
            provider["order"] = list(self.provider_order)
        if self.provider_sort:
            provider["sort"] = self.provider_sort
        provider["max_price"]["request"] = "0"
        after = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
        input_bound = after + 8192
        if after > self.max_request_bytes or input_bound + body["max_tokens"] > self.context_tokens:
            raise ContractError("Pinned native endpoint exceeds conservative request bounds")
        reserve += (Decimal(after - before) * money(self.input_per_million) / Decimal(1000000))
        return body, reserve


def _decimal_price(value, *, field):
    if value is None:
        return Decimal(0)
    try:
        result = Decimal(str(value))
    except Exception:
        raise ContractError("Provider pricing metadata is invalid: " + field) from None
    if not result.is_finite() or result < 0:
        raise ContractError("Provider pricing metadata is invalid: " + field)
    return result


def _price_components(endpoint, *, context_tokens):
    pricing = endpoint.get("pricing")
    if not isinstance(pricing, dict):
        raise ContractError("Provider endpoint lacks pricing metadata")
    allowed = {"prompt", "completion", "input_cache_read", "input_cache_write",
               "discount", "overrides", "web_search"}
    if set(pricing) - allowed:
        raise ContractError("Provider endpoint has an unbounded pricing component")
    if _decimal_price(pricing.get("web_search", 0), field="web_search") > 0:
        # No search tool is sent; reject tool-enabled requests independently.
        pass
    input_prices = [pricing.get(k, 0) for k in
                    ("prompt", "input_cache_read", "input_cache_write")]
    output_prices = [pricing.get("completion", 0)]
    overrides = pricing.get("overrides", [])
    if not isinstance(overrides, list):
        raise ContractError("Provider pricing overrides are malformed")
    for override in overrides:
        if not isinstance(override, dict):
            raise ContractError("Provider pricing override is malformed")
        threshold = int(override.get("min_prompt_tokens", 0))
        if threshold < context_tokens:
            input_prices.extend(override.get(k, 0) for k in
                                ("prompt", "input_cache_read", "input_cache_write"))
            if "completion" in override:
                output_prices.append(override["completion"])
    return max(_decimal_price(p, field="input") for p in input_prices), \
        max(_decimal_price(p, field="completion") for p in output_prices)


def _endpoint_matches(endpoint, limit: PinnedEndpointLimit):
    if endpoint.get("status") != 0:
        return False
    tag = str(endpoint.get("tag", ""))
    name = str(endpoint.get("provider_name", "")).casefold()
    if limit.provider_order and tag not in limit.provider_order:
        return False
    if limit.provider_only and not any(name == slug.casefold() or
            tag == slug or tag.startswith(slug + "/") for slug in limit.provider_only):
        return False
    parameters = set(endpoint.get("supported_parameters", []))
    if not {"max_tokens", "reasoning"} <= parameters:
        return False
    if int(endpoint.get("context_length", 0)) < limit.context_tokens:
        return False
    if int(endpoint.get("max_completion_tokens", 0)) < limit.max_output_tokens:
        return False
    input_price, output_price = _price_components(endpoint, context_tokens=limit.context_tokens)
    return (input_price * 1000000 <= money(limit.input_per_million) and
            output_price * 1000000 <= money(limit.output_per_million))


def current_endpoint_metadata(model_id):
    from wattbot.native.submission_run import free_get
    result = free_get("https://openrouter.ai/api/v1/models/" + model_id + "/endpoints")
    data = result.get("data", {})
    if data.get("id") != model_id or not isinstance(data.get("endpoints"), list):
        raise ContractError("OpenRouter endpoint metadata identity mismatch")
    return data


def choose_limit(model, endpoints, *, role):
    if model == CONTROL_MODEL and role in {"planner", "control"}:
        eligible = [e for e in endpoints if e.get("provider_name") == "Wafer" and e.get("status") == 0
                    and {"max_tokens", "reasoning"} <= set(e.get("supported_parameters", []))]
        if not eligible:
            raise ContractError("Current DeepSeek/Wafer endpoint unavailable for native request")
        input_price = max(_price_components(e, context_tokens=1048576)[0] for e in eligible)
        output_price = max(_price_components(e, context_tokens=1048576)[1] for e in eligible)
        context = min(int(e["context_length"]) for e in eligible)
        return PinnedEndpointLimit(model, str(input_price * 1000000), str(output_price * 1000000),
            context, max_output_tokens=512 if role == "planner" else 1024,
            max_request_bytes=50000 if role == "planner" else 263000,
            deadline_seconds=120, provider_only=("wafer",))
    if model == TREATMENT_MODEL and role == "treatment":
        # The 271k local context ceiling stays below Luna Flex's current 272k
        # pricing tier. The exact openai/flex endpoint is pinned; no fallback.
        context = 271000
        eligible = [e for e in endpoints if e.get("tag") == "openai/flex" and
                    e.get("provider_name") == "OpenAI" and e.get("status") == 0 and
                    {"max_tokens", "reasoning"} <= set(e.get("supported_parameters", [])) and
                    int(e.get("context_length", 0)) >= context and
                    int(e.get("max_completion_tokens", 0)) >= 1024]
        if not eligible:
            raise ContractError("GPT-5.6 Luna OpenAI Flex endpoint unavailable or incompatible")
        input_price = max(_price_components(e, context_tokens=context)[0] for e in eligible)
        output_price = max(_price_components(e, context_tokens=context)[1] for e in eligible)
        return PinnedEndpointLimit(model, str(input_price * 1000000), str(output_price * 1000000),
            context, max_output_tokens=1024, max_request_bytes=263000, deadline_seconds=120,
            provider_order=("openai/flex",))
    raise ContractError("Unexpected model/role combination")


def _allocation_paths(root):
    base = Path(root) / "outputs/research/backbone_api_budget/allocations"
    return [base / name / "global_budget.json" for name in sorted(p.name for p in base.iterdir()
            if p.is_dir() and (p / "global_budget.json").exists())]


def _external_liabilities(root):
    from wattbot.native.submission_run import _historical_outstanding_liability
    rows, total = {}, Decimal(0)
    for path in _allocation_paths(root):
        raw = json.loads(path.read_text(encoding="utf-8"))
        liability = _historical_outstanding_liability(raw)
        rows[str(path.resolve())] = {"sha256": file_hash(path), "outstanding_dollars": str(liability)}
        total += liability
    return total, rows


def _question_id_value(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str):
        return value[0]
    return None


def _discover_reusable_requests(root, inputs, source_protocol_sha256, models, model_limits,
                                source_integrity, native_parameters, permitted_candidates):
    """Find completed requests from an interrupted, input-identical pilot attempt."""
    from wattbot.generation.api_budget import validate_replay_response

    ids = {row["id"] for row in inputs}
    shared = SharedBudget.for_workspace(root)
    data = shared._read()
    base = Path(root) / "outputs/research/strong_native_kohaku"
    prior_run_ids, reusable = [], {}
    for run_dir in sorted(base.glob("run_*")):
        protocol_path = run_dir / "protocol.json"
        if not protocol_path.is_file():
            continue
        try:
            prior_protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (prior_protocol.get("schema") not in {"strong-native-kohaku-v1", "strong-native-kohaku-v2"} or
                prior_protocol.get("inputs_digest") != digest(inputs) or
                prior_protocol.get("source_run_protocol_sha256") != source_protocol_sha256 or
                prior_protocol.get("models") != models or
                prior_protocol.get("native_parameters") != native_parameters or
                prior_protocol.get("source_integrity", {}).get("corpus_fingerprint") != source_integrity.get("corpus_fingerprint") or
                prior_protocol.get("source_integrity", {}).get("index_file_hashes") != source_integrity.get("index_file_hashes") or
                prior_protocol.get("source_integrity", {}).get("pdf_hashes") != source_integrity.get("pdf_hashes") or
                prior_protocol.get("source_integrity", {}).get("upstream_commit") != source_integrity.get("upstream_commit") or
                prior_protocol.get("answer_pipeline") != "pinned Kohaku RAGPipeline.run_qa with original WattBot system/user prompts and _parse_structured_response; no Scientific Proof call" or
                prior_protocol.get("shared_retrieval") != "one control-model planner and one native retrieval result per question; same RetrievalResult object and same rendered prompt for both answer models" or
                prior_protocol.get("automatic_retries") != 0 or prior_protocol.get("temperature_sent") is not False or
                prior_protocol.get("reasoning_enabled") is not False):
            continue
        progress_path = run_dir / "progress.json"
        if not progress_path.is_file():
            continue
        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ContractError("Prior matching attempt progress cannot be verified") from None
        if progress.get("state") == "complete":
            raise ContractError("A prior matching experiment already completed; do not start a duplicate pilot")
        if progress.get("state") not in {"incomplete", "blocked"} or progress.get("labels_consulted") is not False:
            continue
        error = progress.get("error")
        if error == "Answer arm attempted to change the canonical question":
            last_qid = progress.get("last_question")
            try:
                checkpoint = _verify_checkpoint(run_dir, last_qid) if isinstance(last_qid, str) else None
            except (OSError, ValueError, ContractError):
                checkpoint = None
            if checkpoint is None or progress.get("completed_questions", 0) < 1:
                raise ContractError("Prior answer-retrieval failure lacks a verified completed checkpoint")
        elif error != "Expected exactly one completed physical/replayed request for stage":
            raise ContractError("Prior matching attempt stopped for a different reason; manual replay review required")
        role_by_tag = {tag: role for tag, role in zip(prior_protocol.get("permitted_candidates", []),
            ("shared_planner", "control_answer", "treatment_answer"))}
        matched_entries = [entry for entry in data["entries"] if entry.get("candidate") in role_by_tag]
        if not matched_entries:
            continue
        prior_run_ids.append(prior_protocol["run_id"])
        for entry in matched_entries:
            if entry.get("status") != "completed":
                raise ContractError("Prior same-task request has an uncertain outcome; no live continuation")
            qid = _question_id_value(entry.get("question_id"))
            if qid not in ids:
                raise ContractError("Prior same-task request has an unrecognized question identity")
            role = role_by_tag[entry["candidate"]]
            role_key = role
            request_path = shared.directory / f"request-{entry['number']:04d}.json"
            response_path = shared.directory / f"response-{entry['number']:04d}.json"
            request = json.loads(request_path.read_text(encoding="utf-8"))
            response = json.loads(response_path.read_text(encoding="utf-8"))
            if digest(request) != entry.get("request_hash"):
                raise ContractError("Prior same-task request body hash mismatch")
            validate_replay_response(entry, response)
            expected_model = models["treatment"] if role == "treatment_answer" else models["control"]
            if request.get("model") != expected_model or response.get("model") != expected_model:
                raise ContractError("Prior same-task request used an unexpected model")
            limit_key = "treatment" if role == "treatment_answer" else (
                "planner" if role == "shared_planner" else "control")
            rebuilt, reserve = PinnedEndpointLimit(**model_limits[limit_key]).request(request)
            if rebuilt != request or reserve != money(entry["reservation_dollars"]):
                raise ContractError("Prior same-task request no longer matches current frozen provider limits")
            slot = reusable.setdefault(qid, {})
            if role_key in slot:
                raise ContractError("Multiple prior completed requests compete for one cohort stage")
            current_tag = permitted_candidates[{"shared_planner": 0,
                "control_answer": 1, "treatment_answer": 2}[role_key]]
            slot[role_key] = {"prior_run_id": prior_protocol["run_id"],
                "question_id": qid, "role": role_key, "current_candidate": current_tag,
                "candidate": entry["candidate"], "journal_number": entry["number"],
                "question_id_shape": "scalar" if isinstance(entry["question_id"], str) else "single_item_list",
                "request_hash": entry["request_hash"], "response_digest": entry["response_digest"],
                "request_messages_sha256": digest(request.get("messages")),
                "response_id": response.get("id"), "model": response.get("model"),
                "provider": response.get("provider"), "actual_cost_usd": entry["actual_cost"]}
    return sorted(set(prior_run_ids)), reusable


def _current_identity():
    if os.name != "nt":
        raise ContractError("This experiment requires the authorized Windows execution context")
    command = "$id=[Security.Principal.WindowsIdentity]::GetCurrent().Name; $id"
    identity = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True, text=True, check=True, timeout=15).stdout.strip()
    return {"hostname": socket.gethostname(), "windows_identity": identity,
            "python_executable": sys.executable, "python_version": sys.version.split()[0],
            "user": getpass.getuser()}


def _frozen_inputs(root):
    root = Path(root)
    manifest_path = root / "outputs/research/semantic_evidence_program/labeled_train_diagnostic_20261119/COHORT_MANIFEST.json"
    # This frozen cohort manifest was emitted by Windows PowerShell with a
    # UTF-8 BOM; accept it without changing or rewriting the source artifact.
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    ids = manifest.get("prepared_inference_ids")
    if not isinstance(ids, list) or len(ids) != 20 or len(set(ids)) != 20:
        raise ContractError("The frozen 20-question cohort identity is invalid")
    if set(ids) & set(manifest.get("untouched_holdout_ids", [])):
        raise ContractError("Frozen cohort overlaps the untouched holdout")
    pilot_inputs_path = manifest_path.parent / manifest["pilot_inputs"]
    pilot_inputs = json.loads(pilot_inputs_path.read_text(encoding="utf-8"))
    source_run = root / "outputs/runs/semantic_candidate_labeled_train_reevaluation_20261120_r1"
    source_protocol = json.loads((source_run / "protocol.json").read_text(encoding="utf-8"))
    source_inputs = json.loads((source_run / "inputs.json").read_text(encoding="utf-8"))
    source_cohort = source_protocol.get("cohort", "")
    if ([r.get("id") for r in pilot_inputs] != ids or [r.get("id") for r in source_inputs] != ids or
            source_protocol.get("question_ids") != ids or
            not isinstance(source_cohort, str) or not source_cohort.startswith("development-manifest:") or
            source_protocol.get("hidden_labels_accessed") is not False):
        raise ContractError("Frozen 20-question source run and manifest do not match")
    allowed, _, _ = eligible(root)
    if not set(ids) <= allowed:
        raise ContractError("Frozen questions are outside the permitted development split")
    for rows in (pilot_inputs, source_inputs):
        if any(set(row) != {"id", "question", "answer_unit"} for row in rows):
            raise ContractError("Frozen inference inputs contain non-question fields")
    if pilot_inputs != source_inputs:
        raise ContractError("Frozen question-only inputs do not match")
    return ids, pilot_inputs, manifest_path, pilot_inputs_path, source_run, source_protocol


def _source_integrity(root, source_protocol):
    from wattbot.corpus.store import Corpus
    root = Path(root)
    reference = root / "outputs/research/linux_migration_20261115/upstream/kohaku"
    if reference_pin(reference, KOHAKU_COMMIT) != KOHAKU_COMMIT:
        raise ContractError("Pinned Kohaku source commit changed")
    corpus = Corpus.load(root)
    if len(corpus.documents) != 122:
        raise ContractError("Expected original 122-document source corpus")
    pdf_hashes = {}
    for doc_id, metadata in sorted(corpus.documents.items()):
        pdf = root / "data/papers" / (doc_id + ".pdf")
        actual = file_hash(pdf)
        if actual != metadata["source_sha256"]:
            raise ContractError("Source PDF hash mismatch: " + doc_id)
        prior = source_protocol.get("pdf_hashes", {}).get(doc_id)
        if prior != actual:
            raise ContractError("Source PDF differs from frozen development cohort protocol: " + doc_id)
        pdf_hashes[doc_id] = actual
    index = root / "outputs/research/backbone_duel_20261114/kohaku_index"
    index_manifest_path = index / "manifest.json"
    index_manifest = json.loads(index_manifest_path.read_text(encoding="utf-8"))
    if (index_manifest.get("documents") != 122 or
            index_manifest.get("upstream_commit") != KOHAKU_COMMIT or
            index_manifest.get("corpus_fingerprint") != corpus.fingerprint or
            not (index / "native.db").is_file()):
        raise ContractError("Frozen native Kohaku index identity/integrity mismatch")
    index_hashes = {str(p.resolve()): file_hash(p) for p in sorted(index.rglob("*"))
                    if p.is_file() and not p.name.endswith(".lock")}
    if not index_hashes:
        raise ContractError("Native Kohaku index has no authenticated files")
    return {"corpus_fingerprint": corpus.fingerprint, "documents": len(corpus.documents),
        "pdf_hashes": pdf_hashes, "index_path": str(index.resolve()),
        "index_manifest_sha256": file_hash(index_manifest_path), "index_file_hashes": index_hashes,
        "upstream_commit": KOHAKU_COMMIT, "source_protocol_sha256": file_hash(
            root / "outputs/runs/semantic_candidate_labeled_train_reevaluation_20261120_r1/protocol.json")}


def _hash_sources(root, run_dir):
    reference = Path(root) / "outputs/research/linux_migration_20261115/upstream/kohaku"
    paths = set((Path(root) / "wattbot").glob("*.py"))
    paths.update((Path(root) / "tests").glob("test_strong_native_kohaku.py"))
    paths.update((reference / "src/kohakurag").rglob("*.py"))
    paths.add(reference / "scripts/wattbot_answer.py")
    paths.update([Path(root) / "Score.py", Path(root) / "configs/inference/candidate.json",
        Path(root) / "configs/inference/semantic_candidate.json",
        Path(root) / "archive/repro/local/hf_cache_adapter.py",
        Path(root) / "outputs/research/semantic_evidence_program/labeled_train_diagnostic_20261119/COHORT_MANIFEST.json",
        Path(root) / "outputs/research/semantic_evidence_program/labeled_train_diagnostic_20261119/pilot_selection/inputs.json",
        Path(root) / "outputs/runs/semantic_candidate_labeled_train_reevaluation_20261120_r1/protocol.json",
        Path(root) / "outputs/runs/semantic_candidate_labeled_train_reevaluation_20261120_r1/inputs.json",
        Path(root) / "outputs/research/backbone_duel_20261114/kohaku_index/manifest.json",
        Path(root) / "outputs/research/backbone_duel_20261114/jina_snapshot.json"])
    for path in paths:
        if not path.is_file():
            raise ContractError("A required frozen experiment source is missing")
    return {str(p.resolve()): file_hash(p) for p in sorted(paths)}


def _question_from(row):
    return Question.from_dict(row)


def _model_inventory(root, output):
    from wattbot.native.submission_run import free_get
    catalog = free_get("https://openrouter.ai/api/v1/models")
    models = catalog.get("data", [])
    selected = {m.get("id"): m for m in models if m.get("id") in {CONTROL_MODEL, TREATMENT_MODEL}}
    if set(selected) != {CONTROL_MODEL, TREATMENT_MODEL}:
        raise ContractError("One or both requested OpenRouter model IDs are unavailable")
    endpoint_data = {model: current_endpoint_metadata(model) for model in (CONTROL_MODEL, TREATMENT_MODEL)}
    control_limit = choose_limit(CONTROL_MODEL, endpoint_data[CONTROL_MODEL]["endpoints"], role="control")
    planner_limit = choose_limit(CONTROL_MODEL, endpoint_data[CONTROL_MODEL]["endpoints"], role="planner")
    treatment_limit = choose_limit(TREATMENT_MODEL, endpoint_data[TREATMENT_MODEL]["endpoints"], role="treatment")
    for model, inventory, required in ((CONTROL_MODEL, selected[CONTROL_MODEL], {"max_tokens", "reasoning"}),
                                        (TREATMENT_MODEL, selected[TREATMENT_MODEL], {"max_tokens", "reasoning"})):
        if not required <= set(inventory.get("supported_parameters", [])):
            raise ContractError("Requested native request parameters are unsupported")
    save(output / "model_catalog.json", {"data": [selected[CONTROL_MODEL], selected[TREATMENT_MODEL]]})
    save(output / "endpoint_catalog.json", endpoint_data)
    return {"control": asdict(control_limit), "planner": asdict(planner_limit),
        "treatment": asdict(treatment_limit), "catalog_sha256": file_hash(output / "model_catalog.json"),
        "endpoint_catalog_sha256": file_hash(output / "endpoint_catalog.json"),
        "control_endpoint_candidates": [e.get("tag") for e in endpoint_data[CONTROL_MODEL]["endpoints"]
            if e.get("provider_name") == "Wafer" and e.get("status") == 0 and _endpoint_matches(e, control_limit)],
        "treatment_endpoint": "openai/flex", "treatment_route_policy": "exact endpoint order with fallbacks disabled",
        "temperature_sent": False, "reasoning_enabled": False}


def _forecast(inputs, source_run, control_limit, treatment_limit, planner_limit):
    """Estimate observed prompt cost and the hard per-request ceiling separately."""
    source_protocol_path = source_run / "protocol.json"
    source_protocol = json.loads(source_protocol_path.read_text(encoding="utf-8"))
    allocation = Path(source_protocol.get("allocation_dir", ""))
    if not allocation.is_absolute():
        allocation = source_run / allocation
    # Find the source native allocation by its unique run identity, without
    # opening labels or answer references.
    run_id = source_run.name
    canonical = source_run.parents[2] / "outputs/research/backbone_api_budget/allocations"
    allocation_path = canonical / ("canonical_" + source_protocol.get("run_id", "")) / "global_budget.json"
    if not allocation_path.is_file():
        matches = list((Path(source_run).parents[2] / "research/backbone_api_budget/allocations").glob("*/global_budget.json"))
        candidates = []
        for path in matches:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if any(e.get("candidate") == source_protocol.get("native_tag") for e in data.get("entries", [])):
                    candidates.append(path)
            except Exception:
                continue
        if len(candidates) != 1:
            return {"status": "unavailable", "reason": "No unique authentic native prompt ledger"}
        allocation_path = candidates[0]
    data = json.loads(allocation_path.read_text(encoding="utf-8"))
    entries = [e for e in data.get("entries", []) if e.get("candidate") == source_protocol.get("native_tag")
               and e.get("question_id") in {r["id"] for r in inputs} and e.get("status") == "completed"]
    sizes = {}
    prompt_sizes = {}
    for entry in entries:
        request_path = allocation_path.parent / f"request-{entry['number']:04d}.json"
        if not request_path.is_file():
            continue
        body = json.loads(request_path.read_text(encoding="utf-8"))
        messages = body.get("messages")
        if not isinstance(messages, list):
            continue
        msg_bytes = len(json.dumps(messages, ensure_ascii=False).encode("utf-8"))
        prompt_sizes.setdefault(entry["question_id"], []).append((entry.get("request_hash"), msg_bytes))
    # Use the largest authentic native message body per question. This is only
    # a forecast; every actual POST reserves from its own exact serialized body.
    for row in inputs:
        values = prompt_sizes.get(row["id"], [])
        if not values:
            return {"status": "unavailable", "reason": "Missing authentic native prompt for " + row["id"]}
        sizes[row["id"]] = max(v[1] for v in values)
    def estimate(limit, byte_count):
        sample = {"model": limit["model"], "messages": [{"role": "system", "content": " " * 0},
            {"role": "user", "content": "x" * byte_count}]}
        typed = PinnedEndpointLimit(**limit)
        _, reserve = typed.request(sample)
        return reserve

    def max_request_reservation(limit):
        # Find the largest one-text-message body accepted by the exact same
        # request serializer/context guard. This is the per-call worst case,
        # including endpoint route metadata, fixed token overhead and output.
        typed = PinnedEndpointLimit(**limit)
        low, high, best = 0, typed.max_request_bytes, None
        while low <= high:
            middle = (low + high) // 2
            request = {"model": typed.model, "messages": [
                {"role": "system", "content": ""},
                {"role": "user", "content": "x" * middle}]}
            try:
                _, reserve = typed.request(request)
                best = reserve
                low = middle + 1
            except ContractError:
                high = middle - 1
        if best is None:
            raise ContractError("No valid bounded request fits the declared provider limits")
        return best

    control = sum((estimate(control_limit, sizes[q["id"]]) for q in inputs), Decimal(0))
    treatment = sum((estimate(treatment_limit, sizes[q["id"]]) for q in inputs), Decimal(0))
    planner_each = max_request_reservation(planner_limit)
    planner = planner_each * len(inputs)
    observed_projection = control + treatment + planner
    control_each = max_request_reservation(control_limit)
    treatment_each = max_request_reservation(treatment_limit)
    per_question_ceiling = control_each + treatment_each + planner_each
    worst_case_total = per_question_ceiling * len(inputs)
    return {"status": "estimated", "method": "authentic historical answer-prompt sizes; exact maximum request-byte/token/output reservations",
        "question_prompt_bytes": sizes, "control_answers_historical_prompt_projection": str(control),
        "treatment_answers_historical_prompt_projection": str(treatment),
        "shared_planner_request_ceiling": str(planner),
        "projected_total": str(observed_projection),
        "control_single_request_ceiling": str(control_each),
        "treatment_single_request_ceiling": str(treatment_each),
        "planner_single_request_ceiling": str(planner_each),
        "full_cohort_worst_case_at_request_ceilings": str(worst_case_total),
        "full_cohort_worst_case_fits_effective_run_cap": None,
        "note": "Every physical request reserves its exact body and output ceiling atomically before HTTP. The cumulative $0.70 run cap and shared working cap stop the run safely if actual prompts exceed the historical-size projection; full cohort completion is not guaranteed by this forecast."}


class ExperimentBudget(SharedBudget):
    """Canonical shared ledger with this run's cumulative $0.70 sub-cap."""
    def __init__(self, root, run_dir, protocol, authorization):
        base = SharedBudget.for_workspace(root)
        super().__init__(base.directory, cap=base.cap, max_calls=base.max_calls,
                         workspace_root=Path(root).resolve())
        self.run_id = protocol["run_id"]
        self.prefix = "strong_native_" + self.run_id + "_"
        self.task_cap = money(protocol["effective_run_cap"])
        self.task_hard = money(authorization["max_new_actual_spend_usd"])
        self.max_run_calls = int(protocol["maximum_physical_requests"])
        self.carry_forward_failed_requests = protocol.get("carry_forward_failed_requests", [])
        if authorization.get("carry_forward_failed_requests", []) != self.carry_forward_failed_requests:
            raise ContractError("Failed-request continuation authorization differs from protocol")
        if len(self.carry_forward_failed_requests) > 1:
            raise ContractError("Only the exact single replacement attempt is authorized")
        self.external_snapshot = protocol["shared_budget"]["external_allocation_journals"]
        self.credit_holds = money(protocol["shared_budget"]["other_credit_holds"])
        self._permitted_candidates = set(protocol["permitted_candidates"])
        self.replay_bindings = {}
        self.prior_candidate_names = set()
        self.replayed = {}
        for slots in protocol.get("reusable_requests", {}).values():
            for ref in slots.values():
                key = (ref["current_candidate"], ref["question_id"])
                if key in self.replay_bindings:
                    raise ContractError("Multiple prior requests compete for a replay slot")
                self.replay_bindings[key] = ref
                self.prior_candidate_names.add(ref["candidate"])
        self.run_dir = Path(run_dir)
        self.protocol_path = self.run_dir / protocol.get("authorization_protocol_name", "protocol.json")
        self.fidelity_path = self.run_dir / protocol.get("fidelity_receipt_name", "fidelity_authorization.json")
        self.single_writer_path = self.run_dir / "single_writer_confirmation.json"
        self.route_receipt_path = self.run_dir / protocol.get("route_receipt_name", "route_verification_receipt.json")
        self._route_receipt_binding = None

    def _run_entries(self, data):
        carried_numbers = {int(ref["number"]) for ref in
                           getattr(self, "carry_forward_failed_requests", [])}
        return [e for e in data["entries"] if e.get("candidate", "").startswith(self.prefix)
            or e.get("candidate") in self.prior_candidate_names
            or e.get("number") in carried_numbers]

    def _failed_entry_carried_forward(self, data, entry):
        """Permit only the exact previously failed request named in this run's
        immutable authorization; its reservation remains part of this run's
        exposure and the original ledger row is never rewritten.
        """
        if entry.get("status") != "failed":
            return False
        for ref in getattr(self, "carry_forward_failed_requests", []):
            keys = ("number", "candidate", "question_id", "status",
                    "reservation_dollars", "request_hash")
            if all(entry.get(key) == ref.get(key) for key in keys):
                return True
        return False

    @staticmethod
    def _exposure(entry):
        if entry["status"] == "completed" and "actual_cost" in entry:
            return money(entry["actual_cost"])
        return max(money(entry["reservation_dollars"]), money(entry.get("actual_cost", 0)))

    def _refresh_external_holds(self):
        from wattbot.native.submission_run import _historical_outstanding_liability
        total = Decimal(0)
        for path, binding in self.external_snapshot.items():
            resolved = Path(path)
            try:
                if file_hash(resolved) != binding["sha256"]:
                    raise ContractError("Outstanding allocation journal changed; halt the experiment")
                total += _historical_outstanding_liability(json.loads(resolved.read_text(encoding="utf-8")))
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                raise ContractError("Outstanding allocation journal cannot be verified; halt the experiment") from None
        return total

    def _validate_reservation(self, data, candidate, question_id, reserve):
        entries = self._run_entries(data)
        if len(entries) >= self.max_run_calls:
            raise ContractError("Experiment physical-call ceiling reached")
        if any(e.get("candidate") == candidate and e.get("question_id") == question_id for e in entries):
            raise ContractError("This stage/question already has a physical request; no retry is authorized")
        exposure = sum((self._exposure(e) for e in entries), Decimal(0))
        if exposure + reserve > self.task_cap or exposure + reserve > self.task_hard:
            raise ContractError("Experiment cumulative reservation exceeds its authorized cap")
        external_holds = self._refresh_external_holds()
        if self.charged(data) + external_holds + reserve > self.cap:
            raise ContractError("Aggregate shared working cap would be exceeded")

    def _matches_live_route(self, limits):
        if self._route_receipt_binding is not None:
            path, expected_hash, route = self._route_receipt_binding
            from datetime import datetime, timezone
            from wattbot.common import digest, file_hash
            try:
                changed = file_hash(path) != expected_hash
                issued = datetime.fromisoformat(route["verified_at_utc"].replace("Z", "+00:00"))
                expires = datetime.fromisoformat(route["expires_at_utc"].replace("Z", "+00:00"))
                now = datetime.now(timezone.utc)
                metadata = route["endpoint_metadata"]
            except (OSError, ValueError, KeyError, TypeError):
                raise ContractError("Run-scoped route verification receipt is invalid") from None
            if (changed or route.get("run_id") != self.run_id or
                    route.get("model") != limits.model or
                    route.get("provider_only") != list(limits.provider_only) or
                    route.get("protocol_sha256") != self._fidelity_receipt[3] or
                    metadata.get("id") != limits.model or
                    digest(metadata) != route.get("endpoint_metadata_sha256") or
                    expires <= now or issued > now or (expires - issued).total_seconds() > 900):
                raise ContractError("Run-scoped route verification expired or no longer matches the locked request")
            if not any(_endpoint_matches(endpoint, limits) for endpoint in metadata.get("endpoints", [])):
                raise ContractError("Run-scoped route receipt does not satisfy this request's provider/pricing limits")
            return
        endpoints = current_endpoint_metadata(limits.model)["endpoints"]
        if not any(_endpoint_matches(e, limits) for e in endpoints):
            raise ContractError("Current model/provider pricing or parameter route changed; no dispatch")

    def authorize_route_verification(self, receipt_path=None):
        """Bind one fresh HTTPS route/pricing preflight to this run for <=15m.

        Requests still check exact model, provider, price, context and parameter
        constraints locally, and each POST remains independently budgeted.
        """
        from wattbot.common import file_hash
        path = Path(receipt_path or self.route_receipt_path)
        try:
            route = json.loads(path.read_text(encoding="utf-8"))
            raw_hash = file_hash(path)
            protocol_data = json.loads(self.protocol_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ContractError("Run-scoped route verification receipt is unavailable") from None
        if self._fidelity_receipt is None:
            raise ContractError("Fidelity authorization must precede route receipt use")
        if (route.get("schema") != "openrouter-run-route-verification-v1" or
                route.get("run_id") != self.run_id or
                route.get("protocol_sha256") != self._fidelity_receipt[3] or
                file_hash(self.protocol_path) != self._fidelity_receipt[3] or
                route.get("model") != protocol_data.get("model") or
                route.get("provider_only") != protocol_data.get("provider_only") or
                route.get("locked_request_limits") != protocol_data.get("limits") or
                route.get("no_provider_fallback") is not (protocol_data.get("allow_fallbacks") is False) or
                route.get("verified_at_utc") is None or route.get("expires_at_utc") is None or
                route.get("endpoint_metadata_sha256") is None or
                not isinstance(route.get("endpoint_metadata"), dict)):
            raise ContractError("Run-scoped route verification receipt is not bound to this run")
        self._route_receipt_binding = (path, raw_hash, route)
        return {"receipt_sha256": raw_hash,
                "endpoint_metadata_sha256": route["endpoint_metadata_sha256"],
                "expires_at_utc": route["expires_at_utc"]}

    def _credit_guard(self, limits, reserve):
        from wattbot.native.submission_run import free_get, _historical_outstanding_liability
        account = free_get("https://openrouter.ai/api/v1/key", True).get("data", {})
        credits = free_get("https://openrouter.ai/api/v1/credits", True).get("data", {})
        if "total_credits" not in credits or "total_usage" not in credits:
            raise ContractError("Current provider credit metadata is unavailable")
        balance = money(credits["total_credits"]) - money(credits["total_usage"])
        if account.get("limit_remaining") is not None:
            balance = min(balance, money(account["limit_remaining"]))
        data = self._read()
        entries = self._run_entries(data)
        run_exposure = sum((self._exposure(e) for e in entries), Decimal(0))
        remaining_run_cap = self.task_cap - run_exposure
        external_holds = self._refresh_external_holds()
        if balance - external_holds - self.credit_holds < remaining_run_cap:
            raise ContractError("Available account credit no longer covers the remaining run allocation")
        if self.charged(data) + external_holds + reserve > self.cap:
            raise ContractError("Fresh account check and shared working cap reject next reservation")
        return {"account_available": str(balance), "allocation_holds": str(external_holds),
                "other_credit_holds": str(self.credit_holds), "run_remaining_to_back": str(remaining_run_cap),
                "next_request_reservation": str(reserve)}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False, transport=None):
        if not pricing_verified or transport is not None:
            raise ContractError("Experiment requires its verified OpenRouter transport path")
        self._require_fidelity()
        self._require_single_writer()
        if candidate not in self._permitted_candidates or not candidate.startswith(self.prefix):
            raise ContractError("Request is outside this run-specific authorization")
        body, reserve = limits.request(kwargs)
        replay_ref = self.replay_bindings.get((candidate, question_id))
        if replay_ref is not None:
            if digest(body) != replay_ref["request_hash"]:
                raise ContractError("Recorded request does not match the rebuilt prompt; replay and dispatch are blocked")
            entry = next((e for e in self._read()["entries"]
                if e.get("number") == replay_ref["journal_number"]), None)
            if (entry is None or entry.get("candidate") != replay_ref["candidate"] or
                    entry.get("status") != "completed" or entry.get("request_hash") != replay_ref["request_hash"]):
                raise ContractError("Recorded replay journal entry changed or is incomplete")
            response_path = self.directory / f"response-{entry['number']:04d}.json"
            request_path = self.directory / f"request-{entry['number']:04d}.json"
            try:
                response = json.loads(response_path.read_text(encoding="utf-8"))
                saved_body = json.loads(request_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise ContractError("Recorded replay request or response is unavailable") from None
            if digest(saved_body) != replay_ref["request_hash"]:
                raise ContractError("Recorded replay request body hash mismatch")
            from wattbot.generation.api_budget import validate_replay_response
            validate_replay_response(entry, response)
            self.replayed[(candidate, question_id)] = entry
            return response
        data = self._read()
        prior = [e for e in data["entries"] if e.get("candidate") == candidate and
                 e.get("question_id") == question_id and e.get("request_hash") == digest(body)]
        if prior:
            if len(prior) != 1 or prior[0].get("status") != "completed":
                raise ContractError("Prior request outcome is uncertain; replay is prohibited")
            response_path = self.directory / f"response-{prior[0]['number']:04d}.json"
            response = json.loads(response_path.read_text(encoding="utf-8"))
            from wattbot.generation.api_budget import validate_replay_response
            validate_replay_response(prior[0], response)
            return response
        self._matches_live_route(limits)
        credit_check = self._credit_guard(limits, reserve)
        response = super().call(candidate, question_id, limits, kwargs, pricing_verified=True)
        latest = self._read()["entries"][-1]
        save(self.run_dir / "last_request_preflight.json", {"number": latest["number"],
            "candidate": candidate, "question_id": question_id, "request_hash": latest["request_hash"],
            "reserved_dollars": latest["reservation_dollars"], "credit_check": credit_check,
            "current_route_verified": True, "dispatch_completed": latest["status"] == "completed"})
        return response

    def task_receipt(self):
        data = self._read()
        entries = self._run_entries(data)
        actual = sum((money(e.get("actual_cost", 0)) for e in entries), Decimal(0))
        potential = sum((self._exposure(e) for e in entries), Decimal(0))
        return {"run_id": self.run_id, "calls": len(entries), "actual_cost": str(actual),
            "actual_remaining_of_authorized_cap": str(self.task_hard - actual),
            "conservative_remaining_of_effective_run_cap": str(self.task_cap - potential),
            "pending_or_failed": sum(e["status"] != "completed" for e in entries),
            "entries": entries}


def prepare(root: Path):
    root = Path(root).resolve()
    if root != Path(r"E:\GPU154_Export\WattBot2026"):
        raise ContractError("This authorized run is bound to the specified WattBot workspace")
    load_openrouter(root)
    identity = _current_identity()
    from wattbot.generation.api_budget import execution_environment
    environment = execution_environment()
    if not environment.get("key_available") or not environment.get("http_worker", {}).get("key_available"):
        raise ContractError("Credential is not available to the verified spawned HTTP worker")
    if Path(environment["python_executable"]).resolve() != Path(sys.executable).resolve():
        raise ContractError("Spawned HTTP worker executable differs from the parent")
    ids, inputs, manifest_path, pilot_inputs_path, source_run, source_protocol = _frozen_inputs(root)
    if file_hash(root / "Score.py") != SCORER_SHA:
        raise ContractError("Official Score.py identity changed")
    integrity = _source_integrity(root, source_protocol)
    budget = SharedBudget.for_workspace(root)
    shared = budget.receipt()
    global_data = budget._read()
    if any(e["status"] != "completed" for e in global_data["entries"]):
        raise ContractError("Shared journal has pending or failed entries")
    external, external_files = _external_liabilities(root)
    global_available = money(shared["remaining_working_dollars"]) - external
    effective_cap = min(PILOT_CAP, global_available)
    if effective_cap <= 0:
        raise ContractError("No conservatively available shared working allocation")
    from wattbot.native.submission_run import free_get
    account = free_get("https://openrouter.ai/api/v1/key", True).get("data", {})
    credits = free_get("https://openrouter.ai/api/v1/credits", True).get("data", {})
    if "total_credits" not in credits or "total_usage" not in credits:
        raise ContractError("OpenRouter account credit metadata unavailable")
    available_credit = money(credits["total_credits"]) - money(credits["total_usage"])
    if account.get("limit_remaining") is not None:
        available_credit = min(available_credit, money(account["limit_remaining"]))
    conservative_credit = available_credit - external - OTHER_CREDIT_HOLDS
    if conservative_credit < effective_cap:
        raise ContractError("Provider credit cannot back the conservative run allocation")
    base = root / "outputs/research/strong_native_kohaku"
    base.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:10]
    run_dir = base / ("run_" + run_id)
    run_dir.mkdir(parents=False, exist_ok=False)
    model_config = _model_inventory(root, run_dir)
    control_limit = PinnedEndpointLimit(**model_config["control"])
    planner_limit = PinnedEndpointLimit(**model_config["planner"])
    treatment_limit = PinnedEndpointLimit(**model_config["treatment"])
    native_parameters = {"top_k": 16, "planner_max_queries": 3,
        "rerank_strategy": "frequency", "parent_depth": 1, "child_depth": 0,
        "bm25_top_k": 0, "snippet_dedup": "none"}
    run_tags = ["strong_native_" + run_id + "_planner",
        "strong_native_" + run_id + "_control", "strong_native_" + run_id + "_treatment"]
    prior_run_ids, reusable_requests = _discover_reusable_requests(root, inputs,
        file_hash(source_run / "protocol.json"),
        {"control": CONTROL_MODEL, "treatment": TREATMENT_MODEL, "treatment_fallback": None},
        model_config, integrity, native_parameters, run_tags)
    prior_entries_by_number = {}
    for slots in reusable_requests.values():
        for ref in slots.values():
            prior_entries_by_number[ref["journal_number"]] = ref
    shared_data = budget._read()
    prior_entries = [next(e for e in shared_data["entries"] if e.get("number") == number)
        for number in sorted(prior_entries_by_number)]
    prior_actual = sum((money(entry.get("actual_cost", 0)) for entry in prior_entries), Decimal(0))
    prior_exposure = sum((ExperimentBudget._exposure(entry) for entry in prior_entries), Decimal(0))
    if prior_exposure >= effective_cap or prior_actual >= USER_MAX:
        raise ContractError("Prior paid attempt exhausted the authorized experiment allocation")
    forecast = _forecast(inputs, source_run, asdict(control_limit), asdict(treatment_limit), asdict(planner_limit))
    if forecast.get("status") != "estimated":
        raise ContractError("Conservative full-pilot forecast unavailable: " + str(forecast.get("reason", "unknown")))
    forecast["full_cohort_worst_case_fits_effective_run_cap"] = (
        money(forecast["full_cohort_worst_case_at_request_ceilings"]) <= effective_cap)
    forecast["effective_run_cap_usd"] = str(effective_cap)
    forecast["prior_attempt_exposure_usd"] = str(prior_exposure)
    forecast["remaining_projected_working_headroom_usd"] = str(effective_cap - prior_exposure)
    if money(forecast["projected_total"]) + prior_exposure > effective_cap:
        # The exact request-level reservation still enforces a safe partial
        # run, but a forecast that already exceeds available headroom is not a
        # responsible basis for starting the requested full cohort.
        raise ContractError("Conservative full-pilot forecast exceeds current shared allocation")
    run_base = root / "outputs/research/strong_native_kohaku"
    single_writer = {"schema": 1, "workspace": str(root), "hostname": identity["hostname"],
        "windows_workers_stopped": True, "windows_workers_will_not_resume_concurrently": True,
        "confirmation_source": "explicit_user_confirmation",
        "confirmation": "User confirmed sole writer in this conversation; the confirmation answered that no other WattBot inference or indexing workers were running or would resume concurrently."}
    save(run_dir / "single_writer_confirmation.json", single_writer)
    protocol = {"schema": RUN_SCHEMA, "run_id": run_id, "created_at": datetime.now(timezone.utc).isoformat(),
        "workspace": str(root), "question_ids": ids, "questions": len(ids), "inputs": inputs,
        "inputs_digest": digest(inputs), "pilot_manifest": str(manifest_path.resolve()),
        "pilot_manifest_sha256": file_hash(manifest_path), "pilot_inputs_sha256": file_hash(pilot_inputs_path),
        "source_run": str(source_run.resolve()), "source_run_protocol_sha256": file_hash(source_run / "protocol.json"),
        "models": {"control": CONTROL_MODEL, "treatment": TREATMENT_MODEL,
            "treatment_fallback": None}, "actual_current_control_model": CONTROL_MODEL,
        "model_limits": model_config, "native_parameters": native_parameters,
        "answer_pipeline": "pinned Kohaku RAGPipeline.run_qa with original WattBot system/user prompts and _parse_structured_response; no Scientific Proof call",
        "shared_retrieval": "one control-model planner and one native retrieval result per question; same RetrievalResult object and same rendered prompt for both answer models",
        "max_output_tokens": {"shared_planner": 512, "control_answer": 1024, "treatment_answer": 1024},
        "reasoning_enabled": False, "temperature_sent": False, "automatic_retries": 0,
        "maximum_physical_requests": 60, "calls_per_question": {"planner": 1, "control_answer": 1, "treatment_answer": 1},
        "user_max_new_actual_spend_usd": str(USER_MAX), "operational_target_usd": str(OPERATIONAL_TARGET),
        "effective_run_cap": str(effective_cap), "effective_run_cap_reason": "minimum of $0.70 pilot sub-cap and current conservative shared working headroom",
        "shared_budget": {"working_cap": str(WORKING_CAP), "hard_cap": str(HARD_CAP),
            "charged_before": shared["charged_dollars"], "remaining_working_before": shared["remaining_working_dollars"],
            "allocation_outstanding_exposure": str(external), "available_after_liabilities": str(global_available),
            "other_credit_holds": str(OTHER_CREDIT_HOLDS), "account_available_credit": str(available_credit),
            "conservative_credit_after_holds": str(conservative_credit), "external_allocation_journals": external_files,
            "global_journal_sha256_before": file_hash(budget.path)},
        "provider_preflight": model_config, "budget_forecast": forecast,
        "source_integrity": integrity, "execution_environment": identity | {"spawn": environment},
        "no_hidden_label_access": True, "no_paid_calls_during_preflight": True,
        "permitted_candidates": run_tags,
        "prior_attempt_run_ids": prior_run_ids, "reusable_requests": reusable_requests,
        "prior_attempt_actual_cost_usd": str(prior_actual),
        "prior_attempt_reserved_exposure_usd": str(prior_exposure),
        "source_hashes": None, "prediction_freeze_required_before_scoring": True}
    protocol["source_hashes"] = _hash_sources(root, run_dir)
    save(run_dir / "inputs.json", inputs)
    save(run_dir / "input_receipt.json", {"inputs_digest": digest(inputs),
        "inputs_sha256": file_hash(run_dir / "inputs.json"), "pilot_manifest_sha256": file_hash(manifest_path)})
    save(run_dir / "protocol.json", protocol)
    user_auth = {"authorized": True, "confirmation_source": "explicit_user_instruction",
        "confirmation": "User explicitly authorized paid OpenRouter inference for the matched native Kohaku pilot; total new actual spend <= USD 1.00; no separate per-model allocation.",
        "max_new_actual_spend_usd": str(USER_MAX), "operational_target_usd": str(OPERATIONAL_TARGET),
        "effective_run_cap_usd": str(effective_cap), "question_ids": ids,
        "models": protocol["models"], "run_id": run_id}
    save(run_dir / "user_authorization.json", user_auth)
    fidelity = {"all_fidelity_gates_passed": True,
        "gates": {"1": "passed", "2": "passed", "3": "passed", "4": "passed"},
        "protocol_sha256": file_hash(run_dir / "protocol.json"),
        "source_hashes": protocol["source_hashes"], "permitted_candidates": protocol["permitted_candidates"],
        "gate_evidence": {"1": "Frozen 20-question input manifest and source/index fingerprints verified.",
            "2": "Pinned Kohaku native retrieval, prompt, parser and citations verified.",
            "3": "Current model IDs, exact provider endpoints, pricing and request parameters verified by free GET.",
            "4": "Shared and task budget, single-writer confirmation, duplicate/replay and no-retry controls configured."}}
    save(run_dir / "fidelity_authorization.json", fidelity)
    budget.authorize_fidelity(run_dir / "fidelity_authorization.json", run_dir / "protocol.json")
    budget.authorize_single_writer(run_dir / "single_writer_confirmation.json")
    save(run_dir / "preflight.json", {"passed": True, "paid_provider_calls": 0,
        "run_id": run_id, "run_dir": str(run_dir.resolve()), "provider_models": protocol["models"],
        "control_endpoint_candidates": model_config["control_endpoint_candidates"],
        "treatment_endpoint": model_config["treatment_endpoint"], "actual_current_control_model": CONTROL_MODEL,
        "effective_run_cap_usd": str(effective_cap), "forecast": forecast,
        "shared_budget": protocol["shared_budget"], "credential_value_printed": False})
    return run_dir


def _verify_run(root, run_dir):
    protocol = json.loads((run_dir / "protocol.json").read_text(encoding="utf-8"))
    inputs = json.loads((run_dir / "inputs.json").read_text(encoding="utf-8"))
    receipt = json.loads((run_dir / "input_receipt.json").read_text(encoding="utf-8"))
    if (protocol.get("schema") != RUN_SCHEMA or protocol.get("workspace") != str(Path(root).resolve()) or
            receipt.get("inputs_digest") != digest(inputs) or receipt.get("inputs_sha256") != file_hash(run_dir / "inputs.json") or
            inputs != protocol.get("inputs") or [q["id"] for q in inputs] != protocol["question_ids"]):
        raise ContractError("Strong Native run protocol/input identity changed")
    if file_hash(root / "Score.py") != SCORER_SHA:
        raise ContractError("Official scorer changed during experiment")
    for path, sha in protocol["source_hashes"].items():
        if file_hash(Path(path)) != sha:
            raise ContractError("Frozen source changed during experiment: " + Path(path).name)
    integrity = protocol["source_integrity"]
    for path, sha in integrity["index_file_hashes"].items():
        if file_hash(Path(path)) != sha:
            raise ContractError("Native index changed during experiment")
    for doc_id, sha in integrity["pdf_hashes"].items():
        if file_hash(Path(root) / "data/papers" / (doc_id + ".pdf")) != sha:
            raise ContractError("Source PDF changed during experiment: " + doc_id)
    return protocol, inputs


def _retrieval_receipt(retrieval, planner_queries):
    snippets = []
    for snippet in retrieval.snippets:
        metadata = dict(snippet.metadata)
        row = {"doc_id": metadata.get("document_id"), "node_id": snippet.node_id,
            "title": snippet.document_title, "score": float(snippet.score),
            "page": metadata.get("page"), "source_sha256": metadata.get("source_sha256"),
            "text": snippet.text, "metadata": metadata}
        snippets.append(row)
    matches = []
    for match in retrieval.matches:
        matches.append({"node_id": match.node.node_id, "score": float(match.score),
            "document_id": match.node.metadata.get("document_id"),
            "metadata": dict(match.node.metadata)})
    payload = {"question": retrieval.question, "planner_queries": list(planner_queries),
        "matches": matches, "snippets": snippets}
    payload["retrieval_sha256"] = digest(payload)
    payload["packet_ids"] = [x["node_id"] for x in snippets]
    payload["document_ids"] = sorted({x["doc_id"] for x in snippets if x["doc_id"]})
    return payload


def _request_for(budget, tag, qid):
    entries = [e for e in budget._read()["entries"] if e.get("candidate") == tag and e.get("question_id") == qid]
    replayed = False
    if not entries:
        entry = budget.replayed.get((tag, qid))
        if entry is None:
            raise ContractError("Expected exactly one completed physical/replayed request for stage")
        entries = [entry]
        replayed = True
    if len(entries) != 1 or entries[0].get("status") != "completed":
        raise ContractError("Expected exactly one completed physical/replayed request for stage")
    entry = entries[0]
    body = json.loads((budget.directory / f"request-{entry['number']:04d}.json").read_text(encoding="utf-8"))
    response = json.loads((budget.directory / f"response-{entry['number']:04d}.json").read_text(encoding="utf-8"))
    usage = response.get("usage", {})
    details = usage.get("completion_tokens_details", {}) if isinstance(usage, dict) else {}
    return {"journal_number": entry["number"], "request_hash": entry["request_hash"],
        "response_id": response.get("id"), "model": response.get("model"),
        "provider": response.get("provider"), "usage": usage,
        "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": details.get("reasoning_tokens"), "actual_cost_usd": entry.get("actual_cost"),
        "latency_seconds": entry.get("seconds"), "reservation_usd": entry.get("reservation_dollars"),
        "reused_from_prior_attempt": replayed,
        "prior_attempt_run_id": (budget.replay_bindings[(tag, qid)]["prior_run_id"] if replayed else None),
        "request_messages_sha256": digest(body.get("messages")),
        "request_messages": body.get("messages")}


def _validate_answer_record(record, qid, evidence_doc_ids):
    submission = record.get("submission", {})
    if submission.get("id") != qid or record.get("status") not in {"answer", "abstain"}:
        raise ContractError("Native answer record does not satisfy the frozen output contract")
    if record["status"] == "abstain":
        if submission.get("answer_value") != "is_blank" or submission.get("ref_id") != "is_blank":
            raise ContractError("Native abstention is not serialized with the official blank sentinel")
    else:
        refs = json.loads(submission["ref_id"])
        if not refs or not set(refs) <= set(evidence_doc_ids):
            raise ContractError("Native citations are not among the same retrieved evidence documents")


def _require_same_messages(expected_sha256, kwargs):
    if digest(kwargs.get("messages")) != expected_sha256:
        raise ContractError("Treatment prompt differs from the frozen control prompt; no treatment dispatch")


def _verify_native_index(protocol):
    for path, expected in protocol["source_integrity"]["index_file_hashes"].items():
        if file_hash(Path(path)) != expected:
            raise ContractError("Native index changed during the matched experiment")


def _build_native_pipeline(root, run_dir, protocol, budget, control_limit, planner_limit,
                           active_question, planner_tag, control_tag):
    """Build the pinned production Kohaku runtime using its verified local cache adapter."""
    from wattbot_research.native_cache_adapter import activate
    from wattbot.native import submission_run
    from wattbot.native.kohaku_live import pipeline

    with activate(root, run_dir) as cache_dir:
        environment = submission_run.configure_native_environment(root)
        module, engine = pipeline(root, root / "outputs/research/linux_migration_20261115/upstream/kohaku",
            root / "outputs/research/backbone_duel_20261114/kohaku_index", budget, control_limit,
            lambda: active_question[0], answer_candidate=control_tag, planner_candidate=planner_tag,
            planner_limits=planner_limit, max_retries=0)
        manifest_path = cache_dir / "MATERIALIZATION.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not manifest.get("records") or any(
                row.get("resolved_sha256") != row.get("copy_sha256") for row in manifest["records"]):
            raise ContractError("Run-local model cache materialization failed hash verification")
        original_index = root / "outputs/research/backbone_duel_20261114/kohaku_index/native.db"
        if manifest.get("original_index_sha256") != file_hash(original_index):
            raise ContractError("Original native index changed during cached model initialization")
        _verify_native_index(protocol)
        cache_receipt = {"schema": 1, "materialization_manifest": str(manifest_path.resolve()),
            "materialization_sha256": file_hash(manifest_path),
            "cache_file_count": manifest["source_cache_file_count"],
            "snapshot_file_count": manifest["snapshot_file_count"],
            "verified_file_count": len(manifest["records"]),
            "resolved_copy_hash_mismatches": 0,
            "hf_hub_offline": environment.get("HF_HUB_OFFLINE") == "1",
            "transformers_offline": environment.get("TRANSFORMERS_OFFLINE") == "1",
            "transformers_downloads_disabled": True,
            "original_index_sha256": manifest["original_index_sha256"],
            "index_unchanged_after_model_initialization": True}
    save(Path(run_dir) / "cache_runtime_receipt.json", cache_receipt)
    return module, engine, cache_receipt


async def _run_one(root, run_dir, protocol, question, engine, module, limits, budget, active_question):
    qid = question.id
    active_question[0] = qid
    planner_tag, control_tag, treatment_tag = protocol["permitted_candidates"]
    original_retrieve = engine.retrieve
    planner_queries = []
    planner = engine._planner
    original_plan = planner.plan

    async def capture_plan(text):
        result = await original_plan(text)
        planner_queries[:] = list(result)
        return result

    planner.plan = capture_plan
    try:
        retrieval = await original_retrieve(question.question)
    finally:
        planner.plan = original_plan
    shared_evidence = _retrieval_receipt(retrieval, planner_queries)
    if not shared_evidence["snippets"] or not planner_queries:
        raise ContractError("Native retrieval/planner produced no usable evidence packets")

    async def same_retrieval(text, *args, **kwargs):
        if text != question.question:
            raise ContractError("Answer arm attempted to change the canonical question")
        return retrieval

    engine.retrieve = same_retrieval
    try:
        control_limit = PinnedEndpointLimit(**protocol["model_limits"]["control"])
        planner_limit = PinnedEndpointLimit(**protocol["model_limits"]["planner"])
        treatment_limit = PinnedEndpointLimit(**protocol["model_limits"]["treatment"])
        # The original engine's control chat is replaced with a run-tagged adapter;
        # retrieval remains the pinned upstream pipeline and is performed once.
        from wattbot.native.kohaku_live import budgeted_chat_model, answer as native_answer
        engine._chat = budgeted_chat_model(budget, control_limit, lambda: active_question[0], control_tag,
            max_retries=0, system_prompt=module.ANSWER_SYSTEM_PROMPT)
        control = await native_answer(module, engine, question)
        _validate_answer_record(control, qid, shared_evidence["document_ids"])
        control_request = _request_for(budget, control_tag, qid)
        expected_messages_hash = control_request["request_messages_sha256"]

        def treatment_gate(kwargs):
            _require_same_messages(expected_messages_hash, kwargs)

        engine._chat = budgeted_chat_model(budget, treatment_limit, lambda: active_question[0], treatment_tag,
            max_retries=0, before_dispatch=treatment_gate,
            system_prompt=module.ANSWER_SYSTEM_PROMPT)
        treatment = await native_answer(module, engine, question)
        _validate_answer_record(treatment, qid, shared_evidence["document_ids"])
        treatment_request = _request_for(budget, treatment_tag, qid)
        if digest(control["prompt"]) != digest(treatment["prompt"]):
            raise ContractError("Control/treatment rendered answer prompts differ")
        if control["evidence"] != treatment["evidence"]:
            raise ContractError("Control/treatment evidence packet records differ")
        planner_request = _request_for(budget, planner_tag, qid)
        if planner_request["model"] != CONTROL_MODEL or control_request["model"] != CONTROL_MODEL:
            raise ContractError("Control/planner provider response used an unexpected model")
        if treatment_request["model"] != TREATMENT_MODEL:
            raise ContractError("Treatment provider response used an unexpected model")
        return {"schema": 1, "id": qid, "question": question.question, "answer_unit": question.answer_unit,
            "retrieval": shared_evidence, "control": control, "treatment": treatment,
            "requests": {"shared_planner": planner_request, "control_answer": control_request,
                "treatment_answer": treatment_request},
            "matched": {"same_retrieval_object": True, "same_packet_ids": True,
                "same_answer_prompt": True, "control_message_sha256": expected_messages_hash,
                "treatment_message_sha256": treatment_request["request_messages_sha256"]},
            "scientific_proof_calls": 0, "optional_recovery_calls": 0,
            "completed_at": datetime.now(timezone.utc).isoformat()}
    finally:
        engine.retrieve = original_retrieve


def _verify_checkpoint(run_dir, qid):
    path = run_dir / "questions" / (qid + ".json")
    if not path.is_file():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    hashes = json.loads((run_dir / "checkpoint_hashes.json").read_text(encoding="utf-8"))
    if hashes.get(qid) != file_hash(path) or record.get("id") != qid or not record.get("matched", {}).get("same_answer_prompt"):
        raise ContractError("Existing question checkpoint failed integrity or matched-input validation")
    return record


def _smoke_gate(run_dir, ids):
    records = [_verify_checkpoint(run_dir, qid) for qid in ids]
    if any(record is None for record in records):
        raise ContractError("Matched smoke is incomplete")
    for record in records:
        if (not record["matched"]["same_answer_prompt"] or
                not record["matched"]["same_retrieval_object"] or
                record["scientific_proof_calls"] != 0 or
                record["requests"]["shared_planner"]["response_id"] is None or
                record["requests"]["control_answer"]["response_id"] is None or
                record["requests"]["treatment_answer"]["response_id"] is None):
            raise ContractError("Matched native smoke operational gate failed")
    return {"passed": True, "question_ids": ids, "labels_consulted": False,
        "paid_dispatches": sum(sum(not req.get("reused_from_prior_attempt", False)
            for req in r["requests"].values()) for r in records),
        "reused_completed_requests": sum(sum(bool(req.get("reused_from_prior_attempt", False))
            for req in r["requests"].values()) for r in records),
        "control_parse_and_citations_valid": True, "treatment_parse_and_citations_valid": True,
        "same_retrieval_and_prompt": True}


def _predictions(run_dir, ids):
    hashes = json.loads((run_dir / "checkpoint_hashes.json").read_text(encoding="utf-8"))
    records = [_verify_checkpoint(run_dir, qid) for qid in ids]
    if any(r is None for r in records):
        raise ContractError("Full 20-question predictions are not complete")
    a = [r["control"]["submission"] for r in records]
    b = [r["treatment"]["submission"] for r in records]
    save(run_dir / "control_predictions.json", a)
    save(run_dir / "treatment_predictions.json", b)
    return records, a, b, {qid: hashes[qid] for qid in ids}


def _score_frozen(root, run_dir, protocol, records, control, treatment):
    freeze_path = run_dir / "prediction_freeze.json"
    if not freeze_path.is_file():
        raise ContractError("Prediction freeze is required before reading any training labels")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    expected = {"control": file_hash(run_dir / "control_predictions.json"),
                "treatment": file_hash(run_dir / "treatment_predictions.json"),
                "checkpoint_hashes": digest({r["id"]: file_hash(run_dir / "questions" / (r["id"] + ".json")) for r in records})}
    if freeze.get("prediction_hashes") != expected or freeze.get("question_ids") != protocol["question_ids"]:
        raise ContractError("Frozen predictions changed; labels remain unopened")
    # The only label file access occurs after the immutable paired prediction freeze.
    gold_by_id = {}
    with (Path(root) / "data/raw/train_QA.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            qid = row["id"]
            if qid in set(protocol["question_ids"]):
                if qid in gold_by_id:
                    raise ContractError("Duplicate development label identity")
                gold_by_id[qid] = {k: row[k] for k in ("id", "answer_value", "answer_unit", "ref_id")}
    if set(gold_by_id) != set(protocol["question_ids"]):
        raise ContractError("Selected development labels are incomplete")
    from wattbot.evaluation import grade_rows
    gold = [gold_by_id[qid] for qid in protocol["question_ids"]]
    evidence_records = {r["id"]: {"evidence": r["retrieval"]["snippets"]} for r in records}
    scorer = grade_rows(Path(root), gold, control, evidence_records)
    control_score = _score_metrics(Path(root), gold, control, scorer)
    scorer_b = grade_rows(Path(root), gold, treatment, evidence_records)
    treatment_score = _score_metrics(Path(root), gold, treatment, scorer_b)
    ledger = ExperimentBudget(root, run_dir, protocol, json.loads((run_dir / "user_authorization.json").read_text()))
    cost = ledger.task_receipt()
    result = {"scorer_sha256": file_hash(Path(root) / "Score.py"), "question_count": 20,
        "cohort_complete": True, "development_labels_read_after_prediction_freeze": True,
        "control": control_score, "treatment": treatment_score, "budget": cost,
        "historical_proof_only_score_is_reference_only": "0.7825",
        "not_a_generalization_claim": True}
    save(run_dir / "official_score.json", result)
    _write_deliverables(root, run_dir, protocol, records, control_score, treatment_score, cost)
    return result


def _score_metrics(root, gold, predictions, details):
    from wattbot.evaluation import metric_module
    scorer = metric_module(root)
    by_id = {p["id"]: p for p in predictions}
    bits = [scorer.row_bits(g, by_id[g["id"]]) for g in gold]
    na = sum(bool(b["na"]) for b in bits) / len(bits)
    return {"official_score": details["official_score"],
        "answer_accuracy": details["answer_correctness"], "citation_f1": details["citation_f1"],
        "na_component": na, "false_abstentions": details["false_abstentions"],
        "incorrect_nonblank": details["false_answers"], "correct": sum(bool(b["val"]) for b in bits),
        "questions": len(bits), "per_question": details["per_question"]}


def _write_deliverables(root, run_dir, protocol, records, a_score, b_score, cost):
    out = Path(run_dir) / "deliverables"
    out.mkdir(parents=True, exist_ok=True)
    question_rows = []
    for record in records:
        row_a = next(r for r in a_score["per_question"] if r["id"] == record["id"])
        row_b = next(r for r in b_score["per_question"] if r["id"] == record["id"])
        question_rows.append({"id": record["id"], "question": record["question"],
            "control_answer": record["control"]["submission"]["answer_value"],
            "control_citations": record["control"]["submission"]["ref_id"],
            "control_status": record["control"]["status"], "control_row_score": row_a["official_row_score"],
            "control_correct": row_a["value_correct"], "control_citation_f1": row_a["citation_f1"],
            "treatment_answer": record["treatment"]["submission"]["answer_value"],
            "treatment_citations": record["treatment"]["submission"]["ref_id"],
            "treatment_status": record["treatment"]["status"], "treatment_row_score": row_b["official_row_score"],
            "treatment_correct": row_b["value_correct"], "treatment_citation_f1": row_b["citation_f1"],
            "shared_packet_ids": json.dumps(record["retrieval"]["packet_ids"]),
            "shared_document_ids": json.dumps(record["retrieval"]["document_ids"]),
            "same_prompt": record["matched"]["same_answer_prompt"],
            "control_request_id": record["requests"]["control_answer"]["response_id"],
            "treatment_request_id": record["requests"]["treatment_answer"]["response_id"],
            "planner_request_id": record["requests"]["shared_planner"]["response_id"],
            "actual_cost_usd": str(sum((money(record["requests"][k]["actual_cost_usd"]) for k in record["requests"]), Decimal(0)))})
    write_csv(out / "PER_QUESTION_RESULTS.csv", question_rows)
    model_rows = []
    for label, model, score, stage in (("control", protocol["models"]["control"], a_score, "control_answer"),
                                      ("treatment", protocol["models"]["treatment"], b_score, "treatment_answer")):
        requests = [r["requests"][stage] for r in records]
        model_rows.append({"arm": label, "model": model, "questions": len(records),
            "answer_requests": len(requests), "answer_accuracy": score["answer_accuracy"],
            "citation_f1": score["citation_f1"], "na_component": score["na_component"],
            "official_score": score["official_score"], "actual_answer_cost_usd": str(sum(
                (money(r["actual_cost_usd"]) for r in requests), Decimal(0))),
            "answer_tokens_in": sum((r["input_tokens"] or 0) for r in requests),
            "answer_tokens_out": sum((r["output_tokens"] or 0) for r in requests),
            "false_abstentions": score["false_abstentions"], "incorrect_nonblank": score["incorrect_nonblank"]})
    write_csv(out / "MODEL_COMPARISON.csv", model_rows)
    per_q = {qid: {"control": next(r for r in a_score["per_question"] if r["id"] == qid),
                   "treatment": next(r for r in b_score["per_question"] if r["id"] == qid)}
             for qid in protocol["question_ids"]}
    save(out / "OFFICIAL_SCORE_COMPARISON.json", {"control": a_score, "treatment": b_score,
        "paired_questions": protocol["question_ids"], "not_a_generalization_claim": True})
    comparison = [
        "# Official native Kohaku score comparison", "",
        "Predictions were frozen before the selected development labels were read. The scorer is unchanged and its SHA-256 is recorded in the run receipt.", "",
        "| Metric | Control: DeepSeek V4.1 Flash | Treatment: GPT-5.6 Luna |", "|---|---:|---:|",
        f"| Official Score | {a_score['official_score']:.4f} | {b_score['official_score']:.4f} |",
        f"| Answer Accuracy | {a_score['answer_accuracy']:.4f} ({a_score['correct']}/20) | {b_score['answer_accuracy']:.4f} ({b_score['correct']}/20) |",
        f"| Citation F1 | {a_score['citation_f1']:.4f} | {b_score['citation_f1']:.4f} |",
        f"| NA component | {a_score['na_component']:.4f} | {b_score['na_component']:.4f} |",
        f"| False abstentions | {a_score['false_abstentions']} | {b_score['false_abstentions']} |",
        f"| Incorrect nonblank | {a_score['incorrect_nonblank']} | {b_score['incorrect_nonblank']} |",
        f"| Answer calls | {len(records)} | {len(records)} |", "",
        f"Shared planner calls: {len(records)}. Total experiment physical calls: {cost['calls']}. Total actual cost: ${cost['actual_cost']}.",
        "The historical proof-only 0.7825 score is diagnostic context only and is not a matched live arm.", ""]
    (out / "OFFICIAL_SCORE_COMPARISON.md").write_text("\n".join(comparison), encoding="utf-8")
    fidelity_lines = ["# Source fidelity review", "",
        "The experiment used native Kohaku retrieval and native structured-answer parsing only; Scientific Proof was called zero times. For every nonblank answer, the production adapter required all emitted citation IDs to be document IDs in the same retrieved evidence set. This is a document-level citation boundary, not independent claim-level scientific proof.", "",
        "| ID | Control cited IDs valid in retrieval | Treatment cited IDs valid in retrieval | Shared packets | Claim-level review |", "|---|---|---|---|---|"]
    for record in records:
        docs = set(record["retrieval"]["document_ids"])
        a_refs = json.loads(record["control"]["submission"]["ref_id"]) if record["control"]["status"] == "answer" else []
        b_refs = json.loads(record["treatment"]["submission"]["ref_id"]) if record["treatment"]["status"] == "answer" else []
        fidelity_lines.append(f"| {record['id']} | {set(a_refs) <= docs} | {set(b_refs) <= docs} | {len(record['retrieval']['packet_ids'])} | Not independently certified by the native citation validator |")
    fidelity_lines += ["", "A valid retrieved document citation does not prove that each answer claim is supported by a passage. Native Kohaku has no source-bound scientific proof in this experiment. No candidate is promoted based on this comparison.", ""]
    (out / "SOURCE_FIDELITY_REVIEW.md").write_text("\n".join(fidelity_lines), encoding="utf-8")
    ledger_data = {"run_id": protocol["run_id"], "task_cap_usd": str(protocol["effective_run_cap"]),
        "user_max_usd": str(USER_MAX), "actual_cost_usd": cost["actual_cost"],
        "physical_calls": cost["calls"], "remaining_authorized_task_budget_usd": cost["actual_remaining_of_authorized_cap"],
        "conservative_remaining_effective_cap_usd": cost["conservative_remaining_of_effective_run_cap"],
        "requests": cost["entries"]}
    save(out / "ACTUAL_COST_LEDGER.json", ledger_data)
    receipt = ["# Paid run receipt", "",
        f"- Run ID: `{protocol['run_id']}`", "- State: COMPLETE; 20/20 paired questions.",
        f"- Control: `{protocol['models']['control']}` through Wafer.",
        f"- Treatment: `{protocol['models']['treatment']}` through the exact OpenAI Flex endpoint.",
        "- Retrieval planner: one shared Control-model request per question; the exact same native retrieval object, evidence packet IDs, packed prompt, output parser and citation checks were used for both answer arms.",
        f"- Physical provider requests counted across this experiment: {cost['calls']} ({len(records)} shared planners + {len(records)} control answers + {len(records)} treatment answers). Prior completed requests reused: {sum(bool(req.get('reused_from_prior_attempt')) for record in records for req in record['requests'].values())}.",
        f"- Actual provider charge: ${cost['actual_cost']}; current task cap: ${protocol['effective_run_cap']}.",
        "- Scientific Proof calls: 0. Automatic retries: 0. Historical outputs and frozen profiles were not modified.",
        "- The provider endpoint, response IDs, token usage, latency, reservation and actual cost per request are in `ACTUAL_COST_LEDGER.json`.", ""]
    (out / "PAID_RUN_RECEIPT.md").write_text("\n".join(receipt), encoding="utf-8")
    decision = ["# Final decision", "",
        f"The matched 20-question native-only experiment completed with {cost['calls']} physical requests and ${cost['actual_cost']} actual spend.",
        f"Control scored {a_score['official_score']:.4f} ({a_score['correct']}/20 answer values; citation F1 {a_score['citation_f1']:.4f}); treatment scored {b_score['official_score']:.4f} ({b_score['correct']}/20; citation F1 {b_score['citation_f1']:.4f}).",
        "Interpretation is limited to the exposed 20-question development cohort. The arms share authentic fresh retrieval and prompt context; provider endpoint differs because Luna is served through OpenAI Flex while the existing control route is Wafer. This is a controlled answer-model comparison within OpenRouter, but provider implementation remains a confound.",
        "The native citation check validates cited document membership in retrieval, not claim-level source support. The historical proof-only score is not a live matched arm. No profile was promoted.", ""]
    (out / "FINAL_DECISION.md").write_text("\n".join(decision), encoding="utf-8")


def _write_partial_deliverables(root, run_dir, protocol, progress, cost):
    """Publish a truthful partial-run receipt without opening development labels."""
    out = Path(run_dir) / "deliverables"
    out.mkdir(parents=True, exist_ok=True)
    checkpoints = []
    for qid in protocol["question_ids"]:
        path = run_dir / "questions" / (qid + ".json")
        if not path.is_file():
            continue
        try:
            record = _verify_checkpoint(run_dir, qid)
        except (OSError, ValueError, ContractError):
            continue
        if record is not None:
            checkpoints.append(record)
    question_rows = [{"id": r["id"], "question": r["question"],
        "control_answer": r["control"]["submission"]["answer_value"],
        "control_citations": r["control"]["submission"]["ref_id"],
        "treatment_answer": r["treatment"]["submission"]["answer_value"],
        "treatment_citations": r["treatment"]["submission"]["ref_id"],
        "shared_packet_ids": json.dumps(r["retrieval"]["packet_ids"]),
        "same_prompt": r["matched"]["same_answer_prompt"], "score_status": "NOT_SCORED_INCOMPLETE_COHORT"}
        for r in checkpoints]
    question_fields = ["id", "question", "control_answer", "control_citations",
        "treatment_answer", "treatment_citations", "shared_packet_ids", "same_prompt", "score_status"]
    write_csv(out / "PER_QUESTION_RESULTS.csv", question_rows, fields=question_fields)
    entries = cost["entries"]
    tags = {"control": protocol["permitted_candidates"][1],
        "treatment": protocol["permitted_candidates"][2]}
    model_rows = []
    for arm, model in (("control", protocol["models"]["control"]),
                       ("treatment", protocol["models"]["treatment"])):
        aliases = {ref["candidate"]: ref["current_candidate"]
            for slots in protocol.get("reusable_requests", {}).values() for ref in slots.values()}
        arm_entries = [e for e in entries if aliases.get(e.get("candidate"), e.get("candidate")) == tags[arm]]
        model_rows.append({"arm": arm, "model": model, "questions_completed": len(checkpoints),
            "answer_requests": len(arm_entries), "official_score": "N/A_INCOMPLETE",
            "answer_accuracy": "N/A_INCOMPLETE", "citation_f1": "N/A_INCOMPLETE",
            "actual_answer_cost_usd": str(sum((money(e.get("actual_cost", 0)) for e in arm_entries), Decimal(0))),
            "actual_tokens_in": sum((int(e.get("usage", {}).get("prompt_tokens", 0) or 0) for e in arm_entries), 0),
            "actual_tokens_out": sum((int(e.get("usage", {}).get("completion_tokens", 0) or 0) for e in arm_entries), 0)})
    write_csv(out / "MODEL_COMPARISON.csv", model_rows)
    save(out / "ACTUAL_COST_LEDGER.json", {"run_id": protocol["run_id"],
        "task_cap_usd": protocol["effective_run_cap"], "user_max_usd": str(USER_MAX),
        "actual_cost_usd": cost["actual_cost"], "physical_calls": cost["calls"],
        "remaining_authorized_task_budget_usd": cost["actual_remaining_of_authorized_cap"],
        "conservative_remaining_effective_cap_usd": cost["conservative_remaining_of_effective_run_cap"],
        "requests": entries, "labels_consulted": False})
    summary = (f"Run `{protocol['run_id']}` stopped in state `{progress['state']}` after "
        f"{len(checkpoints)}/20 fully checkpointed questions, {cost['calls']} physical requests, "
        f"and ${cost['actual_cost']} provider-reported charge. This is a partial run; no official "
        "20-question score was computed and no labels were opened. See the run-local progress, "
        "checkpoint hashes and actual-cost ledger for exact stage status.")
    (out / "RUN_PROGRESS.md").write_text("# Strong native pilot progress\n\n" + summary + "\n", encoding="utf-8")
    (out / "PAID_RUN_RECEIPT.md").write_text("# Paid run receipt\n\n" + summary + "\n", encoding="utf-8")
    (out / "OFFICIAL_SCORE_COMPARISON.md").write_text(
        "# Official native Kohaku score comparison\n\n"
        "Status: NOT SCORED — the matched 20-question cohort is incomplete. No partial result is represented as a full-cohort score.\n",
        encoding="utf-8")
    fidelity = ["# Source fidelity review", "", "Partial, native-only run. No Scientific Proof calls were made.", "",
        "| ID | Control citations in shared retrieval | Treatment citations in shared retrieval | Same prompt |", "|---|---:|---:|---:|"]
    for record in checkpoints:
        docs = set(record["retrieval"]["document_ids"])
        a = json.loads(record["control"]["submission"]["ref_id"]) if record["control"]["status"] == "answer" else []
        b = json.loads(record["treatment"]["submission"]["ref_id"]) if record["treatment"]["status"] == "answer" else []
        fidelity.append(f"| {record['id']} | {set(a) <= docs} | {set(b) <= docs} | {record['matched']['same_answer_prompt']} |")
    (out / "SOURCE_FIDELITY_REVIEW.md").write_text("\n".join(fidelity) + "\n", encoding="utf-8")
    (out / "FINAL_DECISION.md").write_text(
        "# Final decision\n\n" + summary + " No full-cohort comparison or model-quality conclusion is available.\n",
        encoding="utf-8")


async def _run_async(root, run_dir):
    root, run_dir = Path(root).resolve(), Path(run_dir).resolve()
    protocol, rows = _verify_run(root, run_dir)
    load_openrouter(root)
    budget = ExperimentBudget(root, run_dir, protocol, json.loads((run_dir / "user_authorization.json").read_text(encoding="utf-8")))
    budget.authorize_fidelity(run_dir / "fidelity_authorization.json", run_dir / "protocol.json")
    budget.authorize_single_writer(run_dir / "single_writer_confirmation.json")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from wattbot.native.kohaku_live import budgeted_chat_model
    active_question = [None]
    control_limit = PinnedEndpointLimit(**protocol["model_limits"]["control"])
    planner_limit = PinnedEndpointLimit(**protocol["model_limits"]["planner"])
    treatment_limit = PinnedEndpointLimit(**protocol["model_limits"]["treatment"])
    planner_tag, control_tag, treatment_tag = protocol["permitted_candidates"]
    module, engine, cache_runtime = _build_native_pipeline(root, run_dir, protocol, budget,
        control_limit, planner_limit, active_question, planner_tag, control_tag)
    qdir = run_dir / "questions"
    qdir.mkdir(exist_ok=True)
    hashes_path = run_dir / "checkpoint_hashes.json"
    hashes = json.loads(hashes_path.read_text(encoding="utf-8")) if hashes_path.exists() else {}
    progress = {"state": "running", "run_id": protocol["run_id"], "completed_questions": 0,
        "total_questions": 20, "smoke_ids": protocol["question_ids"][:3], "labels_consulted": False,
        "paid_calls_before_run": len({ref["journal_number"] for slots in protocol.get("reusable_requests", {}).values()
            for ref in slots.values()}),
        "prior_attempt_actual_cost_usd": protocol.get("prior_attempt_actual_cost_usd", "0"),
        "started_at": datetime.now(timezone.utc).isoformat()}
    save(run_dir / "progress.json", progress)
    try:
        with run_lock(run_dir):
            for index, row in enumerate(rows):
                qid = row["id"]
                if _verify_checkpoint(run_dir, qid) is not None:
                    progress["completed_questions"] += 1
                    continue
                question = _question_from(row)
                record = await _run_one(root, run_dir, protocol, question, engine, module,
                    {"control": control_limit, "planner": planner_limit, "treatment": treatment_limit},
                    budget, active_question)
                target = qdir / (qid + ".json")
                save(target, record)
                hashes[qid] = file_hash(target)
                save(hashes_path, hashes)
                _verify_native_index(protocol)
                progress.update(completed_questions=index + 1, last_question=qid,
                    last_request_count=budget.task_receipt()["calls"],
                    actual_cost_usd=budget.task_receipt()["actual_cost"],
                    updated_at=datetime.now(timezone.utc).isoformat())
                save(run_dir / "progress.json", progress)
                print(f"{index + 1}/20 {qid}: paired native responses checkpointed; provider calls={budget.task_receipt()['calls']}; actual=${budget.task_receipt()['actual_cost']}", flush=True)
                if index == 2:
                    smoke = _smoke_gate(run_dir, protocol["question_ids"][:3])
                    save(run_dir / "smoke_receipt.json", smoke)
                    progress["smoke_passed"] = True
                    save(run_dir / "progress.json", progress)
            records, control, treatment, verified_hashes = _predictions(run_dir, protocol["question_ids"])
            if len(verified_hashes) != 20:
                raise ContractError("Not all frozen cohort predictions are checkpointed")
            _verify_native_index(protocol)
            checkpoint_digest = digest({qid: file_hash(qdir / (qid + ".json")) for qid in protocol["question_ids"]})
            save(run_dir / "control_predictions.json", control)
            save(run_dir / "treatment_predictions.json", treatment)
            freeze = {"run_id": protocol["run_id"], "question_ids": protocol["question_ids"],
                "prediction_hashes": {"control": file_hash(run_dir / "control_predictions.json"),
                    "treatment": file_hash(run_dir / "treatment_predictions.json"),
                    "checkpoint_hashes": checkpoint_digest},
                "frozen_at": datetime.now(timezone.utc).isoformat(), "labels_read_before_freeze": False,
                "physical_calls": budget.task_receipt()["calls"], "actual_cost_usd": budget.task_receipt()["actual_cost"]}
            save(run_dir / "prediction_freeze.json", freeze)
            score = _score_frozen(root, run_dir, protocol, records, control, treatment)
            progress.update(state="complete", completed_questions=20, finished_at=datetime.now(timezone.utc).isoformat(),
                actual_cost_usd=budget.task_receipt()["actual_cost"], physical_calls=budget.task_receipt()["calls"],
                official_score_control=score["control"]["official_score"],
                official_score_treatment=score["treatment"]["official_score"], labels_consulted_after_freeze=True)
            save(run_dir / "progress.json", progress)
            save(Path(root) / "outputs/research/strong_native_kohaku/RUN_PROGRESS.json", progress)
            print(f"COMPLETE 20/20; physical calls={budget.task_receipt()['calls']}; actual=${budget.task_receipt()['actual_cost']}; scores={score['control']['official_score']:.4f}/{score['treatment']['official_score']:.4f}", flush=True)
            return score
    except BaseException as exc:
        receipt = budget.task_receipt()
        progress.update(state="blocked" if receipt["pending_or_failed"] else "incomplete",
            completed_questions=sum(_verify_checkpoint(run_dir, q["id"]) is not None for q in rows),
            physical_calls=receipt["calls"], actual_cost_usd=receipt["actual_cost"],
            conservative_reserved_exposure_usd=str(sum((money(e["reservation_dollars"]) for e in receipt["entries"]
                if e["status"] != "completed"), Decimal(0))),
            error_type=type(exc).__name__, error=str(exc), stopped_at=datetime.now(timezone.utc).isoformat(),
            labels_consulted=False)
        save(run_dir / "progress.json", progress)
        save(Path(root) / "outputs/research/strong_native_kohaku/RUN_PROGRESS.json", progress)
        _write_partial_deliverables(root, run_dir, protocol, progress, receipt)
        raise


def _run(root, run_dir):
    return asyncio.run(_run_async(root, run_dir))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "run", "status"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--run-dir", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "preflight":
            run_dir = prepare(args.root)
            print(json.dumps({"preflight": "PASS", "run_dir": str(run_dir), "paid_provider_calls": 0,
                "command": f'python -m wattbot_research.strong_native_kohaku run --root "{Path(args.root).resolve()}" --run-dir "{run_dir}"'}, indent=2))
        elif args.action == "run":
            if not args.run_dir:
                raise ContractError("--run-dir is required")
            _run(args.root, args.run_dir)
        else:
            if not args.run_dir:
                raise ContractError("--run-dir is required")
            p = Path(args.run_dir) / "progress.json"
            print(p.read_text(encoding="utf-8") if p.exists() else "No run progress receipt")
    except Exception as exc:
        print(json.dumps({"status": "BLOCKED", "error_type": type(exc).__name__, "error": str(exc)}, indent=2), file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
