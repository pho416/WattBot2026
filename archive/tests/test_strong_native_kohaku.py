"""Offline contracts for the bounded strong-native Kohaku experiment."""
import asyncio
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import ContractError
from wattbot_research.strong_native_kohaku import ExperimentBudget, PinnedEndpointLimit, _endpoint_matches, _question_id_value, _require_same_messages


def _limit(**changes):
    values = dict(model="openai/gpt-5.6-luna", input_per_million="0.125",
        output_per_million="0.6", context_tokens=271000, max_output_tokens=1024,
        max_request_bytes=263000, provider_order=("openai/flex",))
    values.update(changes)
    return PinnedEndpointLimit(**values)


def test_pinned_endpoint_request_has_no_fallback_and_fees_disabled():
    limit = _limit()
    body, reserve = limit.request({"model": limit.model,
        "messages": [{"role": "user", "content": "same evidence"}]})
    assert body["provider"]["allow_fallbacks"] is False
    assert body["provider"]["order"] == ["openai/flex"]
    assert body["provider"]["max_price"]["request"] == "0"
    assert reserve > Decimal("0")


@pytest.mark.parametrize("tag,price,expected", [
    ("openai/flex", "0.0000001", True),
    ("openai/standard", "0.0000001", False),
    ("openai/flex", "0.0000002", False),
])
def test_flex_route_and_current_price_must_match(tag, price, expected):
    endpoint = {"status": 0, "tag": tag, "provider_name": "OpenAI",
        "context_length": 300000, "max_completion_tokens": 2048,
        "supported_parameters": ["max_tokens", "reasoning"],
        "pricing": {"prompt": price, "completion": "0.0000006"}}
    assert _endpoint_matches(endpoint, _limit()) is expected


def _budget_for_reservation_checks(*, cap="0.02", task_cap="0.02", hard="0.02"):
    budget = object.__new__(ExperimentBudget)
    budget.prefix = "strong_native_run_"
    budget.max_run_calls = 3
    budget.task_cap = Decimal(task_cap)
    budget.task_hard = Decimal(hard)
    budget.cap = Decimal(cap)
    budget.external_snapshot = {}
    budget._refresh_external_holds = lambda: Decimal("0")
    return budget


def test_run_budget_reserves_combined_cap_before_any_dispatch():
    budget = _budget_for_reservation_checks(task_cap="0.01", hard="1")
    data = {"entries": [], "legacy": []}
    budget._validate_reservation(data, "strong_native_run_a", "q1", Decimal("0.006"))
    data["entries"].append({"candidate": "strong_native_run_a", "question_id": "q1",
        "status": "completed", "actual_cost": "0.006", "reservation_dollars": "0.01"})
    with pytest.raises(ContractError, match="cumulative reservation"):
        budget._validate_reservation(data, "strong_native_run_b", "q2", Decimal("0.005"))
    with pytest.raises(ContractError, match="already has a physical request"):
        budget._validate_reservation(data, "strong_native_run_a", "q1", Decimal("0.001"))


def test_unknown_request_keeps_full_reservation_exposure():
    budget = _budget_for_reservation_checks(task_cap="0.02", hard="0.02")
    data = {"entries": [{"candidate": "strong_native_run_a", "question_id": "q1",
        "status": "reserved", "reservation_dollars": "0.018", "actual_cost": "0.004"}],
        "legacy": []}
    with pytest.raises(ContractError, match="cumulative reservation"):
        budget._validate_reservation(data, "strong_native_run_b", "q2", Decimal("0.003"))


def test_only_exact_authorized_failed_request_is_carried_and_reserved():
    ref = {"number": 2094, "candidate": "strong_native_old_answer_X", "question_id": "q153",
        "status": "failed", "reservation_dollars": "0.009649154", "request_hash": "fixed-hash"}
    budget = _budget_for_reservation_checks(cap="0.22", task_cap="0.22", hard="0.22")
    budget.prefix = "strong_native_new_"
    budget.prior_candidate_names = set()
    budget.carry_forward_failed_requests = [ref]
    failed = dict(ref)
    data = {"entries": [failed], "legacy": []}
    assert budget._failed_entry_carried_forward(data, failed) is True
    assert budget._run_entries(data) == [failed]
    budget._validate_reservation(data, "strong_native_new_answer_X", "q153", Decimal("0.19"))
    with pytest.raises(ContractError, match="cumulative reservation"):
        budget._validate_reservation(data, "strong_native_new_answer_X", "q153", Decimal("0.211"))
    changed = dict(failed, request_hash="other-hash")
    assert budget._failed_entry_carried_forward(data, changed) is False


