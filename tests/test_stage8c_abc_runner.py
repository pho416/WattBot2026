import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from outputs.research.stage8c_fresh_abc.stage8c_runner import (
    ARMS, EvidenceAuthenticationError, MockAdapter, MockBudget, RunnerError, ThreeArmRunner, atomic_json,
    _load_provider_credential, _valid_run_tags, _verify_upstream_pin,
    authenticate_retrieval_snippets, authenticated_node_document_map,
    build_pinned_source_catalog, digest,
    load_execution_revision, read_verified, _budget_request_digest,
    _latest_fidelity_receipt,
    score_frozen_predictions, write_scorer_csv,
)
from wattbot.answer_serialization import serialize_explicit_boolean_answer
from wattbot.contracts import ContractError, Question
from wattbot.kohaku_live import _canonicalize_retrieved_citations, _serialize_native_result
from types import SimpleNamespace


def questions(n=12):
    return [{"id": f"q{i:03}", "question": f"question {i}", "answer_unit": "is_blank"}
        for i in range(1, n + 1)]


def test_run_scoped_ledger_tags_accept_arm_names_with_underscores():
    run_id = "stage8c-test-123"
    prefix = "strong_native_" + run_id + "_"
    assert _valid_run_tags(run_id, [prefix + x for x in ("planner", "answer_A", "answer_B", "answer_C")])
    assert not _valid_run_tags(run_id, [prefix + x for x in ("planner", "A", "B", "C")])
    assert not _valid_run_tags("other-run", [prefix + x for x in ("planner", "answer_A", "answer_B", "answer_C")])


def test_upstream_pin_reads_the_protocol_source_identity_field(monkeypatch, tmp_path):
    import wattbot.backbone_protocol as backbone
    monkeypatch.setattr(backbone, "reference_pin", lambda reference, expected: "pinned-commit")
    monkeypatch.setattr(backbone, "KOHAKU_COMMIT", "pinned-commit")
    _verify_upstream_pin(tmp_path, {"source_identity": {"upstream_commit": "pinned-commit"}})
    with pytest.raises(RunnerError, match="source identity"):
        _verify_upstream_pin(tmp_path, {"source_identity": {"upstream_commit": "different"}})


def test_append_only_execution_revision_requires_original_parent_and_hashes(tmp_path):
    import hashlib
    root = tmp_path
    run_dir = root / "run"
    run_dir.mkdir()
    protocol_path = run_dir / "protocol.json"
    lock_path = root / "lock.json"
    source = root / "runner.py"
    source.write_text("before", encoding="utf-8")
    old_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    lock = {"source_files": {"runner.py": old_sha}}
    lock_bytes = json.dumps(lock, sort_keys=True).encode("utf-8")
    lock_path.write_bytes(lock_bytes)
    protocol = {"run_id": "test-run", "config_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "maximum_physical_requests": 48, "effective_run_cap": "0.55",
        "source_identity": {"hashes": {str(source.resolve()): old_sha}}}
    protocol_path.write_text(json.dumps(protocol), encoding="utf-8")
    source.write_text("after", encoding="utf-8")
    new_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    revision = {"schema": "stage8c-execution-revision-v1", "revision_id": "execution_revision_001",
        "run_id": "test-run",
        "parent_protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
        "parent_config_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "parent_revision_sha256": None,
        "experiment_settings_changed": False, "physical_request_limit": 48,
        "working_cap_usd": "0.55", "hard_cap_usd": "0.60",
        "source_hash_overrides": {"runner.py": {"previous_sha256": old_sha, "revised_sha256": new_sha}}}
    revision_path = run_dir / "execution_revision_001.json"
    revision_bytes = json.dumps(revision).encode("utf-8")
    revision_path.write_bytes(revision_bytes)
    revision_path.with_suffix(".json.sha256").write_text(
        hashlib.sha256(revision_bytes).hexdigest() + "  execution_revision_001.json\n", encoding="ascii")
    effective, effective_protocol, execution_hash = load_execution_revision(root, run_dir,
        protocol_path, protocol, lock_path)
    assert effective["source_files"]["runner.py"] == new_sha
    assert effective_protocol["source_identity"]["hashes"][str(source.resolve())] == new_sha
    assert execution_hash != digest(lock)
    source.write_text("final", encoding="utf-8")
    final_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    second = dict(revision, revision_id="execution_revision_002",
        parent_revision_sha256=hashlib.sha256(revision_bytes).hexdigest(),
        source_hash_overrides={"runner.py": {"previous_sha256": new_sha, "revised_sha256": final_sha}})
    second_path = run_dir / "execution_revision_002.json"
    second_bytes = json.dumps(second).encode("utf-8")
    second_path.write_bytes(second_bytes)
    second_path.with_suffix(".json.sha256").write_text(
        hashlib.sha256(second_bytes).hexdigest() + "  execution_revision_002.json\n", encoding="ascii")
    effective, _, _ = load_execution_revision(root, run_dir, protocol_path, protocol, lock_path)
    assert effective["source_files"]["runner.py"] == final_sha
    second["physical_request_limit"] = 49
    second_bytes = json.dumps(second).encode("utf-8")
    second_path.write_bytes(second_bytes)
    second_path.with_suffix(".json.sha256").write_text(
        hashlib.sha256(second_bytes).hexdigest() + "  execution_revision_002.json\n", encoding="ascii")
    with pytest.raises(RunnerError, match="authorized experiment envelope"):
        load_execution_revision(root, run_dir, protocol_path, protocol, lock_path)


