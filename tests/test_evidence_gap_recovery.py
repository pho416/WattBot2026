"""Offline, source-grounded Step 3 recovery tests.

Injected retrievers are deterministic controller fixtures, not pinned-index
evidence. The separately attempted canonical index read is recorded as blocked
when the local KohakuVault runtime dependency is unavailable.
"""
from __future__ import annotations

import asyncio
import copy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wattbot.contracts import Question
from wattbot.evidence_chains import (
    EvidenceAssessment, EvidenceChainAssembler, ProcessingOutcome, Step3Route,
    SupportState,
)
from wattbot.evidence_gap_recovery import (
    EvidenceGapRecoveryController, RecoveryBatch, RecoveryExecutionStatus,
    RecoveryLimits,
)
from wattbot.question_requirements import ScopeRequirement, TableRequirement
from test_evidence_chains import count_contract, get_chain, get_requirement, source_evidence


def _question():
    return Question("q_step3_synthetic",
        "For Benchmark X, what parameter count was reported for Model A?", "parameters")


def _fake_retriever(evidence_factory, *, operations=None):
    calls = []

    async def retrieve(question, queries):
        calls.append((question, tuple(queries)))
        rows = tuple(evidence_factory(question, queries))
        count = len(queries) if operations is None else operations
        mapping = {query.query_id: [item.packet.chunk_id for item in rows] for query in queries}
        return RecoveryBatch(evidence=rows, retrieval_operations=count,
            receipt={"query_to_nodes": mapping, "fixture": "deterministic_injected_retriever"})
    return calls, retrieve


def test_missing_directed_bridge_is_retrieved_and_reassembled_with_source_anchor():
    question = _question()
    requirements = count_contract(question)
    initial = (source_evidence("model-paper", "Model A has 6.1 billion parameters.", page=7),)
    assembler = EvidenceChainAssembler()
    before = assembler.assemble(question, requirements, initial)
    calls, retrieve = _fake_retriever(lambda _q, _queries: [
        source_evidence("benchmark-paper", "Benchmark X evaluates Model A.", page=3)])

    report = asyncio.run(EvidenceGapRecoveryController(assembler=assembler).run(
        question, requirements, initial, retriever=retrieve, initial_coverage=before))

    relation = get_requirement(report.final_coverage, "r_benchmark_model")
    chain = get_chain(report.final_coverage, "n_count")
    assert len(calls) == 1
    assert calls[0][1][0].query_text == "Benchmark X evaluates Model A"
    assert calls[0][1][0].relation_direction == "subject_to_object"
    assert relation.assessment == EvidenceAssessment.SUPPORTED
    assert relation.support_anchors[0].quote == "Benchmark X evaluates Model A."
    assert relation.support_anchors[0].doc_id == "benchmark-paper"
    assert relation.support_anchors[0].page == 3
    assert chain.support_state == SupportState.VERIFIED_GROUNDED_DERIVATION
    assert report.initial_evidence_ids == (initial[0].packet.id,)
    assert report.recovered_evidence_ids == ("kohaku:benchmark-paper:section1:paragraph1:sentence1",)
    assert report.retrieval_operations == 1 and report.physical_requests == 0
    assert "r_benchmark_model" in report.rounds[0].progress.source_coverage_improved
    assert "r_benchmark_model" in report.rounds[0].progress.semantic_resolution_improved


@pytest.mark.parametrize("distractor", [
    "Benchmark Y evaluates Model A.",
    "Benchmark X evaluates Model B.",
])
def test_wrong_identity_candidate_anchor_is_not_meaningful_coverage_progress(distractor):
    question = _question()
    requirements = count_contract(question)
    initial = (source_evidence("model-paper", "Model A has 6.1 billion parameters."),)
    calls, retrieve = _fake_retriever(lambda _q, _queries: [source_evidence("distractor", distractor)])
    report = asyncio.run(EvidenceGapRecoveryController().run(
        question, requirements, initial, retriever=retrieve))
    assert len(calls) == 1
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment != EvidenceAssessment.SUPPORTED
    assert get_chain(report.final_coverage, "n_count").support_state != SupportState.VERIFIED_GROUNDED_DERIVATION
    progress = report.rounds[0].progress
    assert progress.source_coverage_count == 0
    assert "r_benchmark_model" in progress.candidate_context_added
    assert progress.candidate_context_count >= 1
    assert report.rounds[0].progress.semantic_resolution_count == 0
    assert report.stop_reason == "NO_COVERAGE_PROGRESS"
    assert report.execution_status == RecoveryExecutionStatus.SUCCESS
    assert report.final_decision.eligible_requirement_ids == ()