def test_unlisted_failed_request_is_not_carried_forward():
    budget = _budget_for_reservation_checks()
    budget.carry_forward_failed_requests = []
    entry = {"number": 4, "candidate": "different_run", "question_id": "q1",
        "status": "failed", "reservation_dollars": "0.001", "request_hash": "unknown"}
    assert budget._failed_entry_carried_forward({"entries": [entry]}, entry) is False


def test_run_scoped_route_receipt_replaces_redundant_metadata_get(tmp_path, monkeypatch):
    from dataclasses import asdict
    from datetime import datetime, timedelta, timezone
    from wattbot.common import digest, file_hash

    limit = PinnedEndpointLimit("deepseek/deepseek-v4.1-flash-1017", "0.07", "0.60",
        100000, max_output_tokens=512, max_request_bytes=50000,
        deadline_seconds=120, provider_only=("wafer",))
    now = datetime.now(timezone.utc)
    endpoint_data = {"id": limit.model, "endpoints": [{"status": 0, "tag": "wafer",
        "provider_name": "Wafer", "context_length": 100000, "max_completion_tokens": 4096,
        "supported_parameters": ["max_tokens", "reasoning"],
        "pricing": {"prompt": "0.00000005", "completion": "0.0000005"}}]}
    receipt = {"schema": "openrouter-run-route-verification-v1", "run_id": "route-test",
        "protocol_sha256": "locked-protocol", "model": limit.model, "provider_only": ["wafer"],
        "no_provider_fallback": True, "locked_request_limits": {"planner": asdict(limit), "answer": asdict(limit)},
        "verified_at_utc": now.isoformat().replace("+00:00", "Z"),
        "expires_at_utc": (now + timedelta(minutes=10)).isoformat().replace("+00:00", "Z"),
        "endpoint_metadata_sha256": digest(endpoint_data), "endpoint_metadata": endpoint_data}
    path = tmp_path / "route.json"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    protocol_path = tmp_path / "protocol.json"
    protocol_path.write_text(json.dumps({"model": limit.model, "provider_only": ["wafer"],
        "allow_fallbacks": False, "limits": receipt["locked_request_limits"]}), encoding="utf-8")
    budget = object.__new__(ExperimentBudget)
    budget.run_id = "route-test"
    budget.route_receipt_path = path
    budget.protocol_path = protocol_path
    budget._fidelity_receipt = (tmp_path / "fidelity", "x", protocol_path, file_hash(protocol_path), {})
    receipt["protocol_sha256"] = file_hash(protocol_path)
    path.write_text(json.dumps(receipt), encoding="utf-8")
    monkeypatch.setattr("wattbot_research.strong_native_kohaku.current_endpoint_metadata",
        lambda *_: pytest.fail("metadata must not be fetched per request"))
    assert budget.authorize_route_verification() ["receipt_sha256"] == file_hash(path)
    budget._matches_live_route(limit)