def test_checkpoint_config_identity_survives_later_source_only_revisions(tmp_path):
    import hashlib
    root = tmp_path
    run_dir = root / "run"
    run_dir.mkdir()
    protocol_path = run_dir / "protocol.json"
    lock_path = root / "lock.json"
    source = root / "runner.py"
    source.write_text("v0", encoding="utf-8")
    old = hashlib.sha256(source.read_bytes()).hexdigest()
    lock = {"source_files": {"runner.py": old}}
    lock_bytes = json.dumps(lock, sort_keys=True).encode()
    lock_path.write_bytes(lock_bytes)
    protocol = {"run_id": "identity-run", "config_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "maximum_physical_requests": 48, "effective_run_cap": "0.55",
        "source_identity": {"hashes": {str(source.resolve()): old}}}
    protocol_path.write_text(json.dumps(protocol), encoding="utf-8")
    protocol_sha = hashlib.sha256(protocol_path.read_bytes()).hexdigest()
    lock_sha = hashlib.sha256(lock_bytes).hexdigest()

    def add_revision(number, parent_sha, before, after):
        source.write_text(after, encoding="utf-8")
        new_sha = hashlib.sha256(source.read_bytes()).hexdigest()
        revision = {"schema": "stage8c-execution-revision-v1",
            "revision_id": f"execution_revision_{number:03d}", "run_id": "identity-run",
            "parent_protocol_sha256": protocol_sha, "parent_config_lock_sha256": lock_sha,
            "parent_revision_sha256": parent_sha, "experiment_settings_changed": False,
            "physical_request_limit": 48, "working_cap_usd": "0.55", "hard_cap_usd": "0.60",
            "source_hash_overrides": {"runner.py": {"previous_sha256": before,
                "revised_sha256": new_sha}}}
        path = run_dir / f"execution_revision_{number:03d}.json"
        body = json.dumps(revision).encode(); path.write_bytes(body)
        sha = hashlib.sha256(body).hexdigest()
        path.with_suffix(".json.sha256").write_text(sha + "  " + path.name + "\n", encoding="ascii")
        return sha, new_sha

    rev1_sha, sha1 = add_revision(1, None, old, "v1")
    config1 = digest({"parent_lock_sha256": lock_sha,
        "execution_revision_sha256s": [rev1_sha],
        "effective_lock": {"source_files": {"runner.py": sha1}}})
    rev2_sha, sha2 = add_revision(2, rev1_sha, sha1, "v2")
    identity = {"schema": "stage8c-checkpoint-config-identity-v1", "run_id": "identity-run",
        "protocol_sha256": protocol_sha, "config_lock_sha256": lock_sha,
        "config_hash": config1, "based_on_execution_revision_sha256": rev1_sha}
    atomic_json(run_dir / "checkpoint_config_identity.json", identity)
    effective, effective_protocol, resolved = load_execution_revision(root, run_dir,
        protocol_path, protocol, lock_path)
    assert resolved == config1
    assert effective["source_files"]["runner.py"] == sha2