def test_same_passage_semantic_pending_does_not_trigger_retrieval():
    question = _question()
    requirements = count_contract(question)
    relation = replace(requirements.relations[0], predicate="analyzes")
    requirements = replace(requirements, target=replace(requirements.target, kind="relationship",
        entity_id=None, quantity_id=None, relation_id=relation.id), facts=(), relations=(relation,),
        numerical_requirements=(), operations=(), comparisons=(), scopes=(),
        table_requirements=(), source_roles=(), dependencies=())
    evidence = (source_evidence("paper", "Benchmark X includes tests involving Model A."),)
    coverage = EvidenceChainAssembler().assemble(question, requirements, evidence)
    assert get_requirement(coverage, relation.id).assessment == EvidenceAssessment.CANDIDATE
    calls, retrieve = _fake_retriever(lambda *_args: pytest.fail("semantic pending must not search"))
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, evidence,
        retriever=retrieve, initial_coverage=coverage))
    assert calls == []
    assert report.final_decision.primary_route == Step3Route.SEMANTIC_INTERPRETATION_PENDING
    assert report.stop_reason == "SEMANTIC_INTERPRETATION_PENDING"


def test_model_unavailable_does_not_hide_a_separately_confirmed_missing_bridge():
    question = _question()
    requirements = count_contract(question)
    # The benchmark-to-model edge has a genuine source gap, while the second
    # relation is present but uses an unreviewed predicate and stays pending.
    relations = (requirements.relations[0], replace(requirements.relations[1], predicate="involves"))
    requirements = replace(requirements, relations=relations, source_roles=())
    initial = (source_evidence("measurement-paper", "Model A involves a parameter count of 6.1 parameters."),)
    assembler = EvidenceChainAssembler()
    before = assembler.assemble(question, requirements, initial)
    pending = get_requirement(before, "r_model_measure")
    assert pending.processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE
    calls, retrieve = _fake_retriever(lambda _q, _queries: [
        source_evidence("bridge-paper", "Benchmark X evaluates Model A.")])
    report = asyncio.run(EvidenceGapRecoveryController(assembler=assembler).run(
        question, requirements, initial, retriever=retrieve, initial_coverage=before))
    assert len(calls) == 1
    assert {query.requirement_ids for query in calls[0][1]} == {("r_benchmark_model",)}
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(report.final_coverage, "r_model_measure").assessment == EvidenceAssessment.CANDIDATE
    assert get_requirement(report.final_coverage, "r_model_measure").processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE
    assert report.final_decision.primary_route == Step3Route.SEMANTIC_INTERPRETATION_PENDING


def test_same_requirement_can_be_semantic_pending_and_source_incomplete():
    question = _question()
    requirements = count_contract(question)
    initial = (
        source_evidence("benchmark-context", "Benchmark X established the evaluation protocol."),
        source_evidence("model-context", "Model A has 6 parameters."),
    )
    assembler = EvidenceChainAssembler()
    before = assembler.assemble(question, requirements, initial)
    relation = get_requirement(before, "r_benchmark_model")
    assert relation.assessment == EvidenceAssessment.CANDIDATE
    assert relation.processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE
    calls, retrieve = _fake_retriever(lambda _q, _queries: [
        source_evidence("bridge-source", "Benchmark X evaluates Model A.")])

    report = asyncio.run(EvidenceGapRecoveryController(assembler=assembler).run(
        question, requirements, initial, retriever=retrieve, initial_coverage=before))

    assert len(calls) == 1
    assert [query.requirement_ids for query in calls[0][1]] == [("r_benchmark_model",)]
    relation_decision = next(row for row in report.rounds[0].decision_before.requirements
                             if row.requirement_id == "r_benchmark_model")
    assert relation_decision.route == Step3Route.RECOVERABLE_EVIDENCE_GAP
    assert relation_decision.channel.value == "INDEX"
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED
    assert report.rounds[0].progress.semantic_resolution_improved == ("r_benchmark_model",)
    assert report.physical_requests == 0


