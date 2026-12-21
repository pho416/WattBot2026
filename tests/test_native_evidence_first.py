"""Focused offline coverage for opt-in native evidence/prompt variants."""
import asyncio
from dataclasses import dataclass
import json
import sys
import types
from types import SimpleNamespace
from pathlib import Path

from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_live import answer, render_source_locator_context
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.native.submission_run import canonical_profile
import pytest


ROOT = Path(__file__).resolve().parents[1]


@dataclass
class FakeAnswer:
    answer_value: str
    ref_id: list[str]
    explanation: str
    answer: str


class FakePipeline:
    def __init__(self, mode):
        self._wattbot_native_context_mode = mode
        self._chat = SimpleNamespace(complete=self.complete)
        self.complete_calls = []
        self.run_qa_calls = []
        self.retrieve_calls = []
        self.retrieval = SimpleNamespace(question=['original question'], snippets=[
            SimpleNamespace(node_id='paper:sec2:p4', document_title='paper', score=0.9,
                text='The measured value was up to 12 MWh.',
                metadata={'document_id': 'paper', 'page': 4, 'section_id': 'paper:sec2',
                    'attachment_type': 'text', 'source_sha256': 'a' * 64})],
            matches=[SimpleNamespace(node=SimpleNamespace(node_id='paper:sec2:p4'))])

    async def complete(self, prompt, *, system_prompt=None):
        self.complete_calls.append((prompt, system_prompt))
        return json.dumps({'explanation': 'Source states the bound.', 'answer': '12',
            'answer_value': '12', 'ref_id': ['paper']})

    async def retrieve(self, question):
        self.retrieve_calls.append(question)
        return self.retrieval

    async def run_qa(self, question, **kwargs):
        self.run_qa_calls.append((question, kwargs))
        return SimpleNamespace(answer=FakeAnswer('12', ['paper'],
                'Source states the bound.', '12'), retrieval=self.retrieval,
            raw_response=json.dumps({'answer_value':'12','ref_id':['paper'],'explanation':'ok'}),
            prompt='BASELINE PROMPT')

    def _parse_structured_response(self, raw):
        value = json.loads(raw)
        return FakeAnswer(value['answer_value'], value['ref_id'], value['explanation'],
            value.get('answer', value['answer_value']))


MODULE = SimpleNamespace(ANSWER_SYSTEM_PROMPT='Use only sources.',
    USER_PROMPT_TEMPLATE='Additional info: {additional_info_json}\nQuestion: {question}\nContext:\n{context}')


def test_locator_context_adds_only_existing_identity_and_preserves_source_text():
    pipeline = FakePipeline('source_locators_v1')
    snippet = pipeline.retrieval.snippets[0]
    rendered = render_source_locator_context([snippet])
    assert '[ref_id=paper page=4 node=paper:sec2:p4 section=paper:sec2 content_type=text]' in rendered
    assert snippet.text.strip() in rendered
    assert snippet.metadata['source_sha256'] == 'a' * 64


def test_evidence_variant_retrieves_once_and_records_prompt_visibility_without_mutating_text():
    pipeline = FakePipeline('source_locators_v1')
    question = Question('q1', 'What is the upper value?', 'MWh')
    result = asyncio.run(answer(MODULE, pipeline, question))
    prompt, system = pipeline.complete_calls[0]
    assert pipeline.retrieve_calls == [question.question]
    assert pipeline.run_qa_calls == []
    assert '[ref_id=paper page=4 node=paper:sec2:p4 section=paper:sec2 content_type=text]' in prompt
    assert 'The measured value was up to 12 MWh.' in prompt
    assert system == MODULE.ANSWER_SYSTEM_PROMPT
    assert result['native_evidence_trace']['snippets'][0]['original_text_in_prompt'] is True
    assert result['native_evidence_trace']['snippets'][0]['truncated'] is False
    assert result['native_evidence_trace']['reranked_match_ids'] == ['paper:sec2:p4']
    assert result['native_evidence_trace']['context_snippet_ids'] == ['paper:sec2:p4']
    assert result['native_evidence_trace']['excluded_context_snippet_ids'] == []
    assert pipeline.retrieval.snippets[0].text == 'The measured value was up to 12 MWh.'
    assert result['submission']['answer_value'] == '12'
    assert result['submission']['ref_id'] == '["paper"]'