def test_paid_path_uses_existing_credential_loader_without_printing_secret(monkeypatch, tmp_path, capsys):
    import wattbot.openrouter_resume as credentials
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(credentials, "load_openrouter", lambda root: __import__("os").environ.__setitem__("OPENROUTER_API_KEY", "fixture-secret"))
    _load_provider_credential(tmp_path)
    assert capsys.readouterr().out == ""


def test_shared_journal_request_hash_uses_production_canonical_json():
    from wattbot.common import digest as shared_digest
    request = {"messages": [{"role": "user", "content": "q"}], "max_tokens": 512}
    assert _budget_request_digest(request) == shared_digest(request)
    assert digest(request) != shared_digest(request)


def test_latest_fidelity_revision_is_append_only_and_requires_contiguous_sequence(tmp_path):
    base = tmp_path / "fidelity_authorization.json"
    base.write_text("{}", encoding="utf-8")
    first = tmp_path / "fidelity_authorization_revision_001.json"
    first.write_text("{}", encoding="utf-8")
    assert _latest_fidelity_receipt(tmp_path) == first
    (tmp_path / "fidelity_authorization_revision_003.json").write_text("{}", encoding="utf-8")
    with pytest.raises(RunnerError, match="gap"):
        _latest_fidelity_receipt(tmp_path)


def _auth_fixture(tmp_path, *, source_hash=None, text="exact source snippet", indexed_doc="doc-a"):
    from types import SimpleNamespace
    import hashlib
    pdf = tmp_path / "doc-a.pdf"
    pdf.write_bytes(b"authenticated PDF fixture")
    actual = hashlib.sha256(pdf.read_bytes()).hexdigest()
    metadata = {"document_id": indexed_doc, "page": 2}
    if source_hash is not None:
        metadata["source_sha256"] = source_hash
    node = SimpleNamespace(node_id="doc-a:sec1:p1:s1", parent_id="doc-a:sec1:p1",
        text=text, metadata=metadata)
    parent = SimpleNamespace(node_id="doc-a:sec1:p1", parent_id="doc-a:sec1",
        text="parent", metadata={"document_id": "doc-a"})
    root = SimpleNamespace(node_id="doc-a:sec1", parent_id=None,
        text="section", metadata={"document_id": "doc-a"})
    nodes = {n.node_id: n for n in (node, parent, root)}
    snippet = SimpleNamespace(node_id=node.node_id, text=text, metadata=dict(metadata))
    catalog = {"doc-a": {"pdf_path": pdf, "manifest_sha256": actual}}
    pinned = {str(pdf.resolve()): actual}
    return snippet, nodes, catalog, pinned, actual


def test_missing_redundant_source_hash_is_derived_from_pinned_pdf(tmp_path):
    snippet, nodes, catalog, pinned, actual = _auth_fixture(tmp_path)
    receipt = authenticate_retrieval_snippets([snippet], load_node=nodes.get,
        source_catalog=catalog, pinned_hashes=pinned)
    assert receipt[0]["source_hash_origin"] == "verified_corpus_manifest_and_pdf_bytes"
    assert receipt[0]["actual_pdf_sha256"] == actual
    assert receipt[0]["document_hash_only_not_passage_or_table_proof"] is True