@pytest.mark.parametrize("outcome", [
    ProcessingOutcome.EXTRACTION_FAILED,
    ProcessingOutcome.SOURCE_ANCHOR_INVALID,
    ProcessingOutcome.ASSESSMENT_TIMEOUT,
    ProcessingOutcome.SERIALIZATION_FAILED,
    ProcessingOutcome.CONTEXT_TRUNCATED,
    ProcessingOutcome.INVALID_REQUIREMENTS,
    ProcessingOutcome.ASSESSMENT_FAILED,
])
def test_step2_technical_failure_never_triggers_retrieval(outcome):
    question = _question()
    requirements = count_contract(question)
    coverage = EvidenceChainAssembler().assemble(question, requirements, ())
    coverage = replace(coverage, processing_outcome=outcome,
        requirements=tuple(replace(row, processing_outcome=outcome) for row in coverage.requirements),
        route_for_step3=Step3Route.TECHNICAL_FAILURE)
    calls, retrieve = _fake_retriever(lambda *_args: pytest.fail("technical failure must not search"))
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, (),
        retriever=retrieve, initial_coverage=coverage))
    assert calls == []
    assert report.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE
    assert report.stop_reason == "TECHNICAL_FAILURE_NO_RECOVERY"


def test_unresolved_or_invalid_requirements_do_not_trigger_retrieval():
    question = _question()
    valid = count_contract(question)
    unresolved = replace(valid, runtime_status="unresolved_fallback", interpretation_status="unresolved")
    calls, retrieve = _fake_retriever(lambda *_args: pytest.fail("unresolved contract must not search"))
    report = asyncio.run(EvidenceGapRecoveryController().run(question, unresolved, (), retriever=retrieve))
    assert calls == []
    assert report.final_decision.primary_route == Step3Route.SEMANTIC_INTERPRETATION_PENDING
    invalid = replace(valid, question_sha256="0" * 64)
    bad = asyncio.run(EvidenceGapRecoveryController().run(question, invalid, (), retriever=retrieve))
    assert calls == []
    assert bad.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE
    missing = asyncio.run(EvidenceGapRecoveryController().run(question, None, (), retriever=retrieve))
    assert calls == []
    assert missing.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE


def test_q243_saved_diagnostic_and_ambiguous_identity_are_not_retrieval_targets():
    receipt_path = Path(__file__).parents[1] / "outputs/research/semantic_evidence_program/step2/test_receipts/q243_saved_native_evidence_chain.json"
    prompt_path = Path(__file__).parents[1] / "outputs/research/e2e_evidence_wiring_fix/q243_replayed_prompt.json"
    receipt = json.loads(receipt_path.read_text())
    prompt = json.loads(prompt_path.read_text())
    assert receipt["diagnostics"]["route_for_step3"] == Step3Route.SEMANTIC_INTERPRETATION_PENDING.value
    question = Question.from_dict(prompt["question"])
    requirements = count_contract(question, benchmark="cloud training emissions benchmark",
        model="large language model analyzed", model_identity_status="alias_candidate")
    requirements = replace(requirements, entities=(replace(requirements.entities[0],
        identity_status="ambiguous"), *requirements.entities[1:]))
    calls, retrieve = _fake_retriever(lambda *_args: pytest.fail("ambiguous identity must not search"))
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, (), retriever=retrieve))
    assert calls == []
    assert report.final_decision.primary_route == Step3Route.SEMANTIC_INTERPRETATION_PENDING
    assert report.recovery_query_count == 0