def test_three_ablation_arms_reuse_one_frozen_retrieval(monkeypatch):
    class PromptTemplate:
        def __init__(self, *, system_prompt, user_template, additional_info):
            self.user_template = user_template
            self.additional_info = additional_info

        def render(self, *, question, snippets):
            context = '\n---\n'.join(
                '[ref_id=' + str(s.metadata.get('document_id', 'unknown')) + '] ' + s.text.strip()
                for s in snippets)
            return self.user_template.format(question=question, context=context,
                additional_info_json=json.dumps(self.additional_info, ensure_ascii=False),
                additional_info=self.additional_info)

    kohakurag = types.ModuleType('kohakurag')
    kohakurag_pipeline = types.ModuleType('kohakurag.pipeline')
    kohakurag_pipeline.PromptTemplate = PromptTemplate
    kohakurag_pipeline.format_snippets = lambda snippets: '\n---\n'.join(
        '[ref_id=' + str(s.metadata.get('document_id', 'unknown')) + '] ' + s.text.strip()
        for s in snippets)
    monkeypatch.setitem(sys.modules, 'kohakurag', kohakurag)
    monkeypatch.setitem(sys.modules, 'kohakurag.pipeline', kohakurag_pipeline)

    question = Question('q1', 'What is the upper value?', 'MWh')
    retrieval = FakePipeline('baseline').retrieval
    a = FakePipeline('baseline')
    b = FakePipeline('source_locators_v1')
    c = FakePipeline('source_locators_v1')
    asyncio.run(answer(MODULE, a, question, retrieval_override=retrieval))
    asyncio.run(answer(MODULE, b, question, retrieval_override=retrieval))
    asyncio.run(answer(MODULE, c, question, task_contract='Use the minimal answer slot.',
        retrieval_override=retrieval))
    a_prompt = a.complete_calls[0][0]
    b_prompt = b.complete_calls[0][0]
    c_prompt = c.complete_calls[0][0]
    assert '[ref_id=paper] The measured value was up to 12 MWh.' in a_prompt
    assert '[ref_id=paper page=4 node=paper:sec2:p4 section=paper:sec2 content_type=text]' in b_prompt
    assert 'The measured value was up to 12 MWh.' in b_prompt
    assert b_prompt == c_prompt
    assert a.retrieve_calls == b.retrieve_calls == c.retrieve_calls == []
    assert a.run_qa_calls == b.run_qa_calls == c.run_qa_calls == []


def test_prompt_variant_changes_system_guidance_not_retrieval_or_evidence_text():
    question = Question('q1', 'What is the upper value?', 'MWh')
    evidence_only = FakePipeline('source_locators_v1')
    prompted = FakePipeline('source_locators_v1')
    contract = ('Answer the requested slot only. Preserve qualifiers and answer only relations supported by context.')
    asyncio.run(answer(MODULE, evidence_only, question))
    asyncio.run(answer(MODULE, prompted, question, task_contract=contract))
    assert evidence_only.complete_calls[0][0] == prompted.complete_calls[0][0]
    assert evidence_only.complete_calls[0][1] == MODULE.ANSWER_SYSTEM_PROMPT
    assert prompted.complete_calls[0][1] == MODULE.ANSWER_SYSTEM_PROMPT + '\n\nTask serialization contract: ' + contract
    assert evidence_only.retrieve_calls == prompted.retrieve_calls == [question.question]


def test_unmodified_baseline_mode_keeps_original_kohaku_run_qa_path():
    pipeline = FakePipeline('baseline')
    question = Question('q1', 'What is the upper value?', 'MWh')
    result = asyncio.run(answer(MODULE, pipeline, question))
    assert pipeline.run_qa_calls == [(question.question, {
        'system_prompt': 'Use only sources.', 'user_template': MODULE.USER_PROMPT_TEMPLATE,
        'additional_info': {'answer_unit': 'MWh'}})]
    assert pipeline.retrieve_calls == []
    assert pipeline.complete_calls == []
    assert result['prompt'] == 'BASELINE PROMPT'


def test_new_profiles_are_opt_in_and_existing_native_first_configuration_is_unchanged():
    _, original, _ = canonical_profile(ROOT, 'native_first_proof_on_abstention')
    _, evidence, _ = canonical_profile(ROOT, 'native_evidence_v1')
    _, prompted, _ = canonical_profile(ROOT, 'native_evidence_prompt_v1')
    assert original.get('native_evidence_context_version', 'baseline') == 'baseline'
    assert original.get('native_question_prompt_version', 'baseline') == 'baseline'
    assert evidence['native_evidence_context_version'] == 'source_locators_v1'
    assert evidence['native_question_prompt_version'] == 'baseline'
    assert prompted['native_evidence_context_version'] == 'source_locators_v1'
    assert prompted['native_question_prompt_version'] == 'answer_slot_alignment_v1'
    for config in (original, evidence, prompted):
        assert config['native_first_proof_on_abstention_enabled'] is True
        assert config['features']['source_operand_verification'] is False
        assert config['preserve_categorical_scope_fallback'] is False


def test_native_first_router_still_selects_only_valid_native_or_explicit_abstention():
    question = Question('q1', 'What is the value?', 'MWh')
    accepted = {'status': 'answer', 'submission': {
        'id': 'q1', 'answer_value': '12', 'answer_unit': 'MWh',
        'ref_id': '["paper"]', 'explanation': 'Source-backed native answer.'}}
    abstained = {'status': 'abstain', 'submission': {
        'id': 'q1', 'answer_value': 'is_blank', 'answer_unit': 'MWh',
        'ref_id': 'is_blank', 'explanation': 'No answer.'}}
    assert KohakuWattBot._native_first_uses_native(question, accepted) is True
    assert KohakuWattBot._native_first_uses_native(question, abstained) is False
    with pytest.raises(ContractError, match='Malformed native'):
        KohakuWattBot._native_first_uses_native(question, {**accepted, 'status': 'unknown'})