def test_present_matching_source_hash_is_accepted(tmp_path):
    import hashlib
    pdf = tmp_path / "doc-a.pdf"
    pdf.write_bytes(b"authenticated PDF fixture")
    actual = hashlib.sha256(pdf.read_bytes()).hexdigest()
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path, source_hash=actual)
    receipt = authenticate_retrieval_snippets([snippet], load_node=nodes.get,
        source_catalog=catalog, pinned_hashes=pinned)
    assert receipt[0]["source_hash_origin"] == "retrieved_node_metadata"


def test_conflicting_existing_source_hash_is_rejected(tmp_path):
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path, source_hash="0" * 64)
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "retrieved_source_hash_conflicts_with_pinned_pdf"


def test_modified_pdf_bytes_are_rejected(tmp_path):
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path)
    Path(catalog["doc-a"]["pdf_path"]).write_bytes(b"changed PDF")
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "source_pdf_bytes_do_not_match_pinned_sha256"


def test_missing_or_ambiguous_document_identity_is_rejected(tmp_path):
    from types import SimpleNamespace
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path)
    nodes[snippet.node_id].metadata = {}
    snippet.metadata = {}
    nodes["doc-a:sec1:p1"].metadata = {"document_id": "doc-a"}
    assert authenticate_retrieval_snippets([snippet], load_node=nodes.get,
        source_catalog=catalog, pinned_hashes=pinned)[0]["document_id_origin"] == "authenticated_index_parent_chain"
    nodes["doc-a:sec1"].metadata = {"document_id": "unknown"}
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "index_document_id_not_in_pinned_corpus"
    nodes["doc-a:sec1"].metadata = {"document_id": "doc-a"}
    nodes["doc-a:sec1:p1"].metadata = {"document_id": "other"}
    catalog["other"] = catalog["doc-a"]
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "document_identity_missing_or_ambiguous_in_index_hierarchy"


def test_empty_text_and_forged_locators_are_rejected(tmp_path):
    from types import SimpleNamespace
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path)
    snippet.text = "  "
    nodes[snippet.node_id].text = "  "
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "empty_retrieved_text"
    snippet, nodes, catalog, pinned, _ = _auth_fixture(tmp_path)
    snippet.metadata["page"] = 99
    with pytest.raises(EvidenceAuthenticationError) as exc:
        authenticate_retrieval_snippets([snippet], load_node=nodes.get,
            source_catalog=catalog, pinned_hashes=pinned)
    assert exc.value.diagnostic["snippets"][0]["rejection_reason"] == "retrieved_locators_differ_from_pinned_index_metadata"


def test_real_index_section_without_redundant_hash_authenticates_without_index_mutation():
    import asyncio
    import hashlib
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    from outputs.research.stage8c_fresh_abc.stage8c_runner import ROOT
    reference = ROOT / "outputs/research/linux_migration_20261115/upstream/kohaku"
    sys.path.insert(0, str(reference / "src"))
    from kohakurag.datastore import KVaultNodeStore
    index_path = ROOT / "outputs/research/backbone_duel_20261114/kohaku_index/native.db"
    before = hashlib.sha256(index_path.read_bytes()).hexdigest()
    protocol = json.loads((ROOT / "outputs/research/stage8c_fresh_abc/runs/run_stage8c_abc_20261120T172445Z_703a1ca2/protocol.json").read_text(encoding="utf-8"))
    store = KVaultNodeStore(index_path, dimensions=1024)
    node = asyncio.run(store.get_node("abera2026:sec1"))
    assert node.metadata["document_id"] == "abera2026"
    assert not node.metadata.get("source_sha256")
    snippet = SimpleNamespace(node_id=node.node_id, text=node.text, metadata=dict(node.metadata))
    catalog = build_pinned_source_catalog(ROOT, protocol)
    auth = authenticate_retrieval_snippets([snippet], load_node=lambda node_id: node if node_id == node.node_id else None,
        source_catalog=catalog, pinned_hashes=protocol["source_identity"]["hashes"])
    after = hashlib.sha256(index_path.read_bytes()).hexdigest()
    assert before == after
    assert auth[0]["source_hash_origin"] == "verified_corpus_manifest_and_pdf_bytes"
    assert auth[0]["resolved_document_id"] == "abera2026"