def test_recovery_query_excludes_source_answer_number_and_tracks_identity_constraints():
    question = _question()
    requirements = count_contract(question)
    evidence = (source_evidence("measurement", "Model A has 6.1 billion parameters."),)
    decision = EvidenceGapRecoveryController().decide(question, requirements, evidence,
        EvidenceChainAssembler().assemble(question, requirements, evidence))
    query = next(row.query for row in decision.requirements if row.requirement_id == "r_benchmark_model")
    assert "6.1" not in query.query_text and "billion" not in query.query_text
    assert query.expected_answer_included is False
    assert query.target.entity_ids == ("e_study", "e_model")
    assert query.target.question_sha256 == requirements.question_sha256
    assert query.target.relation_direction == "subject_to_object"
    assert query.target.exact_mentions == ("Benchmark X", "Model A")
    assert query.target.entity_roles == ("benchmark", "model")
    assert query.target.entity_identity_statuses == ("exact_mention", "exact_mention")


def test_query_carries_question_scope_without_guessing_answer_values():
    question = _question()
    requirements = count_contract(question)
    scope = ScopeRequirement("s_benchmark", "benchmark", "Benchmark X", "e_study", True)
    requirements = replace(requirements, scopes=(scope,))
    evidence = (source_evidence("measurement", "Model A has 6 parameters."),)
    decision = EvidenceGapRecoveryController().decide(question, requirements, evidence,
        EvidenceChainAssembler().assemble(question, requirements, evidence))
    query = next(row.query for row in decision.requirements if row.requirement_id == "r_benchmark_model")
    assert "Benchmark X" in query.query_text
    assert query.target.scope_constraints == ("Benchmark X",)
    assert "6" not in query.query_text


def test_retriever_fanout_mismatch_is_technical_not_a_normal_empty_search():
    question = _question()
    requirements = count_contract(question)
    evidence = (source_evidence("measurement", "Model A has 6.1 billion parameters."),)
    calls, retrieve = _fake_retriever(lambda *_args: (), operations=0)
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, evidence,
        retriever=retrieve))
    assert len(calls) == 1
    assert report.execution_status == RecoveryExecutionStatus.RETRIEVAL_FAILED
    assert report.stop_reason == "RETRIEVAL_FANOUT_UNENFORCED"


@pytest.mark.parametrize("hierarchy_reads", [12, 24])
def test_index_hierarchy_reads_are_counted_with_real_adapter_receipt_shape(hierarchy_reads):
    question = _question()
    requirements = count_contract(question)
    initial = (source_evidence("measurement", "Model A has 6 parameters."),)
    bridge = source_evidence("bridge", "Benchmark X evaluates Model A.")
    # Reuse the observed native adapter receipt shape; no live search runs.
    path = Path(__file__).parents[1] / "outputs/research/semantic_evidence_program/step3/test_receipts/final_missing_source_experiment/after.json"
    receipt = json.loads(path.read_text())["report"]["rounds"][0]["receipt"]["index"]
    receipt = {**receipt, "hierarchy_nodes_read": hierarchy_reads}
    async def retrieve(_question, queries):
        return RecoveryBatch(evidence=(bridge,), retrieval_operations=len(queries),
            hierarchy_node_lookups=hierarchy_reads, receipt=receipt)
    report = asyncio.run(EvidenceGapRecoveryController().run(
        question, requirements, initial, retriever=retrieve))
    assert report.execution_status == RecoveryExecutionStatus.SUCCESS
    assert report.hierarchy_node_lookups == hierarchy_reads
    assert report.rounds[0].hierarchy_node_lookups == hierarchy_reads
    assert report.rounds[0].receipt["index"]["hierarchy_nodes_read"] == hierarchy_reads
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED
    assert report.physical_requests == 0


@pytest.mark.parametrize(("hierarchy_reads", "limit"), [(25, 24), (12, 11), (1, 0)])
def test_index_hierarchy_budget_exceed_counts_work_but_rejects_batch(hierarchy_reads, limit):
    question = _question()
    requirements = count_contract(question)
    initial = (source_evidence("measurement", "Model A has 6 parameters."),)
    calls = []
    async def retrieve(_question, queries):
        calls.append(tuple(queries))
        return RecoveryBatch(evidence=(source_evidence("bridge", "Benchmark X evaluates Model A."),),
            retrieval_operations=len(queries), hierarchy_node_lookups=hierarchy_reads)
    limits = RecoveryLimits(max_hierarchy_node_lookups=limit)
    report = asyncio.run(EvidenceGapRecoveryController(limits=limits).run(
        question, requirements, initial, retriever=retrieve))
    assert len(calls) == 1
    assert report.execution_status == RecoveryExecutionStatus.BUDGET_EXHAUSTED
    assert report.stop_reason == "HIERARCHY_NODE_LOOKUP_BUDGET_EXHAUSTED"
    assert report.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE
    assert report.hierarchy_node_lookups == report.rounds[0].hierarchy_node_lookups == hierarchy_reads
    assert report.retrieval_operations == 1
    assert report.recovered_evidence_ids == ()
    assert report.initial_evidence_ids == (initial[0].packet.id,)
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment != EvidenceAssessment.SUPPORTED


