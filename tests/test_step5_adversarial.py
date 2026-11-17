"""Step 05 adversarial semantic checks with original evaluators and zero model I/O."""
from dataclasses import replace
import pytest

from wattbot.contracts import Question
from wattbot.evidence_chains import EvidenceAssessment, EvidenceChainAssembler, canonical_kohaku_evidence
from wattbot.semantic_proof_integration import prepare_view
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
    from wattbot.question_requirements import ScopeRequirement
    question = Question('scope', 'What is Model A parameter count ' + phrase + '?', 'parameters')
    contract = replace(proof_contract(question), facts=(), relations=(), numerical_requirements=(), dependencies=(),
        scopes=(ScopeRequirement('scope', dimension, phrase, 'e_model', True),))
    coverage = EvidenceChainAssembler().assemble(question, contract, (source_evidence('scope', source),))
    assert (coverage.requirements[0].assessment == EvidenceAssessment.SUPPORTED) is supported
