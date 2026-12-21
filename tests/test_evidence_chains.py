"""Step 2 source-chain tests; injected semantic responses test only the adapter protocol."""
import asyncio
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.contracts import ContractError, EvidencePacket, Question, SourceSpan
from wattbot.evidence.chains import EvidenceAssessment, EvidenceChainAssembler, KohakuEvidence, ProcessingOutcome, SourceHierarchy, SourceContextState, Step3Route, SupportState, canonical_kohaku_evidence, serialize_coverage_diagnostics
from wattbot.evidence.question_requirements import parse_requirement_response
from wattbot.evidence.question_requirements import QuestionRequirementPlanner


def count_contract(question, *, benchmark="Benchmark X", model="Model A", unit="parameters",
                   model_identity_status="exact_mention"):
    raw = {
        "schema_version": 1, "answer_type": "scalar",
        "target": {"kind": "quantity", "description": "parameter count", "entity_id": None,
                   "quantity_id": "n_count", "relation_id": None},
        "entities": [
            {"id": "e_study", "mention": benchmark, "role": "benchmark", "identity_status": "exact_mention", "candidate_mentions": []},
            {"id": "e_model", "mention": model, "role": "model", "identity_status": model_identity_status, "candidate_mentions": []},
            {"id": "e_measure", "mention": "parameter count", "role": "measurement", "identity_status": "exact_mention", "candidate_mentions": []},
        ],
        "facts": [{"id": "f_count", "about_entity_id": "e_measure", "attribute": "parameter count", "value_type": "numeric", "required": True}],
        "relations": [
            {"id": "r_benchmark_model", "subject_entity_id": "e_study", "predicate": "evaluates", "object_entity_id": "e_model", "required": True, "interpretation": "resolved"},
            {"id": "r_model_measure", "subject_entity_id": "e_model", "predicate": "has_measurement", "object_entity_id": "e_measure", "required": True, "interpretation": "resolved"},
        ],
        "numerical_requirements": [{"id": "n_count", "about_entity_id": "e_model", "measure": "parameter count", "role": "answer", "requested_unit": unit, "input_unit_candidates": [], "unit_dimension": "count", "required": True}],
        "operations": [], "comparisons": [], "scopes": [], "table_requirements": [],
        "source_roles": [
            {"id": "sr_benchmark", "role": "benchmark-to-model relationship source", "requirement_ids": ["r_benchmark_model"], "source_kind": "benchmark_definition", "required": True},
            {"id": "sr_measurement", "role": "original model measurement source", "requirement_ids": ["r_model_measure", "f_count", "n_count"], "source_kind": "measurement_result", "required": True},
        ],
        "dependencies": [
            {"id": "d1", "prerequisite_id": "r_benchmark_model", "dependent_id": "r_model_measure", "rationale": "Resolve the benchmark model first."},
            {"id": "d2", "prerequisite_id": "r_model_measure", "dependent_id": "f_count", "rationale": "Resolve the measurement identity."},
            {"id": "d3", "prerequisite_id": "f_count", "dependent_id": "n_count", "rationale": "The numeric target is the model count fact."},
        ],
        "interpretation_status": "resolved", "uncertainty_notes": [],
    }
    return parse_requirement_response(raw, question)


def source_evidence(doc_id, text, *, page=1, node_id=None, metadata=None, table=None,
                    source_kind="native_kohaku_context", verified=True, slots=()):
    node_id = node_id or f"{doc_id}:section1:paragraph1:sentence1"
    source_hash = hashlib.sha256(doc_id.encode()).hexdigest()
    packet = EvidencePacket(f"kohaku:{node_id}", doc_id, node_id, page, source_hash, text,
        [SourceSpan(0, len(text), text)], ["section1", "paragraph1"],
        source_kind=source_kind, table=table, slots=list(slots))
    hierarchy_data = {"document_id": doc_id, "section_id": "section1", "paragraph_id": f"{doc_id}:section1:paragraph1",
                      "sentence_index": 0, **(metadata or {})}
    return KohakuEvidence(packet, SourceHierarchy.from_metadata(hierarchy_data), 1, verified)


def get_requirement(diagnostic, identifier):
    return next(row for row in diagnostic.requirements if row.requirement_id == identifier)


def get_chain(diagnostic, terminal):
    return next(row for row in diagnostic.chains if row.terminal_requirement_id == terminal)


def test_explicit_two_document_chain_retains_directed_edges_and_exact_anchors():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    evidence = [
        source_evidence("study-paper", "Benchmark X evaluates Model A.", page=3,
                        metadata={"parent_id": "study-paper:section1"}),
        source_evidence("model-paper", "Model A has 6.1 billion parameters.", page=7,
                        metadata={"parent_id": "model-paper:section2", "child_ids": ["model-paper:section2:paragraph1:sentence2"]}),
    ]
    result = EvidenceChainAssembler().assemble(question, contract, evidence)
    assert get_requirement(result, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "r_benchmark_model").support_state == SupportState.EXPLICIT_TEXTUAL_SUPPORT
    assert get_requirement(result, "r_model_measure").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_count").assessment == EvidenceAssessment.SUPPORTED
    chain = get_chain(result, "n_count")
    assert chain.support_state == SupportState.VERIFIED_GROUNDED_DERIVATION
    assert chain.directed_edges == (("e_study", "evaluates", "e_model"),
                                    ("e_model", "has_measurement", "e_measure"))
    assert chain.bridge_entity_ids == ("e_study", "e_model", "e_measure")
    assert [(a.doc_id, a.page, a.quote) for a in get_requirement(result, "r_benchmark_model").support_anchors] == [
        ("study-paper", 3, "Benchmark X evaluates Model A.")]
    count_anchor = get_requirement(result, "n_count").support_anchors[0]
    assert (count_anchor.doc_id, count_anchor.page, count_anchor.quote) == (
        "model-paper", 7, "Model A has 6.1 billion parameters.")
    assert count_anchor.start == 0 and count_anchor.end == len(count_anchor.quote)
    assert count_anchor.coordinate_space == "evidence_packet_unicode_codepoint_offsets"
    assert result.processing_outcome == ProcessingOutcome.SUCCESS