def test_failed_index_batch_still_counts_completed_hierarchy_reads():
    question = _question()
    initial = (source_evidence("measurement", "Model A has 6 parameters."),)
    async def retrieve(_question, queries):
        return RecoveryBatch(retrieval_operations=len(queries), hierarchy_node_lookups=12,
            execution_status=RecoveryExecutionStatus.RETRIEVAL_FAILED,
            error_class="FixtureFailure", error_reason="Failure after native context expansion")
    report = asyncio.run(EvidenceGapRecoveryController().run(
        question, count_contract(question), initial, retriever=retrieve))
    assert report.execution_status == RecoveryExecutionStatus.RETRIEVAL_FAILED
    assert report.hierarchy_node_lookups == report.rounds[0].hierarchy_node_lookups == 12
    assert report.recovered_evidence_ids == ()
    assert report.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE


def test_retrieval_timeout_is_technical_and_operation_count_is_explicitly_incomplete():
    question = _question()
    requirements = count_contract(question)
    evidence = (source_evidence("measurement", "Model A has 6 parameters."),)
    calls = []
    async def timeout(_question, queries):
        calls.append(tuple(queries))
        raise TimeoutError("fixture timeout")
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, evidence,
        retriever=timeout))
    assert len(calls) == 1
    assert report.execution_status == RecoveryExecutionStatus.RETRIEVAL_TIMEOUT
    assert report.final_decision.primary_route == Step3Route.TECHNICAL_FAILURE
    assert report.operation_count_complete is False
    assert report.physical_request_count_complete is False
    assert report.final_coverage.requirements


def test_same_source_text_with_distinct_native_node_ids_is_preserved():
    question = _question()
    requirements = count_contract(question)
    text = "Benchmark X evaluates Model A."
    first = source_evidence("benchmark-paper", text, node_id="benchmark-paper:section1:sentence1")
    second = source_evidence("benchmark-paper", text, node_id="benchmark-paper:section1:paragraph1")
    evidence = (first, second, source_evidence("measurement", "Model A has 6 parameters."))
    calls, retrieve = _fake_retriever(lambda *_args: pytest.fail("complete evidence must not retrieve"))
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, evidence,
        retriever=retrieve))
    assert calls == []
    assert len(report.initial_evidence_ids) == 3
    assert len(set(report.initial_evidence_ids)) == 3
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED


def test_retrieved_duplicate_node_is_not_recounted_as_coverage_progress():
    question = _question()
    requirements = count_contract(question)
    original = source_evidence("measurement", "Model A has 6 parameters.")
    calls, retrieve = _fake_retriever(lambda *_args: [original])
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, (original,),
        retriever=retrieve))
    assert len(calls) == 1
    assert report.nodes_new == 0
    assert any(item["reason"] == "duplicate_node_identity" for item in report.nodes_rejected)
    assert report.recovered_evidence_ids == ()


def test_invalid_recovered_source_anchor_stops_without_losing_original_evidence():
    question = _question()
    requirements = count_contract(question)
    original = source_evidence("measurement", "Model A has 6.1 billion parameters.")
    invalid = replace(source_evidence("bad-anchor", "Benchmark X evaluates Model A."),
                      source_identity_verified=False)
    calls, retrieve = _fake_retriever(lambda *_args: [invalid])
    report = asyncio.run(EvidenceGapRecoveryController().run(question, requirements, (original,),
        retriever=retrieve))
    assert len(calls) == 1
    assert report.execution_status == RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID
    assert report.stop_reason.startswith("SOURCE_ANCHOR_INVALID")
    assert report.initial_evidence_ids == (original.packet.id,)
    assert report.recovered_evidence_ids == ()
    assert get_requirement(report.final_coverage, "r_benchmark_model").assessment != EvidenceAssessment.SUPPORTED