def test_run_scoped_route_receipt_fails_closed_when_expired_or_changed(tmp_path):
    from dataclasses import asdict
    from datetime import datetime, timedelta, timezone
    from wattbot.common import digest, file_hash

    limit = PinnedEndpointLimit("deepseek/deepseek-v4.1-flash-1017", "0.07", "0.60",
        100000, max_output_tokens=512, max_request_bytes=50000,
        deadline_seconds=120, provider_only=("wafer",))
    endpoint_data = {"id": limit.model, "endpoints": [{"status": 0, "tag": "wafer",
        "provider_name": "Wafer", "context_length": 100000, "max_completion_tokens": 4096,
        "supported_parameters": ["max_tokens", "reasoning"],
        "pricing": {"prompt": "0.00000005", "completion": "0.0000005"}}]}
    now = datetime.now(timezone.utc)
    receipt = {"schema": "openrouter-run-route-verification-v1", "run_id": "route-test",
        "protocol_sha256": "locked-protocol", "model": limit.model, "provider_only": ["wafer"],
        "no_provider_fallback": True, "locked_request_limits": {"planner": asdict(limit), "answer": asdict(limit)},
        "verified_at_utc": (now - timedelta(minutes=20)).isoformat().replace("+00:00", "Z"),
        "expires_at_utc": (now - timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
        "endpoint_metadata_sha256": digest(endpoint_data), "endpoint_metadata": endpoint_data}
    path = tmp_path / "route.json"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    protocol_path = tmp_path / "protocol.json"
    protocol_path.write_text(json.dumps({"model": limit.model, "provider_only": ["wafer"],
        "allow_fallbacks": False, "limits": receipt["locked_request_limits"]}), encoding="utf-8")
    budget = object.__new__(ExperimentBudget)
    budget.run_id = "route-test"
    budget.route_receipt_path = path
    budget.protocol_path = protocol_path
    budget._fidelity_receipt = (tmp_path / "fidelity", "x", protocol_path, file_hash(protocol_path), {})
    receipt["protocol_sha256"] = file_hash(protocol_path)
    path.write_text(json.dumps(receipt), encoding="utf-8")
    budget.authorize_route_verification()
    with pytest.raises(ContractError, match="expired or no longer matches"):
        budget._matches_live_route(limit)


def test_experiment_budget_reads_external_allocations_from_frozen_protocol(tmp_path, monkeypatch):
    base = SharedBudget(tmp_path / "outputs/research/backbone_api_budget", workspace_root=tmp_path)
    monkeypatch.setattr(SharedBudget, "for_workspace", classmethod(lambda cls, _root: base))
    snapshot = {"E:/allocation/global_budget.json": {"sha256": "frozen", "outstanding_dollars": "0.2"}}
    protocol = {"run_id": "fixture", "effective_run_cap": "0.7", "maximum_physical_requests": 60,
        "permitted_candidates": ["strong_native_fixture_planner", "strong_native_fixture_control",
            "strong_native_fixture_treatment"], "shared_budget": {"external_allocation_journals": snapshot,
                "other_credit_holds": "0.762631"}}
    budget = ExperimentBudget(tmp_path, tmp_path / "run", protocol,
        {"max_new_actual_spend_usd": "1.0"})
    assert budget.external_snapshot == snapshot
    assert budget.task_cap == Decimal("0.7")


def test_question_id_list_shape_is_normalized_only_for_prior_journal_lookup():
    assert _question_id_value("q209") == "q209"
    assert _question_id_value(["q209"]) == "q209"
    assert _question_id_value(["q209", "q210"]) is None
    assert _question_id_value(None) is None


def test_exact_replay_binding_returns_verified_response_without_dispatch(tmp_path, monkeypatch):
    from wattbot.common import digest

    limit = _limit()
    kwargs = {"model": limit.model, "messages": [{"role": "user", "content": "frozen q209"}]}
    body, _ = limit.request(kwargs)
    response = {"id": "recorded-response", "model": limit.model, "choices": []}
    request_path = tmp_path / "request-0001.json"
    response_path = tmp_path / "response-0001.json"
    request_path.write_text(json.dumps(body), encoding="utf-8")
    response_path.write_text(json.dumps(response), encoding="utf-8")
    entry = {"number": 1, "candidate": "strong_native_old_control", "question_id": ["q209"],
        "status": "completed", "request_hash": digest(body), "reservation_dollars": "0.01"}
    ref = {"question_id": "q209", "current_candidate": "strong_native_new_control",
        "candidate": entry["candidate"], "journal_number": 1, "request_hash": digest(body)}
    budget = object.__new__(ExperimentBudget)
    budget._permitted_candidates = {ref["current_candidate"]}
    budget.prefix = "strong_native_new_"
    budget.replay_bindings = {(ref["current_candidate"], "q209"): ref}
    budget.replayed = {}
    budget.prior_candidate_names = {entry["candidate"]}
    budget.directory = tmp_path
    budget._read = lambda: {"entries": [entry]}
    budget._require_fidelity = lambda: None
    budget._require_single_writer = lambda: None
    budget._matches_live_route = lambda *_: pytest.fail("replay must not dispatch")
    monkeypatch.setattr("wattbot.generation.api_budget.validate_replay_response", lambda *_: None)

    actual = budget.call(ref["current_candidate"], "q209", limit, kwargs, pricing_verified=True)
    assert actual == response
    assert budget.replayed[(ref["current_candidate"], "q209")] == entry


def test_replay_binding_fails_closed_when_rebuilt_request_differs(tmp_path):
    from wattbot.common import digest

    limit = _limit()
    body, _ = limit.request({"model": limit.model, "messages": [{"role": "user", "content": "current"}]})
    ref = {"question_id": "q209", "current_candidate": "strong_native_new_control",
        "candidate": "strong_native_old_control", "journal_number": 1,
        "request_hash": digest(body) + "wrong"}
    budget = object.__new__(ExperimentBudget)
    budget._permitted_candidates = {ref["current_candidate"]}
    budget.prefix = "strong_native_new_"
    budget.replay_bindings = {(ref["current_candidate"], "q209"): ref}
    budget.replayed = {}
    budget._require_fidelity = lambda: None
    budget._require_single_writer = lambda: None
    with pytest.raises(ContractError, match="rebuilt prompt"):
        budget.call(ref["current_candidate"], "q209", limit,
            {"model": limit.model, "messages": [{"role": "user", "content": "changed"}]},
            pricing_verified=True)


def test_treatment_dispatch_requires_exact_control_messages():
    messages = [{"role": "user", "content": "identical frozen prompt"}]
    from wattbot.common import digest
    _require_same_messages(digest(messages), {"messages": messages})
    with pytest.raises(ContractError, match="prompt differs"):
        _require_same_messages(digest(messages), {"messages": messages + [{"role": "user", "content": "changed"}]})


def test_budgeted_chat_adapter_accounts_once_and_runs_guard(monkeypatch):
    fake_kohaku = ModuleType("kohakurag")
    fake_kohaku.__path__ = []
    fake_llm = ModuleType("kohakurag.llm")
    created = {}

    class FakeOpenAIChatModel:
        def __init__(self, **kwargs):
            created.update(kwargs)
            self._client = SimpleNamespace(chat=SimpleNamespace(
                completions=SimpleNamespace(create=None)))

    fake_llm.OpenAIChatModel = FakeOpenAIChatModel
    fake_openai = ModuleType("openai")
    fake_openai.__path__ = []
    fake_types = ModuleType("openai.types")
    fake_types.__path__ = []
    fake_chat = ModuleType("openai.types.chat")
    fake_chat.ChatCompletion = SimpleNamespace(model_validate=lambda value: value)
    monkeypatch.setitem(sys.modules, "kohakurag", fake_kohaku)
    monkeypatch.setitem(sys.modules, "kohakurag.llm", fake_llm)
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setitem(sys.modules, "openai.types", fake_types)
    monkeypatch.setitem(sys.modules, "openai.types.chat", fake_chat)
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-only")

    class FakeBudget:
        calls = []

        def call(self, *args, **kwargs):
            self.calls.append((args, kwargs))
            return {"id": "synthetic", "choices": []}

    budget = FakeBudget()
    guard_calls = []
    from wattbot.native.kohaku_live import budgeted_chat_model
    client = budgeted_chat_model(budget, ModelLimit("vendor/model", "1", "1", 10000),
        lambda: "q-test", "run_candidate", max_retries=0,
        before_dispatch=lambda kwargs: guard_calls.append(kwargs))
    kwargs = {"model": "vendor/model", "messages": [{"role": "user", "content": "x"}]}
    result = asyncio.run(client._client.chat.completions.create(**kwargs))
    assert result["id"] == "synthetic"
    assert created["max_retries"] == 0
    assert len(guard_calls) == 1
    assert budget.calls[0][0][:2] == ("run_candidate", "q-test")
    assert budget.calls[0][1]["pricing_verified"] is True


def test_production_kohaku_pipeline_defaults_and_opt_in_route_are_preserved(monkeypatch):
    fake_kohaku = ModuleType("kohakurag")
    fake_kohaku.__path__ = []
    fake_datastore = ModuleType("kohakurag.datastore")
    fake_datastore.KVaultNodeStore = lambda path, dimensions: (path, dimensions)
    fake_pipeline = ModuleType("kohakurag.pipeline")
    captures = {}

    class FakePlanner:
        def __init__(self, chat, max_queries):
            captures.setdefault("planners", []).append((chat, max_queries))

    class FakeRAGPipeline:
        def __init__(self, **kwargs):
            captures["rag"] = kwargs
            self.__dict__.update(kwargs)

    fake_pipeline.RAGPipeline = FakeRAGPipeline
    monkeypatch.setitem(sys.modules, "kohakurag", fake_kohaku)
    monkeypatch.setitem(sys.modules, "kohakurag.datastore", fake_datastore)
    monkeypatch.setitem(sys.modules, "kohakurag.pipeline", fake_pipeline)
    fake_llm = ModuleType("kohakurag.llm")
    created = []

    class FakeOpenAIChatModel:
        def __init__(self, **kwargs):
            created.append(kwargs)
            self._client = SimpleNamespace(chat=SimpleNamespace(
                completions=SimpleNamespace(create=None)))

    fake_llm.OpenAIChatModel = FakeOpenAIChatModel
    monkeypatch.setitem(sys.modules, "kohakurag.llm", fake_llm)
    fake_openai = ModuleType("openai")
    fake_openai.__path__ = []
    fake_types = ModuleType("openai.types")
    fake_types.__path__ = []
    fake_chat = ModuleType("openai.types.chat")
    fake_chat.ChatCompletion = SimpleNamespace(model_validate=lambda value: value)
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setitem(sys.modules, "openai.types", fake_types)
    monkeypatch.setitem(sys.modules, "openai.types.chat", fake_chat)
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-only")

    from wattbot.native import kohaku_live
    module = SimpleNamespace(ANSWER_SYSTEM_PROMPT="answer system", PLANNER_SYSTEM_PROMPT="planner system",
        LLMQueryPlanner=FakePlanner)
    monkeypatch.setattr(kohaku_live, "upstream", lambda *_: module)
    monkeypatch.setattr(kohaku_live, "native_embedder", lambda *_: SimpleNamespace(dimension=3))
    legacy_limit = ModelLimit("vendor/control", "1", "2", 10000)
    treatment_limit = _limit()
    kohaku_live.pipeline("root", "reference", Path("idx"),
        object(), legacy_limit, lambda: "q")
    assert [c["model"] for c in created] == ["vendor/control", "vendor/control"]
    assert all(c["max_retries"] == 3 for c in created)
    assert captures["rag"]["chat_model"] is not None
    assert captures["planners"][-1][1] == 3

    created.clear()
    captures.clear()
    kohaku_live.pipeline("root", "reference", Path("idx"),
        object(), legacy_limit, lambda: "q", answer_candidate="run_treatment",
        planner_candidate="run_planner", planner_limits=treatment_limit, max_retries=0)
    assert [c["model"] for c in created] == ["vendor/control", "openai/gpt-5.6-luna"]
    assert [c["max_retries"] for c in created] == [0, 0]
    assert captures["planners"][-1][0] is not None


def test_partial_receipt_explicitly_avoids_full_cohort_scoring(tmp_path):
    from wattbot_research.strong_native_kohaku import _write_partial_deliverables

    run_dir = tmp_path / "run_partial"
    (run_dir / "questions").mkdir(parents=True)
    protocol = {"run_id": "partial", "question_ids": ["q1"],
        "models": {"control": "vendor/control", "treatment": "openai/model"},
        "permitted_candidates": ["strong_native_partial_planner",
            "strong_native_partial_control", "strong_native_partial_treatment"],
        "effective_run_cap": "0.70"}
    cost = {"calls": 1, "actual_cost": "0.001", "actual_remaining_of_authorized_cap": "0.999",
        "conservative_remaining_of_effective_run_cap": "0.699", "entries": []}
    _write_partial_deliverables(tmp_path, run_dir, protocol,
        {"state": "incomplete"}, cost)
    score_text = (run_dir / "deliverables/OFFICIAL_SCORE_COMPARISON.md").read_text()
    assert "NOT SCORED" in score_text
    assert not (tmp_path / "data/raw/train_QA.csv").exists()
    assert "N/A_INCOMPLETE" in (run_dir / "deliverables/MODEL_COMPARISON.csv").read_text()


@pytest.mark.skipif(os.environ.get("WATTBOT_RUN_CACHED_NATIVE_SMOKE") != "1",
    reason="explicit no-dispatch local model-load acceptance")
def test_actual_pinned_kohaku_pipeline_loads_only_verified_run_local_cache(tmp_path):
    from wattbot.common import file_hash
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot_research.strong_native_kohaku import CONTROL_MODEL, PinnedEndpointLimit, _build_native_pipeline

    root = Path(__file__).resolve().parents[2]
    load_openrouter(root)
    index = root / "outputs/research/backbone_duel_20261114/kohaku_index"
    hashes = {str(path.resolve()): file_hash(path) for path in index.rglob("*")
        if path.is_file() and not path.name.endswith(".lock")}
    protocol = {"source_integrity": {"index_file_hashes": hashes}}
    limit = PinnedEndpointLimit(CONTROL_MODEL, "0.066", "0.5", 1048576,
        max_output_tokens=1024, max_request_bytes=263000, provider_only=("wafer",))
    module, engine, receipt = _build_native_pipeline(root, tmp_path, protocol,
        object(), limit, limit, [None], "offline_planner", "offline_control")

    assert module.ANSWER_SYSTEM_PROMPT
    assert engine._embedder._model is not None
    assert receipt["verified_file_count"] == 35
    assert receipt["resolved_copy_hash_mismatches"] == 0
    assert receipt["hf_hub_offline"] and receipt["transformers_offline"]
    manifest = json.loads((tmp_path / "runtime3_cache" / "MATERIALIZATION.json").read_text())
    assert all(row["resolved_sha256"] == row["copy_sha256"] for row in manifest["records"])
    assert all(file_hash(Path(path)) == sha for path, sha in hashes.items())
