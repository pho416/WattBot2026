"""Step 05 adversarial semantic checks with original evaluators and zero model I/O."""
from dataclasses import replace
import pytest

from wattbot.contracts import Question
from wattbot.evidence.chains import EvidenceAssessment, EvidenceChainAssembler, canonical_kohaku_evidence
from wattbot.evidence.semantic_navigation import prepare_view
from step5_cases import RELATION_CASES, NUMERIC_CASES
from test_evidence_chains import source_evidence
from test_semantic_proof_integration import proof_contract


def relation_observation(case):
    question, contract, native, corpus = case.inputs()
    evidence = canonical_kohaku_evidence(native, corpus)
    coverage = EvidenceChainAssembler().assemble(question, contract, evidence)
    view, reason = prepare_view(question, contract, coverage, evidence)
    row = next(row for row in coverage.requirements if row.requirement_id == 'relation')
    return row, view, reason, coverage


@pytest.mark.parametrize('case', RELATION_CASES, ids=lambda case: case.name)
def test_relation_counterfactual_admission(case):
    row, view, reason, _ = relation_observation(case)
    assert (view is not None) is case.deterministic_support, (row, reason)
    if case.source_truth is False and case.scope is None:
        assert row.assessment != EvidenceAssessment.SUPPORTED


@pytest.mark.parametrize('name,text,supported', NUMERIC_CASES, ids=[item[0] for item in NUMERIC_CASES])
def test_numeric_requirement_cannot_borrow_other_assertions(name, text, supported):
    question = Question('synthetic_numeric', 'What is the parameter count of Model A?', 'parameters')
    contract = replace(proof_contract(question), facts=(), relations=(), dependencies=())
    evidence = (source_evidence('numeric', text),)
    coverage = EvidenceChainAssembler().assemble(question, contract, evidence)
    row = next(row for row in coverage.requirements if row.requirement_id == 'n_count')
    assert (row.assessment == EvidenceAssessment.SUPPORTED) is supported, row


@pytest.mark.parametrize('dimension,phrase,source,supported', [
    ('time', 'in 2021', 'Model A in 2021 has 6 parameters.', True),
    ('time', 'in 2021', 'Model A in 2020 was compared with Model B in 2021.', False),
    ('population', 'adults', 'Model A for adults has 6 parameters.', True),
    ('population', 'adults', 'Model A for children was compared with Model B for adults.', False),
])
def test_scope_is_bound_to_the_requested_entity_clause(dimension, phrase, source, supported):
    from wattbot.evidence.question_requirements import ScopeRequirement
    question = Question('scope', 'What is Model A parameter count ' + phrase + '?', 'parameters')
    contract = replace(proof_contract(question), facts=(), relations=(), numerical_requirements=(), dependencies=(),
        scopes=(ScopeRequirement('scope', dimension, phrase, 'e_model', True),))
    coverage = EvidenceChainAssembler().assemble(question, contract, (source_evidence('scope', source),))
    assert (coverage.requirements[0].assessment == EvidenceAssessment.SUPPORTED) is supported


@pytest.mark.parametrize('text,supported', [
    ('Model A has 6.1 billion parameters.', True),
    ('Model A has 6e1 parameters.', True),
    ('Model A reports Model B has 6.1 billion parameters.', False),
    ('Model A might have 6.1 billion parameters.', False),
])
def test_decimal_quantity_in_measurement_relation_frame(text, supported):
    question = Question('decimal', 'What is Model A parameter count?', 'parameters')
    contract = proof_contract(question)
    coverage = EvidenceChainAssembler().assemble(question, contract, (source_evidence('decimal', text),))
    row = next(row for row in coverage.requirements if row.requirement_id == 'r_model_measure')
    assert (row.assessment == EvidenceAssessment.SUPPORTED) is supported


@pytest.mark.parametrize('text,supported', [
    ('Model A used 16 GPUs.', True),
    ('Model A did not use 16 GPUs.', False),
    ('Model A reports Model B used 16 GPUs.', False),
])
def test_counted_relation_object_keeps_subject_binding(text, supported):
    from step5_cases import RelationCase
    case = RelationCase('counted', (text,), supported, supported, subject='Model A', object='GPUs', predicate='uses')
    assert (relation_observation(case)[1] is not None) is supported


@pytest.mark.parametrize('text,supported', [
    ('Model A underwent evaluation in Benchmark X.', True),
    ('Benchmark X underwent evaluation in Model A.', False),
    ('Model B underwent evaluation in Benchmark X.', False),
    ('Model A did not undergo evaluation in Benchmark X.', False),
    ('Model A never underwent evaluation in Benchmark X.', False),
    ('Model A might undergo evaluation in Benchmark X.', False),
    ('If Model A underwent evaluation in Benchmark X, results would follow.', False),
    ('Model A was expected to undergo evaluation in Benchmark X.', False),
    ('Model A reports Model B underwent evaluation in Benchmark X.', False),
    ('Did Model A undergo evaluation in Benchmark X?', False),
])
def test_reviewed_nominal_evaluation_frame_preserves_direction_and_assertion(text, supported):
    from step5_cases import RelationCase
    case = RelationCase('nominal_evaluation', (text,), supported, supported)
    assert (relation_observation(case)[1] is not None) is supported