def test_query_and_recovery_budgets_are_bounded_and_reported():
    question = _question()
    requirements = count_contract(question)
    original = source_evidence("measurement", "Model A has 6.1 billion parameters.")
    limits = RecoveryLimits(max_rounds=1, max_queries_per_round=1, max_total_queries=1,
        max_retrieval_operations=1, max_new_nodes=1, max_new_characters=256,
        max_total_packets=2, max_total_characters=240_000)
    calls, retrieve = _fake_retriever(lambda _q, _queries: [
        source_evidence("bridge", "Benchmark X evaluates Model A.")])
    report = asyncio.run(EvidenceGapRecoveryController(limits=limits).run(
        question, requirements, (original,), retriever=retrieve))
    assert len(calls) == 1
    assert report.recovery_query_count == 1
    assert report.retrieval_operations == 1
    assert report.nodes_new <= 1
    assert report.rounds[0].nodes_new == 1
    assert report.stop_reason == "NO_RECOVERY_NEEDED"


def _faithful_table_packet(doc_id="table-paper", page=3, *, column_header="Parameters"):
    text = f"Model\t{column_header}\nModel A\t6.1 parameters"
    header_end = text.index("\n")
    row_start = header_end + 1
    header = ["Model", column_header]
    row = ["Model A", "6.1 parameters"]
    table = {"faithful_cell_grid": True, "identity_columns": [0], "footnotes": [],
        "header": {"cells": header, "cell_spans": [
            {"start": 0, "end": 5}, {"start": 6, "end": header_end}]},
        "rows": [{"cells": row, "start": row_start, "end": len(text),
            "text": text[row_start:], "cell_spans": [
                {"start": row_start, "end": row_start + 7},
                {"start": row_start + 8, "end": len(text)}]}]}
    return source_evidence(doc_id, text, page=page,
        node_id=f"{doc_id}:section2:paragraph2:sentence1", table=table,
        source_kind="original_pdf_native_table").packet


def _table_contract(question):
    requirements = count_contract(question)
    return replace(requirements, table_requirements=(TableRequirement(
        "t_model_parameters", "e_model", "model", "parameters", "parameter count", None, True),))


def test_canonical_page_context_adapter_recovers_missing_table_structure(monkeypatch):
    from wattbot.kohaku_production import KohakuWattBot

    question = _question()
    requirements = _table_contract(question)
    original = source_evidence("table-paper", "Table 4: Model A parameter results.", page=3,
        source_kind="original_pdf_native_table", table={"faithful_cell_grid": False})
    digest = original.packet.source_sha256
    recovered_packet = _faithful_table_packet()
    assert recovered_packet.source_sha256 == digest
    lookup = []

    class Corpus:
        documents = {"table-paper": {"source_sha256": digest}}
        def recover_tables(self, doc_id, page, *, geometry_adapter=False):
            assert geometry_adapter is True
            lookup.append((doc_id, page))
            return [recovered_packet]

    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.evidence_gap_recovery_enabled = True
    bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController()
    bot.evidence_gap_retriever = None
    bot.evidence_gap_local_recoverer = None
    bot.last_kohaku_evidence = (original,)
    bot.corpus = Corpus()
    bot.pipeline = None
    before = EvidenceChainAssembler().assemble(question, requirements, (original,))

    report = asyncio.run(bot.recover_evidence_gaps(question, requirements, {}, before))

    assert lookup == [("table-paper", 3)]
    assert report["page_lookups"] == 1
    assert report["recovered_evidence_ids"] == [recovered_packet.id]
    edge = next(row for row in report["final_coverage"]["requirements"]
        if row["requirement_id"] == "t_model_parameters")
    assert edge["assessment"] == EvidenceAssessment.SUPPORTED.value
    assert edge["support_anchors"][0]["doc_id"] == "table-paper"
    assert edge["support_anchors"][0]["page"] == 3