@pytest.mark.parametrize("wrong_context", [
    ["Benchmark X evaluates Model A.", "Model B has 6.1 billion parameters."],
    ["Benchmark Y evaluates Model A.", "Model A has 6.1 billion parameters."],
    ["Benchmark X evaluates Model B.", "Model A has 6.1 billion parameters."],
])
def test_wrong_model_benchmark_or_study_counterfactual_never_completes_chain(wrong_context):
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    result = EvidenceChainAssembler().assemble(question, contract,
        [source_evidence(f"paper-{index}", text, page=index + 1) for index, text in enumerate(wrong_context)])
    assert get_chain(result, "n_count").support_state != SupportState.VERIFIED_GROUNDED_DERIVATION
    assert not (get_requirement(result, "r_benchmark_model").assessment == EvidenceAssessment.SUPPORTED and
                get_requirement(result, "r_model_measure").assessment == EvidenceAssessment.SUPPORTED and
                get_requirement(result, "n_count").assessment == EvidenceAssessment.SUPPORTED)


def test_same_value_in_other_sources_does_not_support_wrong_model_or_study_link():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, count_contract(question), [
        source_evidence("paper-b", "Model B has 6.1 billion parameters."),
        source_evidence("paper-y", "Benchmark Y evaluates Model A."),
    ])
    assert get_requirement(result, "n_count").assessment != EvidenceAssessment.SUPPORTED
    assert get_chain(result, "n_count").support_state != SupportState.VERIFIED_GROUNDED_DERIVATION


def test_missing_benchmark_bridge_is_a_recoverable_gap_even_when_value_is_present():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, count_contract(question), [
        source_evidence("measure-paper", "Model A has 6.1 billion parameters.")])
    assert get_requirement(result, "n_count").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "r_benchmark_model").assessment == EvidenceAssessment.CANDIDATE
    assert get_requirement(result, "r_benchmark_model").support_state == SupportState.CANDIDATE
    assert get_chain(result, "n_count").support_state == SupportState.UNRESOLVED
    assert result.route_for_step3 == Step3Route.SEMANTIC_INTERPRETATION_PENDING


@pytest.mark.parametrize(("text", "supported"), [
    ("Model A would require 1287 MWh of electricity.", True),
    ("Model B would require 1287 MWh of electricity.", False),
])
def test_explicit_requires_measurement_frame_binds_model_unit_and_wrong_entity(text, supported):
    question = Question("q_synthetic", "For Model A, what electricity use is reported?", "MWh")
    raw = {"schema_version": 1, "answer_type": "scalar",
        "target": {"kind": "quantity", "description": "electricity use", "entity_id": None,
                   "quantity_id": "n_energy", "relation_id": None},
        "entities": [
            {"id": "e_model", "mention": "Model A", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
            {"id": "e_energy", "mention": "electricity", "role": "measurement", "identity_status": "exact_mention", "candidate_mentions": []}],
        "facts": [{"id": "f_energy", "about_entity_id": "e_energy", "attribute": "electricity", "value_type": "numeric", "required": True}],
        "relations": [{"id": "r_energy", "subject_entity_id": "e_model", "predicate": "requires",
                       "object_entity_id": "e_energy", "required": True, "interpretation": "resolved"}],
        "numerical_requirements": [{"id": "n_energy", "about_entity_id": "e_model", "measure": "electricity",
            "role": "answer", "requested_unit": "MWh", "input_unit_candidates": [], "unit_dimension": "energy", "required": True}],
        "operations": [], "comparisons": [], "scopes": [], "table_requirements": [], "source_roles": [],
        "dependencies": [{"id": "d_energy", "prerequisite_id": "r_energy", "dependent_id": "n_energy",
                          "rationale": "Bind the model requirement before the numeric source span."}],
        "interpretation_status": "resolved", "uncertainty_notes": []}
    result = EvidenceChainAssembler().assemble(question, parse_requirement_response(raw, question), [
        source_evidence("energy", text)])
    relation = get_requirement(result, "r_energy")
    numeric = get_requirement(result, "n_energy")
    assert (relation.assessment == EvidenceAssessment.SUPPORTED) is supported
    assert (numeric.assessment == EvidenceAssessment.SUPPORTED) is supported


def test_explicit_negation_and_alternative_support_are_both_retained():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, count_contract(question), [
        source_evidence("positive", "Benchmark X evaluates Model A."),
        source_evidence("negative", "Benchmark X did not evaluate Model A.")])
    edge = get_requirement(result, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.UNRESOLVED
    assert [anchor.doc_id for anchor in edge.support_anchors] == ["positive"]
    assert [anchor.doc_id for anchor in edge.contradictory_anchors] == ["negative"]
    assert result.route_for_step3 == Step3Route.CONTRADICTORY_EVIDENCE


def test_passive_relation_preserves_requested_direction():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, count_contract(question), [
        source_evidence("passive", "Model A was evaluated on Benchmark X.")])
    edge = get_requirement(result, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.SUPPORTED
    assert edge.support_anchors[0].quote == "Model A was evaluated on Benchmark X."


def test_reversed_active_relation_does_not_support_requested_benchmark_to_model_edge():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, count_contract(question), [
        source_evidence("reversed", "Model A evaluates Benchmark X."),
        source_evidence("measurement", "Model A has 6 parameters.")])
    edge = get_requirement(result, "r_benchmark_model")
    assert edge.assessment != EvidenceAssessment.SUPPORTED
    assert edge.support_state != SupportState.EXPLICIT_TEXTUAL_SUPPORT
    assert get_chain(result, "n_count").support_state != SupportState.VERIFIED_GROUNDED_DERIVATION
    assert get_chain(result, "n_count").directed_edges[0] == ("e_study", "evaluates", "e_model")