def test_mock_runner_executes_all_12_by_3_and_freezes_without_labels(tmp_path):
    adapter, budget = MockAdapter(), MockBudget()
    result = ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=adapter,
        budget=budget).run(questions())
    assert len(result["records"]) == 12
    assert set(result["prediction_paths"]) == set(ARMS)
    assert len(adapter.answer_calls) == 36
    assert all(adapter.retrieval_calls[q["id"]] == 1 for q in questions())
    assert budget.calls == 48
    assert result["freeze"]["labels_consulted"] is False
    assert result["freeze"]["mocked"] is True


def test_resume_reuses_verified_retrieval_and_completed_arm_checkpoints(tmp_path):
    qs = questions()
    first_adapter, budget = MockAdapter(), MockBudget()
    ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=first_adapter,
        budget=budget).run(qs[:4])
    assert len(first_adapter.answer_calls) == 12
    second_adapter = MockAdapter()
    result = ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=second_adapter,
        budget=budget).run(qs)
    assert len(first_adapter.answer_calls) + len(second_adapter.answer_calls) == 36
    assert len(second_adapter.answer_calls) == 24
    assert all(second_adapter.retrieval_calls.get(q["id"], 0) == 0 for q in qs[:4])
    assert all(second_adapter.retrieval_calls.get(q["id"], 0) == 1 for q in qs[4:])
    assert len(result["records"]) == 12


def test_budget_exhaustion_stops_before_next_answer_dispatch(tmp_path):
    adapter, budget = MockAdapter(), MockBudget(max_calls=5, cap_usd=0.05, reserve=0.01)
    runner = ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=adapter, budget=budget)
    with pytest.raises(RunnerError, match="INSUFFICIENT_BUDGET"):
        runner.run(questions(2))
    assert budget.calls == 5
    assert adapter.answer_calls == [("q001", "A"), ("q001", "B"), ("q001", "C")]
    assert adapter.retrieval_calls == {"q001": 1, "q002": 1}


def test_changed_checkpoint_or_config_fails_closed(tmp_path):
    adapter, budget = MockAdapter(), MockBudget()
    runner = ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=adapter, budget=budget)
    runner.run(questions(1))
    path = tmp_path / "questions/q001/A.json"
    record = read_verified(path)
    record["prompt_hash"] = "tampered"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(RunnerError, match="hash mismatch"):
        read_verified(path)


def test_mocked_freeze_cannot_open_development_labels(tmp_path):
    adapter, budget = MockAdapter(), MockBudget()
    ThreeArmRunner(run_dir=tmp_path, config_hash="cfg", adapter=adapter,
        budget=budget).run(questions(1))
    with pytest.raises(RunnerError, match="Mocked responses"):
        score_frozen_predictions(tmp_path, questions(1), root=tmp_path / "no_labels")
    assert not (tmp_path / "no_labels/data/raw/train_QA.csv").exists()