def test_wrong_page_from_local_context_adapter_is_technical_and_not_recovery():
    from wattbot.kohaku_production import KohakuWattBot

    question = _question()
    requirements = _table_contract(question)
    original = source_evidence("table-paper", "Table 4: Model A parameter results.", page=3,
        source_kind="original_pdf_native_table", table={"faithful_cell_grid": False})
    digest = original.packet.source_sha256
    wrong = _faithful_table_packet(page=4)

    class Corpus:
        documents = {"table-paper": {"source_sha256": digest}}
        def recover_tables(self, _doc_id, _page, *, geometry_adapter=False):
            assert geometry_adapter is True
            return [wrong]

    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.evidence_gap_recovery_enabled = True
    bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController()
    bot.evidence_gap_retriever = None
    bot.evidence_gap_local_recoverer = None
    bot.last_kohaku_evidence = (original,)
    bot.corpus = Corpus()
    bot.pipeline = None
    before = EvidenceChainAssembler().assemble(question, requirements, (original,))
    report = asyncio.run(bot.recover_evidence_gaps(question, requirements, {}, before))
    assert report["execution_status"] == RecoveryExecutionStatus.SOURCE_ANCHOR_INVALID.value
    assert report["page_lookups"] == 1
    assert report["recovered_evidence_ids"] == []
    assert report["initial_evidence_ids"] == [original.packet.id]


def test_wrong_table_header_is_rejected_even_on_expected_source_page():
    from wattbot.kohaku_production import KohakuWattBot

    question = _question()
    requirements = _table_contract(question)
    original = source_evidence("table-paper", "Table 4: Model A parameter results.", page=3,
        source_kind="original_pdf_native_table", table={"faithful_cell_grid": False})
    digest = original.packet.source_sha256
    wrong = _faithful_table_packet(column_header="Energy")
    class Corpus:
        documents = {"table-paper": {"source_sha256": digest}}
        def recover_tables(self, _doc_id, _page): return [wrong]
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.evidence_gap_recovery_enabled = True
    bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController()
    bot.evidence_gap_retriever = None; bot.evidence_gap_local_recoverer = None
    bot.last_kohaku_evidence = (original,); bot.corpus = Corpus(); bot.pipeline = None
    report = asyncio.run(bot.recover_evidence_gaps(question, requirements, {},
        EvidenceChainAssembler().assemble(question, requirements, (original,))))
    table_row = next(row for row in report["final_coverage"]["requirements"]
        if row["requirement_id"] == "t_model_parameters")
    assert table_row["assessment"] != EvidenceAssessment.SUPPORTED.value
    assert report["page_lookups"] == 1


def test_already_present_faithful_page_context_causes_zero_local_lookups():
    from wattbot.kohaku_production import KohakuWattBot

    question = _question()
    requirements = _table_contract(question)
    packet = _faithful_table_packet()
    evidence = source_evidence("table-paper", packet.text, page=3,
        node_id=packet.chunk_id, table=packet.table, source_kind=packet.source_kind)
    digest = evidence.packet.source_sha256
    class Corpus:
        documents = {"table-paper": {"source_sha256": digest}}
        def recover_tables(self, *_args, **_kwargs): pytest.fail("retained table context must not be re-read")
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.evidence_gap_recovery_enabled = True
    bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController()
    bot.evidence_gap_retriever = None; bot.evidence_gap_local_recoverer = None
    bot.last_kohaku_evidence = (evidence,); bot.corpus = Corpus(); bot.pipeline = None
    report = asyncio.run(bot.recover_evidence_gaps(question, requirements, {},
        EvidenceChainAssembler().assemble(question, requirements, (evidence,))))
    assert report["page_lookups"] == 0
    assert report["recovered_evidence_ids"] == []
    table_row = next(row for row in report["final_coverage"]["requirements"]
        if row["requirement_id"] == "t_model_parameters")
    assert table_row["assessment"] == EvidenceAssessment.SUPPORTED.value