def test_ambiguous_model_identity_enters_source_binding_assessment_but_not_support():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")

    class NeverCalled:
        def __init__(self): self.request = None
        def assess(self, request):
            self.request = request
            raise TimeoutError("no provider dispatch in this contract test")

    assessor = NeverCalled()
    result = EvidenceChainAssembler(semantic_assessor=assessor).assemble(
        question, count_contract(question, model_identity_status="alias_candidate"), [
            source_evidence("explicit-looking", "Benchmark X evaluates Model A.")])
    edge = get_requirement(result, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.UNASSESSED
    assert edge.processing_outcome == ProcessingOutcome.ASSESSMENT_TIMEOUT
    assert edge.support_state == SupportState.UNRESOLVED
    assert result.route_for_step3 == Step3Route.TECHNICAL_FAILURE
    assert assessor.request["endpoint_binding_requirements"][0]["id"] == "e_model"
    assert edge.assessment != EvidenceAssessment.SUPPORTED


def test_partially_resolved_contract_assesses_only_resolved_requirement_rows():
    from dataclasses import replace
    question = Question("q_partial", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    first, second = contract.relations
    partial = replace(contract, interpretation_status="partially_resolved",
        relations=(replace(first, interpretation="ambiguous"), second))
    evidence = [source_evidence("paper", "Benchmark X evaluates Model A. Model A has 6.1 billion parameters.")]

    class NoSemanticCall:
        def assess(self, _request):
            pytest.fail("An ambiguous relation must stay unresolved, not enter semantic verification")

    result = EvidenceChainAssembler(semantic_assessor=NoSemanticCall()).assemble(question, partial, evidence)
    assert result.processing_outcome == ProcessingOutcome.SUCCESS
    assert result.requirements_status == "partially_resolved"
    assert get_requirement(result, first.id).assessment == EvidenceAssessment.UNASSESSED
    assert get_requirement(result, second.id).assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_count").assessment == EvidenceAssessment.SUPPORTED
    assert result.assessment != EvidenceAssessment.SUPPORTED


class FixtureSemanticAssessor:
    """Synthetic output proves only adapter/schema behavior, never semantic accuracy."""
    def __init__(self, verdict="supported", *, forged_quote=False, wrong_direction=False):
        self.verdict, self.forged_quote, self.wrong_direction = verdict, forged_quote, wrong_direction
        self.requests = []

    def assess(self, request):
        self.requests.append(request)
        rel = request["relationship_requirement"]
        source = request["evidence"][0]
        quote = source["text"]
        return {"schema_version": 1, "requirement_id": rel["id"], "verdict": self.verdict,
            "direction": "object_to_subject" if self.wrong_direction else rel["direction"],
            "relation_interpretation": "resolved",
            "entity_bindings": [],
            "source_anchors": [] if self.verdict == "unresolved" else [{
                "evidence_id": source["evidence_id"], "start": 0, "end": len(quote),
                "quote": quote + (" forged" if self.forged_quote else "")}],
            "explanation": "Fixture response only; no real semantic inference was run."}


# Keep adapter tests on an unreviewed frame. The old "underwent evaluation in"
# phrase now has a deterministic rule and cannot force assessor execution.
SEMANTIC_ONLY_SOURCE = "Model A was subjected to assessment using Benchmark X."


def test_paraphrase_candidate_is_fixture_assessed_only_with_exact_anchored_response():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    evidence = [source_evidence("paraphrase", SEMANTIC_ONLY_SOURCE)]
    pending = EvidenceChainAssembler().assemble(question, contract, evidence)
    assert get_requirement(pending, "r_benchmark_model").assessment == EvidenceAssessment.CANDIDATE
    assert get_requirement(pending, "r_benchmark_model").processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE
    assessor = FixtureSemanticAssessor()
    fixture_result = EvidenceChainAssembler(semantic_assessor=assessor).assemble(question, contract, evidence)
    edge = get_requirement(fixture_result, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.SUPPORTED
    assert edge.support_anchors[0].quote == evidence[0].packet.text
    assert assessor.requests[0]["relationship_requirement"]["direction"] == "subject_to_object"
    assert fixture_result.semantic_runtime == "INJECTED_ASSESSOR"


@pytest.mark.parametrize("assessor", [
    FixtureSemanticAssessor(forged_quote=True),
    FixtureSemanticAssessor(wrong_direction=True),
])
def test_semantic_assessor_forged_quote_or_direction_is_technical_not_support(assessor):
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    evidence = [source_evidence("paraphrase", SEMANTIC_ONLY_SOURCE)]
    result = EvidenceChainAssembler(semantic_assessor=assessor).assemble(question, count_contract(question), evidence)
    edge = get_requirement(result, "r_benchmark_model")
    assert assessor.requests, "The semantic adapter must be exercised"
    assert edge.assessment == EvidenceAssessment.UNASSESSED
    expected = ProcessingOutcome.SERIALIZATION_FAILED if assessor.wrong_direction else ProcessingOutcome.SOURCE_ANCHOR_INVALID
    assert edge.processing_outcome == expected
    assert result.route_for_step3 == Step3Route.TECHNICAL_FAILURE


def test_semantic_timeout_does_not_become_missing_evidence():
    class Timeout:
        def assess(self, _request): raise TimeoutError("fixture timeout")
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    result = EvidenceChainAssembler(semantic_assessor=Timeout()).assemble(question, count_contract(question), [
        source_evidence("paraphrase", SEMANTIC_ONLY_SOURCE)])
    edge = get_requirement(result, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.UNASSESSED
    assert edge.processing_outcome == ProcessingOutcome.ASSESSMENT_TIMEOUT
    assert result.route_for_step3 == Step3Route.TECHNICAL_FAILURE


def test_no_contract_and_unresolved_semantic_runtime_are_unassessed_not_missing_proof():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    evidence = [source_evidence("explicit", "Benchmark X evaluates Model A.")]
    no_contract = EvidenceChainAssembler().assemble(question, None, evidence)
    assert no_contract.assessment == EvidenceAssessment.UNASSESSED
    assert no_contract.processing_outcome == ProcessingOutcome.REQUIREMENTS_UNAVAILABLE
    assert no_contract.route_for_step3 == Step3Route.SEMANTIC_INTERPRETATION_PENDING
    unresolved = QuestionRequirementPlanner(None).plan(question)
    model_missing = EvidenceChainAssembler().assemble(question, unresolved, evidence)
    assert model_missing.assessment == EvidenceAssessment.UNASSESSED
    assert model_missing.processing_outcome == ProcessingOutcome.MODEL_UNAVAILABLE
    assert model_missing.route_for_step3 == Step3Route.SEMANTIC_INTERPRETATION_PENDING


def _base_for_unresolved():
    return {"schema_version": 1, "answer_type": "unknown",
        "target": {"kind": "unknown", "description": "unresolved", "entity_id": None, "quantity_id": None, "relation_id": None},
        "entities": [], "facts": [], "relations": [], "numerical_requirements": [], "operations": [],
        "comparisons": [], "scopes": [], "table_requirements": [], "source_roles": [], "dependencies": [],
        "interpretation_status": "unresolved", "uncertainty_notes": ["Question could not be interpreted."]}


def test_extraction_failure_invalid_span_and_unverified_provenance_are_technical():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    extraction = EvidenceChainAssembler().assemble(question, contract, [object()])
    assert extraction.processing_outcome == ProcessingOutcome.EXTRACTION_FAILED
    assert extraction.route_for_step3 == Step3Route.TECHNICAL_FAILURE
    invalid_span = source_evidence("span", "Benchmark X evaluates Model A.")
    invalid_span.packet.spans = [SourceSpan(0, 6, "forged")]
    invalid = EvidenceChainAssembler().assemble(question, contract, [invalid_span])
    assert invalid.processing_outcome == ProcessingOutcome.SOURCE_ANCHOR_INVALID
    assert invalid.assessment == EvidenceAssessment.UNASSESSED
    unverified = EvidenceChainAssembler().assemble(question, contract, [
        source_evidence("unverified", "Benchmark X evaluates Model A.", verified=False)])
    assert unverified.processing_outcome == ProcessingOutcome.SOURCE_ANCHOR_INVALID
    assert all(row.assessment == EvidenceAssessment.UNASSESSED for row in unverified.requirements)


def _table_evidence(*, column="Parameter count", cell="6 parameters", faithful=True):
    header_line = f"Model | {column}\n"
    row_line = f"Model A | {cell}\n"
    text = header_line + row_line
    h0, h1 = 0, len("Model | ")
    row_start = len(header_line)
    cell_start = row_start + len("Model A | ")
    table = {"faithful_cell_grid": faithful, "identity_columns": [0],
        "header": {"cells": ["Model", column], "cell_spans": [
            {"start": h0, "end": len("Model")}, {"start": h1, "end": h1 + len(column)}]},
        "rows": [{"cells": ["Model A", cell], "text": row_line, "start": row_start,
            "end": row_start + len(row_line), "cell_spans": [
                {"start": row_start, "end": row_start + len("Model A")},
                {"start": cell_start, "end": cell_start + len(cell)}]}], "footnotes": []}
    return source_evidence("table", text, source_kind="original_pdf_geometry_table", table=table)


def table_contract(question, *, column_role="parameter count", requested_unit="parameters"):
    raw = _base_response_for_table()
    raw["numerical_requirements"] = [{"id": "n_table", "about_entity_id": "e_model", "measure": "parameter count",
        "role": "answer", "requested_unit": requested_unit, "input_unit_candidates": [],
        "unit_dimension": "count" if requested_unit == "parameters" else "energy", "required": True}]
    raw["table_requirements"] = [{"id": "t_table", "entity_id": "e_model", "row_role": "model identity",
        "column_role": column_role, "value_role": "number and unit", "scope_id": None, "required": True}]
    raw["target"] = {"kind": "quantity", "description": "parameter count", "entity_id": None,
        "quantity_id": "n_table", "relation_id": None}
    return parse_requirement_response(raw, question)


def _base_response_for_table():
    return {"schema_version": 1, "answer_type": "scalar",
        "target": {"kind": "unknown", "description": "table quantity", "entity_id": None, "quantity_id": None, "relation_id": None},
        "entities": [{"id": "e_model", "mention": "Model A", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []}],
        "facts": [], "relations": [], "numerical_requirements": [], "operations": [], "comparisons": [],
        "scopes": [], "table_requirements": [], "source_roles": [], "dependencies": [],
        "interpretation_status": "resolved", "uncertainty_notes": []}


def test_faithful_table_cell_preserves_all_headers_row_and_offsets():
    question = Question("q_synthetic", "Using the table, what parameter count belongs to Model A?", "parameters")
    evidence = _table_evidence()
    result = EvidenceChainAssembler().assemble(question, table_contract(question), [evidence])
    assert get_requirement(result, "t_table").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_table").assessment == EvidenceAssessment.SUPPORTED
    anchor = get_requirement(result, "n_table").support_anchors[0]
    assert anchor.table_context["all_column_headers"] == ["Model", "Parameter count"]
    assert anchor.table_context["row_header_cells"] == ["Model A"]
    assert anchor.table_context["value_cell"] == "6 parameters"
    assert evidence.packet.text[anchor.start:anchor.end] == anchor.quote


@pytest.mark.parametrize("evidence", [_table_evidence(column="GPU count"),
                                      _table_evidence(faithful=False)])
def test_wrong_missing_or_unfaithful_table_header_or_unit_never_supports(evidence):
    question = Question("q_synthetic", "Using the table, what parameter count belongs to Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, table_contract(question), [evidence])
    assert get_requirement(result, "t_table").assessment != EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_table").assessment != EvidenceAssessment.SUPPORTED


def test_wrong_unit_inside_correct_table_cell_does_not_support_numeric_requirement():
    question = Question("q_synthetic", "Using the table, what parameter count belongs to Model A?", "parameters")
    result = EvidenceChainAssembler().assemble(question, table_contract(question), [_table_evidence(cell="6 MW")])
    assert get_requirement(result, "t_table").assessment != EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_table").assessment != EvidenceAssessment.SUPPORTED


def _training_emissions_table(caption, footnote_text=None):
    model, header, value = "BLOOM", "Metric tons carbon dioxide equivalent (tCO2e)", "50.5a"
    header_line = f"Model | {header}\n"
    row_line = f"{model} | {value}\n"
    text = header_line + row_line
    first_sep = len("Model | ")
    row_start = len(header_line)
    value_start = row_start + len(model) + len(" | ")
    footnote = {"marker": "a"}
    if footnote_text:
        footnote["original_quote"] = "a" + footnote_text
    table = {"faithful_cell_grid": True, "identity_columns": [0], "footnotes": [footnote],
        "header": {"cells": ["Model", header], "cell_spans": [
            {"start": 0, "end": len("Model")},
            {"start": first_sep, "end": first_sep + len(header)}]},
        "rows": [{"cells": [model, value], "text": row_line, "start": row_start,
            "end": row_start + len(row_line), "cell_spans": [
                {"start": row_start, "end": row_start + len(model)},
                {"start": value_start, "end": value_start + len(value)}]}]}
    evidence = source_evidence("training-emissions-table", text, source_kind="original_pdf_geometry_table", table=table)
    evidence.packet.caption = caption
    return evidence


def _training_emissions_table_contract(question):
    raw = _base_response_for_table()
    raw["numerical_requirements"] = [{"id": "n_bloom", "about_entity_id": "e_model",
        "measure": "reported training emissions", "role": "operand", "requested_unit": "",
        "input_unit_candidates": ["tCO2eq", "tonnes CO2e"],
        "unit_dimension": "mass of CO2 equivalent", "required": True}]
    raw["table_requirements"] = [{"id": "t_bloom", "entity_id": "e_model",
        "row_role": "model identity", "column_role": "reported training emissions metric",
        "value_role": "training emissions value", "scope_id": None, "required": True}]
    raw["entities"][0]["mention"] = "BLOOM"
    raw["target"] = {"kind": "quantity", "description": "reported training emissions",
        "entity_id": None, "quantity_id": "n_bloom", "relation_id": None}
    return parse_requirement_response(raw, question)


def test_training_emissions_table_binds_caption_scope_header_unit_and_footnote():
    question = Question("q_synthetic", "What training emissions were reported for BLOOM?", "tCO2e")
    contract = _training_emissions_table_contract(question)
    evidence = _training_emissions_table("Reported energy consumption and carbon emissions for the training of selected models")
    result = EvidenceChainAssembler().assemble(question, contract, [evidence])
    table = get_requirement(result, "t_bloom")
    numeric = get_requirement(result, "n_bloom")
    assert table.assessment == EvidenceAssessment.SUPPORTED
    assert numeric.assessment == EvidenceAssessment.SUPPORTED
    anchor = numeric.support_anchors[0]
    assert anchor.table_context["column_header"] == "Metric tons carbon dioxide equivalent (tCO2e)"
    assert anchor.table_context["value_cell"] == "50.5a"
    assert evidence.packet.text[anchor.start:anchor.end] == anchor.quote


@pytest.mark.parametrize("caption", [
    "Reported carbon emissions during inference of selected models",
    "Energy consumption for the training of selected models",
])
def test_training_emissions_table_does_not_infer_scope_from_unit_header_alone(caption):
    question = Question("q_synthetic", "What training emissions were reported for BLOOM?", "tCO2e")
    result = EvidenceChainAssembler().assemble(question, _training_emissions_table_contract(question),
        [_training_emissions_table(caption)])
    assert get_requirement(result, "t_bloom").assessment != EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_bloom").assessment != EvidenceAssessment.SUPPORTED


def test_authenticated_footnote_broadens_training_boundary_and_blocks_operand_support():
    question = Question("q_synthetic", "What training emissions were reported for BLOOM?", "tCO2e")
    evidence = _training_emissions_table(
        "Reported energy consumption and carbon emissions for the training of selected models",
        "This amount accounts for all processes from equipment manufacturing to energy-based operational consumption.")
    result = EvidenceChainAssembler().assemble(question, _training_emissions_table_contract(question), [evidence])
    table = get_requirement(result, "t_bloom")
    numeric = get_requirement(result, "n_bloom")
    assert table.assessment == EvidenceAssessment.CANDIDATE
    assert numeric.assessment != EvidenceAssessment.SUPPORTED
    anchor = table.candidate_anchors[0]
    assert anchor.table_context["scope_compatible"] is False
    assert "manufacturing and operational/lifecycle" in table.reason
    assert evidence.packet.text[anchor.start:anchor.end] == anchor.quote


def test_cross_document_numeric_operands_ground_only_when_each_model_unit_is_bound():
    question = Question("q_synthetic", "What is the ratio of Model A to Model B parameter counts?", "ratio")
    raw = {"schema_version": 1, "answer_type": "comparison",
        "target": {"kind": "quantity", "description": "ratio", "entity_id": None, "quantity_id": "n_ratio", "relation_id": None},
        "entities": [
            {"id": "e_a", "mention": "Model A", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []},
            {"id": "e_b", "mention": "Model B", "role": "model", "identity_status": "exact_mention", "candidate_mentions": []}],
        "facts": [], "relations": [], "numerical_requirements": [
            {"id": "n_a", "about_entity_id": "e_a", "measure": "parameter count", "role": "operand", "requested_unit": "ratio", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
            {"id": "n_b", "about_entity_id": "e_b", "measure": "parameter count", "role": "operand", "requested_unit": "ratio", "input_unit_candidates": ["parameters"], "unit_dimension": "count", "required": True},
            {"id": "n_ratio", "about_entity_id": None, "measure": "ratio of parameter counts", "role": "answer", "requested_unit": "ratio", "input_unit_candidates": [], "unit_dimension": "dimensionless", "required": True}],
        "operations": [{"id": "op_ratio", "operator": "ratio", "operand_ids": ["n_a", "n_b"], "output_requirement_id": "n_ratio"}],
        "comparisons": [{"id": "cmp_ratio", "left_requirement_id": "n_a", "right_requirement_id": "n_b", "comparison_operator": "ratio_of", "requested_output": "Model A divided by Model B"}],
        "scopes": [], "table_requirements": [], "source_roles": [], "dependencies": [],
        "interpretation_status": "resolved", "uncertainty_notes": []}
    contract = parse_requirement_response(raw, question)
    evidence = [source_evidence("paper-a", "Model A has 10 parameters."),
                source_evidence("paper-b", "Model B has 5 parameters.")]
    result = EvidenceChainAssembler().assemble(question, contract, evidence)
    assert get_requirement(result, "n_a").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_b").assessment == EvidenceAssessment.SUPPORTED
    assert get_requirement(result, "n_ratio").support_state == SupportState.VERIFIED_GROUNDED_DERIVATION
    assert {anchor.doc_id for anchor in get_chain(result, "n_ratio").anchors} == {"paper-a", "paper-b"}
    missing_operand = EvidenceChainAssembler().assemble(question, contract, evidence[:1])
    assert get_requirement(missing_operand, "n_ratio").assessment != EvidenceAssessment.SUPPORTED
    assert missing_operand.route_for_step3 == Step3Route.RECOVERABLE_EVIDENCE_GAP


def test_reordered_passages_keep_same_chain_support_and_all_source_alternatives():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    evidence = [source_evidence("study", "Benchmark X evaluates Model A."),
                source_evidence("measurement", "Model A has 6.1 billion parameters.")]
    a = EvidenceChainAssembler().assemble(question, contract, evidence)
    b = EvidenceChainAssembler().assemble(question, contract, list(reversed(evidence)))
    assert get_chain(a, "n_count").support_state == get_chain(b, "n_count").support_state
    assert {(x.doc_id, x.quote) for x in get_chain(a, "n_count").anchors} == {
        (x.doc_id, x.quote) for x in get_chain(b, "n_count").anchors}


def test_hierarchy_fields_are_preserved_but_never_inferred_when_absent():
    present = source_evidence("hierarchy", "Benchmark X evaluates Model A.", metadata={
        "parent_id": "hierarchy:section1", "child_ids": ["hierarchy:section1:paragraph1:sentence2"],
        "paragraph_char_start": 12, "paragraph_char_end": 44})
    anchor = get_requirement(EvidenceChainAssembler().assemble(
        Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters"),
        count_contract(Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")),
        [present]), "r_benchmark_model").support_anchors[0]
    assert anchor.hierarchy.parent_id == "hierarchy:section1"
    assert anchor.hierarchy.child_ids == ("hierarchy:section1:paragraph1:sentence2",)
    assert anchor.hierarchy.paragraph_char_start == 12
    absent = source_evidence("no-hierarchy", "Benchmark X evaluates Model A.", metadata={"section_id": "sec-only"})
    result = EvidenceChainAssembler().assemble(
        Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters"),
        count_contract(Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")),
        [absent])
    assert result.hierarchy_unavailable_packet_ids == (absent.packet.id,)
    assert get_requirement(result, "r_benchmark_model").support_anchors[0].hierarchy.parent_id is None


def test_step2_context_and_serialization_saturation_fail_closed():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    saturated = EvidenceChainAssembler(max_chars=20).assemble(question, contract,
        [source_evidence("large", "Benchmark X evaluates Model A.")])
    assert saturated.processing_outcome == ProcessingOutcome.CONTEXT_TRUNCATED
    assert saturated.assessment == EvidenceAssessment.UNASSESSED
    assert saturated.route_for_step3 == Step3Route.TECHNICAL_FAILURE
    explicit = EvidenceChainAssembler().assemble(question, contract,
        [source_evidence("one", "Benchmark X evaluates Model A.")])
    bounded = serialize_coverage_diagnostics(explicit, max_bytes=512)
    assert bounded["assessment"] == EvidenceAssessment.UNASSESSED.value
    assert bounded["route_for_step3"] == Step3Route.TECHNICAL_FAILURE.value
    assert bounded["processing_outcome"] in {ProcessingOutcome.CONTEXT_TRUNCATED.value,
                                              ProcessingOutcome.SERIALIZATION_FAILED.value}


def test_nonserializable_assessor_context_and_diagnostics_are_technical_failures():
    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")

    class NeverCalled:
        def assess(self, _request): pytest.fail("Invalid request serialization must stop before assessment")

    opaque_table = source_evidence("opaque-table", SEMANTIC_ONLY_SOURCE,
        source_kind="original_pdf_native_table", table={"untrusted": object()})
    assessment = EvidenceChainAssembler(semantic_assessor=NeverCalled()).assemble(
        question, count_contract(question), [opaque_table])
    edge = get_requirement(assessment, "r_benchmark_model")
    assert edge.assessment == EvidenceAssessment.UNASSESSED
    assert edge.processing_outcome == ProcessingOutcome.SERIALIZATION_FAILED
    assert assessment.route_for_step3 == Step3Route.TECHNICAL_FAILURE

    valid = source_evidence("opaque-bbox", "Benchmark X evaluates Model A.")
    valid.packet.bboxes = [object()]
    supported = EvidenceChainAssembler().assemble(question, count_contract(question), [valid])
    receipt = serialize_coverage_diagnostics(supported)
    assert receipt["assessment"] == EvidenceAssessment.UNASSESSED.value
    assert receipt["processing_outcome"] == ProcessingOutcome.SERIALIZATION_FAILED.value
    assert receipt["route_for_step3"] == Step3Route.TECHNICAL_FAILURE.value


def test_canonical_packet_conversion_preserves_distinct_nodes_same_text_and_actual_metadata():
    text = "Benchmark X evaluates Model A."
    digest = hashlib.sha256(b"canonical-paper").hexdigest()
    corpus = SimpleNamespace(documents={"canonical-paper": {"source_sha256": digest}})
    record = {"evidence": [
        {"doc_id": "canonical-paper", "node_id": "canonical-paper:sec1:p1", "text": text, "page": 2,
         "metadata": {"document_id": "canonical-paper", "page": 2, "source_sha256": digest,
                      "section_id": "sec1", "paragraph_id": "canonical-paper:sec1:p1", "parent_id": "canonical-paper:sec1"}},
        {"doc_id": "canonical-paper", "node_id": "canonical-paper:sec1:p1:s1", "text": text, "page": 2,
         "metadata": {"document_id": "canonical-paper", "page": 2, "source_sha256": digest,
                      "section_id": "sec1", "paragraph_id": "canonical-paper:sec1:p1", "sentence_index": 0,
                      "parent_id": "canonical-paper:sec1:p1", "child_ids": ["canonical-paper:sec1:p1:s2"]}},
    ]}
    evidence = canonical_kohaku_evidence(record, corpus)
    assert len(evidence) == 2
    assert evidence[0].packet.text == evidence[1].packet.text
    assert evidence[0].packet.id != evidence[1].packet.id
    assert evidence[1].hierarchy.parent_id == "canonical-paper:sec1:p1"
    assert evidence[1].hierarchy.child_ids == ("canonical-paper:sec1:p1:s2",)
    assert all(item.source_identity_verified for item in evidence)


def test_canonical_evidence_rejects_document_hash_page_or_hierarchy_mismatch():
    digest = hashlib.sha256(b"canonical-paper").hexdigest()
    corpus = SimpleNamespace(documents={"canonical-paper": {"source_sha256": digest}})
    base = {"doc_id": "canonical-paper", "node_id": "canonical-paper:sec1:p1:s1",
            "text": "Source statement.", "page": 2,
            "metadata": {"document_id": "canonical-paper", "page": 2,
                         "source_sha256": "0" * 64, "section_id": "sec1"}}
    with pytest.raises(ContractError, match="SHA-256"):
        canonical_kohaku_evidence({"evidence": [base]}, corpus)
    bad_page = {**base, "metadata": {"document_id": "canonical-paper", "page": 3}}
    with pytest.raises(ContractError, match="page"):
        canonical_kohaku_evidence({"evidence": [bad_page]}, corpus)


def test_canonical_kohaku_runtime_runs_step2_only_when_enabled_and_keeps_result(monkeypatch):
    from wattbot.native import kohaku_live
    from wattbot.native.kohaku_production import KohakuWattBot

    question = Question("q_synthetic", "For Benchmark X, what parameter count was reported for Model A?", "parameters")
    contract = count_contract(question)
    pdf_hash = hashlib.sha256(b"canonical-paper").hexdigest()
    native = {"id": question.id, "status": "answer", "submission": {
        "id": question.id, "answer_value": "6", "answer_unit": question.answer_unit,
        "ref_id": '["canonical-paper"]', "explanation": "Existing canonical native answer."},
        "evidence": [
            {"doc_id": "canonical-paper", "node_id": "canonical-paper:sec1:p1:s1",
             "text": "Benchmark X evaluates Model A.", "page": 3,
             "metadata": {"document_id": "canonical-paper", "page": 3, "source_sha256": pdf_hash,
                          "section_id": "sec1", "paragraph_id": "canonical-paper:sec1:p1",
                          "parent_id": "canonical-paper:sec1:p1"}},
            {"doc_id": "canonical-paper", "node_id": "canonical-paper:sec2:p2:s1",
             "text": "Model A has 6 parameters.", "page": 7,
             "metadata": {"document_id": "canonical-paper", "page": 7, "source_sha256": pdf_hash,
                          "section_id": "sec2", "paragraph_id": "canonical-paper:sec2:p2",
                          "parent_id": "canonical-paper:sec2:p2"}}]}

    class Budget:
        def __init__(self): self.calls = []
        def begin(self, _id): pass
    class FixtureProofCompletion:
        def __init__(self): self.requests = []; self.calls = []
        def __call__(self, system, prompt):
            self.requests.append((system, prompt))
            return {"content": json.dumps({
                "status": "answer", "answer_type": "scalar",
                "facts": [{"id": "f1", "evidence_id": "kohaku:canonical-paper:sec2:p2:s1",
                           "lines": [1, 1], "value": "6", "unit": "parameters",
                           "scope_rationale": "The cited line names Model A and its parameter count."}],
                "expression": {"fact": "f1"}, "explanation": "The original line reports 6 parameters."}),
                "response_id": "offline-fixture"}

    completions = []
    async def invoke(enabled, requirements=contract, *, answer_head="source_bound_scientific"):
        bot = KohakuWattBot.__new__(KohakuWattBot)
        bot._answer_lock = asyncio.Lock(); bot.root = Path("."); bot.reference = Path("."); bot.index = Path(".")
        bot.budget = Budget(); bot.limits = ModelLimit("example/model", "0.1", "0.1", 4096)
        bot.native_budget = Budget(); bot.head = answer_head; bot.scientific_tag = "test"
        bot.module = None; bot.pipeline = None
        bot.question_requirement_planning = False; bot.requirement_planner = None; bot.last_question_requirements = None
        bot.semantic_evidence_chains_enabled = enabled; bot.semantic_relation_assessor = None
        bot.evidence_selection = False; bot.source_span_selection = False; bot.evidence_ordering = False
        bot.question_page_recovery = False; bot.scope_operand_selection = False; bot.operand_query_fallback = False
        bot.source_operand_verification = False; bot.table_geometry_adapter = False
        bot.diagnostics = None; bot._table_cache = {}
        bot.corpus = SimpleNamespace(documents={"canonical-paper": {"source_sha256": pdf_hash}})
        monkeypatch.setattr(kohaku_live, "pipeline", lambda *_args: (object(), object()))
        async def fake_answer(*_args): return copy.deepcopy(native)
        monkeypatch.setattr(kohaku_live, "answer", fake_answer)
        completion = FixtureProofCompletion(); completions.append(completion)
        async def source_bound_refine(q, record):
            # Exercise the actual canonical refine_native -> native_packets ->
            # scientific.refine -> evaluate_proof path with an offline response.
            return await KohakuWattBot.refine_native(bot, q, record, complete=completion)
        bot.refine_native = source_bound_refine
        return await bot.answer(question, question_requirements=requirements)
    off_result = asyncio.run(invoke(False))
    on_result = asyncio.run(invoke(True))
    missing_contract_result = asyncio.run(invoke(True, None, answer_head="native"))
    assert off_result["submission"] == on_result["submission"]
    assert off_result["submission"]["answer_value"] == "6"
    assert off_result["submission"]["ref_id"] == '["canonical-paper"]'
    assert off_result["verification"] == on_result["verification"]
    assert off_result["proof_attempts"] == on_result["proof_attempts"]
    assert len(completions) == 3 and completions[0].requests == completions[1].requests
    assert completions[2].requests == []
    assert missing_contract_result["submission"] == native["submission"]
    assert missing_contract_result["status"] == "answer"
    assert missing_contract_result["semantic_evidence_chains"]["assessment"] == EvidenceAssessment.UNASSESSED.value
    assert missing_contract_result["semantic_evidence_chains"]["processing_outcome"] == ProcessingOutcome.REQUIREMENTS_UNAVAILABLE.value
    assert "semantic_evidence_chains" not in off_result
    assert "question_requirements" not in off_result
    diagnostic = on_result["semantic_evidence_chains"]
    assert diagnostic["requirements_status"] == "resolved"
    assert diagnostic["processing_outcome"] == ProcessingOutcome.SUCCESS.value
    chain = next(item for item in diagnostic["chains"] if item["terminal_requirement_id"] == "n_count")
    assert chain["support_state"] == SupportState.VERIFIED_GROUNDED_DERIVATION.value
    relation = next(item for item in diagnostic["requirements"] if item["requirement_id"] == "r_benchmark_model")
    assert relation["support_anchors"][0]["doc_id"] == "canonical-paper"
    assert relation["support_anchors"][0]["page"] == 3

    # Every shipped canonical profile keeps this independent opt-in OFF.
    for profile in ("baseline", "control", "candidate"):
        config = json.loads((Path(__file__).parents[1] / "configs/inference" / f"{profile}.json").read_text())
        assert config["semantic_evidence_chains_enabled"] is False

