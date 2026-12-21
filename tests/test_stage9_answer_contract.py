"""Stage 9 prompt and serialization contracts; all responses are local mocks."""
import asyncio
import json
from dataclasses import dataclass
from types import SimpleNamespace

from wattbot.contracts import Question
from wattbot.native.kohaku_live import NATIVE_ANSWER_CONTRACT_CLARITY_V1, answer
from wattbot.native.submission_run import stage9_answer_contract_promoted


@dataclass
class MockAnswer:
    answer: str
    answer_value: str
    ref_id: list[str]
    explanation: str


class MockPipeline:
    def __init__(self, snippets):
        self.snippets = snippets
        self.calls = []

    async def run_qa(self, question, *, system_prompt, user_template, additional_info):
        self.calls.append((question, system_prompt, user_template, additional_info))
        raw = json.dumps({'explanation': 'source-supported', 'answer': 'False',
            'answer_value': 'False', 'ref_id': ['source']})
        parsed = MockAnswer(answer='False', answer_value='False',
            ref_id=['source'], explanation='source-supported')
        retrieval = SimpleNamespace(snippets=self.snippets, question=['frozen query'])
        return SimpleNamespace(raw_response=raw, answer=parsed, retrieval=retrieval,
            prompt='same user prompt')


def test_baseline_and_challenger_share_mock_evidence_and_only_system_contract_differs():
    snippet = SimpleNamespace(metadata={'document_id': 'source', 'page': 2},
        node_id='source:p2', text='Source-backed Boolean claim.')
    module = SimpleNamespace(ANSWER_SYSTEM_PROMPT='original system',
        USER_PROMPT_TEMPLATE='original user {question} {context}')
    question = Question('q-test', 'True or False: claim.', 'is_blank')

    baseline_pipeline = MockPipeline([snippet])
    candidate_pipeline = MockPipeline([snippet])
    baseline = asyncio.run(answer(module, baseline_pipeline, question))
    challenger = asyncio.run(answer(module, candidate_pipeline, question,
        task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1))

    base_call = baseline_pipeline.calls[0]
    candidate_call = candidate_pipeline.calls[0]
    assert base_call[0] == candidate_call[0] == question.question
    assert base_call[1] == module.ANSWER_SYSTEM_PROMPT
    assert candidate_call[1] == (module.ANSWER_SYSTEM_PROMPT +
        '\n\nTask serialization contract: ' + NATIVE_ANSWER_CONTRACT_CLARITY_V1)
    assert base_call[2:] == candidate_call[2:]
    assert baseline['evidence'] == challenger['evidence']
    assert baseline['submission']['ref_id'] == challenger['submission']['ref_id']
    assert baseline['submission']['answer_value'] == challenger['submission']['answer_value'] == 'False'
    assert set(baseline) == set(challenger)


def test_promoted_candidate_contract_requires_exact_frozen_manifest_binding(tmp_path):
    import hashlib
    manifest = tmp_path / 'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"schema":1}', encoding='utf-8')
    sha = hashlib.sha256(manifest.read_bytes()).hexdigest()
    policy = {'answer_contract_promotion_manifest_sha256': sha,
        'native_question_prompt_version': 'answer_contract_clarity_v1',
        'native_answer_contract_version': 'clarity_boolean_v1',
        'native_evidence_context_version': 'baseline'}
    assert stage9_answer_contract_promoted(tmp_path, 'candidate', policy)
    assert not stage9_answer_contract_promoted(tmp_path, 'answer_contract_candidate', policy)
    assert not stage9_answer_contract_promoted(tmp_path, 'candidate',
        dict(policy, answer_contract_promotion_manifest_sha256='0' * 64))
    assert not stage9_answer_contract_promoted(tmp_path, 'candidate',
        dict(policy, native_evidence_context_version='source_locators_v1'))