def test_canonical_answer_path_keeps_recovery_opt_in_and_diagnostic_only(monkeypatch):
    from wattbot import kohaku_live
    from wattbot.kohaku_production import KohakuWattBot

    question = _question()
    requirements = count_contract(question)
    source = source_evidence("answer-paper", "Model A has 6.1 billion parameters.", page=7)
    digest = source.packet.source_sha256
    native = {"id": question.id, "status": "answer", "submission": {
        "id": question.id, "answer_value": "6.1", "answer_unit": "parameters",
        "ref_id": '["answer-paper"]', "explanation": "Offline source-faithful fixture."},
        "evidence": [{"doc_id": source.packet.doc_id, "node_id": source.packet.chunk_id,
            "text": source.packet.text, "page": source.packet.page,
            "metadata": {"document_id": source.packet.doc_id, "page": source.packet.page,
                "source_sha256": digest, "section_id": "section1",
                "paragraph_id": "answer-paper:section1:paragraph1"}}]}

    class Budget:
        calls = []
        def begin(self, _identifier): pass

    class Corpus:
        documents = {"answer-paper": {"source_sha256": digest}}

    proof_inputs = []
    bridge_calls, retriever = _fake_retriever(lambda *_args: [
        source_evidence("bridge-paper", "Benchmark X evaluates Model A.")])

    async def invoke(enabled):
        bot = KohakuWattBot.__new__(KohakuWattBot)
        bot._answer_lock = asyncio.Lock()
        bot.root = Path("."); bot.reference = Path("."); bot.index = Path(".")
        bot.budget = Budget(); bot.limits = SimpleNamespace()
        bot.native_budget = Budget(); bot.head = "source_bound_scientific"; bot.scientific_tag = "offline"
        bot.module = object(); bot.pipeline = object(); bot.diagnostics = None
        bot.question_requirement_planning = False; bot.requirement_planner = None
        bot.semantic_evidence_chains_enabled = enabled
        bot.evidence_gap_recovery_enabled = enabled
        bot.evidence_gap_recovery_controller = EvidenceGapRecoveryController()
        bot.evidence_gap_retriever = retriever if enabled else None
        bot.evidence_gap_local_recoverer = None
        bot.semantic_relation_assessor = None; bot.corpus = Corpus()
        bot.last_semantic_evidence_coverage = None; bot.last_kohaku_evidence = ()
        bot.evidence_selection = False; bot.source_span_selection = False
        bot.evidence_ordering = False; bot.question_page_recovery = False
        bot.scope_operand_selection = False; bot.operand_query_fallback = False
        bot.source_operand_verification = False; bot.table_geometry_adapter = False
        async def fake_answer(*_args): return dict(native)
        monkeypatch.setattr(kohaku_live, "answer", fake_answer)
        async def capture_proof_input(_question, record):
            proof_inputs.append(copy.deepcopy(record["evidence"]))
            return record, []
        bot.refine_native = capture_proof_input
        result = await bot.answer(question, question_requirements=requirements)
        return result

    off_result = asyncio.run(invoke(False))
    on_result = asyncio.run(invoke(True))
    assert off_result["submission"] == on_result["submission"] == native["submission"]
    assert "evidence_gap_recovery" not in off_result
    assert on_result["evidence_gap_recovery"]["retrieval_operations"] == 1
    assert on_result["evidence_gap_recovery"]["physical_requests"] == 0
    assert len(bridge_calls) == 1
    assert proof_inputs == [native["evidence"], native["evidence"]]
    assert on_result["native_evidence"] == off_result["native_evidence"]
    for profile in ("baseline", "control", "candidate"):
        settings = json.loads((Path(__file__).parents[1] / "configs/inference" / f"{profile}.json").read_text())
        assert settings["evidence_gap_recovery_enabled"] is False


def test_bare_numeric_scale_is_candidate_not_a_crash_or_unit_proof():
    question = _question()
    requirements = count_contract(question)
    evidence = (source_evidence("measurement", "Model A has a parameter count of 6.1 billion."),)
    result = EvidenceChainAssembler().assemble(question, requirements, evidence)
    numeric = get_requirement(result, "n_count")
    assert numeric.processing_outcome == ProcessingOutcome.SUCCESS
    assert numeric.assessment != EvidenceAssessment.SUPPORTED