def test_official_csv_writer_and_unchanged_score_py_cli_fixture(tmp_path):
    qs = [{"id": "q001", "question": "question 1", "answer_unit": "Wh"},
        {"id": "q002", "question": "question 2", "answer_unit": "is_blank"}]
    predictions = [
        {"id": "q001", "answer_value": "42", "answer_unit": "Wh", "ref_id": "['doc']", "explanation": "fixture"},
        {"id": "q002", "answer_value": "is_blank", "answer_unit": "is_blank", "ref_id": "is_blank", "explanation": "fixture abstention"},
    ]
    pred_path = tmp_path / "predictions.csv"
    write_scorer_csv(pred_path, qs, predictions)
    with pred_path.open(encoding="utf-8", newline="") as f:
        pred_rows = list(csv.DictReader(f))
    assert [r["id"] for r in pred_rows] == ["q001", "q002"]
    assert pred_rows[0]["answer_value"] == "42"
    assert pred_rows[0]["ref_id"] == "['doc']"

    solution_path = tmp_path / "solution.csv"
    solution_path.write_text(
        "id,answer_value,answer_unit,ref_id,Quote,Table,Figure,Math,is_NA\n"
        "q001,42,Wh,doc,1,0,0,0,0\n"
        "q002,is_blank,is_blank,is_blank,0,0,0,0,1\n", encoding="utf-8")
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run([sys.executable, str(root / "Score.py"), str(solution_path), str(pred_path)],
        cwd=root, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "1.0" in proc.stdout


def test_existing_lossless_boolean_normalizer_is_applied_without_categorical_rewrite():
    q = Question("q001", "True or False: the passage states the claim?", "is_blank")
    native = {"submission": {"id": "q001", "answer_value": "False", "answer_unit": "is_blank",
        "ref_id": '["doc"]', "explanation": "The passage says no."}}
    out = serialize_explicit_boolean_answer(q, native)
    assert out["submission"]["answer_value"] == "0"
    assert out["submission"]["ref_id"] == native["submission"]["ref_id"]
    cat = Question("q002", "Which package was used?", "is_blank")
    categorical = {"submission": {"id": "q002", "answer_value": "False positive", "answer_unit": "is_blank",
        "ref_id": '["doc"]', "explanation": "Exact phrase."}}
    assert serialize_explicit_boolean_answer(cat, categorical) is categorical


def test_retrieved_document_citations_remain_unchanged():
    snippets = [SimpleNamespace(node_id="doc:sec1", metadata={"document_id": "doc"})]
    refs, audit = _canonicalize_retrieved_citations(["doc"], snippets, {"doc:sec1": "doc"})
    assert refs == ["doc"]
    assert audit["raw_citation_ids"] == ["doc"]
    assert audit["mappings"][0]["kind"] == "document_id"


def test_exact_authenticated_node_citation_maps_to_its_retrieved_document():
    snippets = [SimpleNamespace(node_id="doc:sec1:p2:s37", metadata={"document_id": "doc"})]
    refs, audit = _canonicalize_retrieved_citations(
        ["doc:sec1:p2:s37"], snippets, {"doc:sec1:p2:s37": "doc"})
    assert refs == ["doc"]
    assert audit["raw_citation_ids"] == ["doc:sec1:p2:s37"]
    assert audit["mappings"] == [{"raw_id": "doc:sec1:p2:s37",
        "canonical_document_id": "doc", "kind": "authenticated_node_id"}]


@pytest.mark.parametrize("refs,authenticated", [
    (["doc:sec1:unknown"], {"doc:sec1:p2:s37": "doc"}),
    (["other"], {"doc:sec1:p2:s37": "doc"}),
    (["doc:sec1:p2:s37"], {"doc:sec1:p2:s37": "different-doc"}),
])
def test_unknown_unretrieved_or_conflicting_citations_are_rejected(refs, authenticated):
    snippets = [SimpleNamespace(node_id="doc:sec1:p2:s37", metadata={"document_id": "doc"})]
    with pytest.raises(ContractError, match="citation"):
        _canonicalize_retrieved_citations(refs, snippets, authenticated)


def test_node_id_mapping_rejects_ambiguous_retrieved_identity():
    snippets = [SimpleNamespace(node_id="same-node", metadata={"document_id": "doc-a"}),
        SimpleNamespace(node_id="same-node", metadata={"document_id": "doc-b"})]
    with pytest.raises(ContractError, match="citation"):
        _canonicalize_retrieved_citations(["same-node"], snippets, {"same-node": "doc-a"})


def test_native_result_keeps_raw_node_citation_and_canonical_submission_id():
    q = Question("q001", "Question?", "percent")
    snippet = SimpleNamespace(node_id="doc:sec1:p2:s37", text="authentic text",
        metadata={"document_id": "doc", "page": 2})
    from dataclasses import dataclass
    @dataclass
    class Parsed:
        answer: str
        answer_value: str
        ref_id: list[str]
        explanation: str
    parsed = Parsed(answer="29% to 49%", answer_value="[29,49]",
        ref_id=["doc:sec1:p2:s37"], explanation="unchanged explanation")
    result = SimpleNamespace(answer=parsed, retrieval=SimpleNamespace(snippets=[snippet], question=["q"]),
        raw_response='{"answer_value":"[29,49]","ref_id":["doc:sec1:p2:s37"],"explanation":"unchanged explanation"}',
        prompt="frozen prompt")
    out = _serialize_native_result(q, result, allow_authenticated_node_citations=True,
        authenticated_node_documents={"doc:sec1:p2:s37": "doc"})
    assert out["submission"]["answer_value"] == "[29,49]"
    assert out["submission"]["explanation"] == "unchanged explanation"
    assert out["submission"]["ref_id"] == '["doc"]'
    assert out["native_answer"]["ref_id"] == ["doc:sec1:p2:s37"]
    assert out["citation_audit"]["raw_citation_ids"] == ["doc:sec1:p2:s37"]


def test_authenticated_node_map_requires_matching_packet_and_pdf_receipt(tmp_path):
    from outputs.research.stage8c_fresh_abc.stage8c_runner import atomic_json
    run = tmp_path / "run"
    payload = {"snippets": [{"node_id": "doc:sec1:p2:s37", "text": "source",
        "metadata": {"document_id": "doc"}}]}
    receipt = {"question_id": "q1", "authentication_status": "authenticated",
        "evidence_hash": digest(payload), "snippets": [{"node_id": "doc:sec1:p2:s37",
            "resolved_document_id": "doc", "locators_match_pinned_index": True,
            "text_present": True, "pinned_pdf_sha256": "a" * 64,
            "actual_pdf_sha256": "a" * 64}]}
    atomic_json(run / "questions/q1/retrieval_validation.json", receipt)
    assert authenticated_node_document_map(run, "q1", digest(payload), payload) == {
        "doc:sec1:p2:s37": "doc"}
    with pytest.raises(RunnerError, match="identities differ"):
        authenticated_node_document_map(run, "q1", digest(payload), {
            "snippets": [{"node_id": "doc:invented", "text": "source",
                "metadata": {"document_id": "doc"}}]})


def test_archived_raw_response_override_never_calls_provider(monkeypatch):
    import asyncio
    from dataclasses import dataclass
    calls = []
    @dataclass
    class Parsed:
        answer: str
        answer_value: str
        ref_id: list[str]
        explanation: str
    class Module:
        ANSWER_SYSTEM_PROMPT = "system"
        USER_PROMPT_TEMPLATE = "Q={question}\n{context}"
    class Pipeline:
        _wattbot_native_context_mode = "source_locators_v1"
        def _parse_structured_response(self, raw):
            return Parsed("yes", "yes", ["doc:node"], "unchanged")
        class _chat:
            @staticmethod
            async def complete(*args, **kwargs):
                calls.append("provider")
                raise AssertionError("archived replay must not dispatch")
    q = Question("q1", "Question?", "is_blank")
    retrieval = SimpleNamespace(question=["q"], snippets=[SimpleNamespace(node_id="doc:node",
        text="authenticated passage", metadata={"document_id": "doc", "page": 1})])
    out = asyncio.run(__import__("wattbot.kohaku_live", fromlist=["answer"]).answer(
        Module(), Pipeline(), q, retrieval_override=retrieval, allow_authenticated_node_citations=True,
        authenticated_node_documents={"doc:node": "doc"}, raw_response_override=
            '{"answer_value":"yes","ref_id":["doc:node"],"explanation":"unchanged"}'))
    assert not calls
    assert out["submission"]["ref_id"] == '["doc"]'
    assert out["citation_audit"]["raw_citation_ids"] == ["doc:node"]
