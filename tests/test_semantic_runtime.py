"""Budget-contract tests for production STEP 01/02 adapters; no provider used."""
import json

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.common import digest
from wattbot.contracts import ContractError, Question
from wattbot.evidence.question_requirements import QuestionRequirementPlanner
from wattbot.evidence.semantic_runtime import BudgetedRequirementCompletion, BudgetedSemanticRelationAssessor
from test_question_requirements import model_count_response


class OfflineJournal:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        self.calls.append((candidate, question_id, limits, kwargs, pricing_verified))
        return {'id': f'response-{len(self.calls)}', 'model': limits.model, 'provider': 'Wafer',
            'usage': {'cost': '0.001'}, 'choices': [{'message': {'content': json.dumps(self.response)},
            'finish_reason': 'stop'}]}


def limits():
    return {'max_request_bytes': 50000, 'max_output_tokens': 2048}


def test_budgeted_planner_runs_existing_typed_contract_and_excludes_question_id():
    question = Question('protected-id-is-not-prompted', 'What parameter count was reported?', 'parameters')
    budget = OfflineJournal(model_count_response(question))
    base = ModelLimit('deepseek/model', '.038', '.5', 1048576, 8192, 512000)
    adapter = BudgetedRequirementCompletion(budget, base, model_limit=limits(), tag='planner',
        max_calls=1, prompt_bytes=32000, max_output_tokens=2048)
    adapter.begin_question(question.id)
    contract = QuestionRequirementPlanner(adapter, model_name=base.model).plan(question)
    assert contract.runtime_status == 'model_response'
    assert contract.response_id == 'response-1'
    assert len(budget.calls) == 1
    candidate, qid, req_limits, kwargs, priced = budget.calls[0]
    assert candidate == 'planner' and qid == question.id and priced is True
    assert kwargs['model'] == base.model and kwargs['temperature'] == 0
    assert kwargs['reasoning'] == {'enabled': False} and kwargs['max_tokens'] == 2048
    assert req_limits.max_request_bytes == 50000
    assert question.id not in json.dumps(kwargs)


def test_semantic_assessor_is_bounded_and_reuses_frozen_model_contract():
    response = {'schema_version': 1, 'requirement_id': 'r1', 'verdict': 'unresolved',
        'direction': 'subject_to_object', 'source_anchors': [], 'explanation': 'Source relation unclear.'}
    budget = OfflineJournal(response)
    base = ModelLimit('deepseek/model', '.038', '.5', 1048576, 8192, 512000)
    spec = {'max_request_bytes': 128000, 'max_output_tokens': 1024}
    adapter = BudgetedSemanticRelationAssessor(budget, base, model_limit=spec, tag='assessor',
        max_calls=2, prompt_bytes=96000, max_output_tokens=1024)
    adapter.begin_question('q1')
    request = {'relationship_requirement': {'id': 'r1'}, 'evidence': []}
    assert adapter.assess(request) == response
    assert budget.calls[0][0] == 'assessor'
    assert budget.calls[0][3]['max_tokens'] == 1024
    assert json.loads(budget.calls[0][3]['messages'][1]['content']) == request
    adapter.assess(request)
    with pytest.raises(ContractError, match='physical call bound'):
        adapter.assess(request)


def test_budgeted_adapter_rejects_prompt_over_bound_before_reservation():
    budget = OfflineJournal({})
    base = ModelLimit('deepseek/model', '.038', '.5', 1048576, 8192, 512000)
    adapter = BudgetedRequirementCompletion(budget, base, model_limit=limits(), tag='planner',
        max_calls=1, prompt_bytes=4, max_output_tokens=2048)
    adapter.begin_question('q1')
    with pytest.raises(ContractError, match='prompt exceeds'):
        adapter('system', 'five!')
    assert budget.calls == []


def test_semantic_request_fingerprint_is_run_scoped_without_changing_prompt():
    base = ModelLimit('deepseek/model', '.038', '.5', 1048576, 8192, 512000)
    hashes = []
    prompts = []
    for run_id in ('run-a-123', 'run-b-456'):
        budget = OfflineJournal(model_count_response(Question('q243', 'How many parameters?', 'parameters')))
        adapter = BudgetedRequirementCompletion(budget, base, model_limit=limits(), tag='planner',
            max_calls=1, prompt_bytes=32000, max_output_tokens=2048, session_id=run_id)
        adapter.begin_question('q243')
        adapter('system', 'question-only prompt')
        kwargs = budget.calls[0][3]
        body, _ = base.request(kwargs)
        hashes.append(digest(body))
        prompts.append(body['messages'])
        assert body['session_id'] == run_id
    assert hashes[0] != hashes[1]
    assert prompts[0] == prompts[1]
