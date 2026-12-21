"""Synthetic production-selection and native transport contracts; no accuracy claim."""
import asyncio
import json
from pathlib import Path

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.native import kohaku_production; from wattbot.retrieval import source_selection
from wattbot.native.kohaku_production import KohakuWattBot, NativeBudget, selected_head


def test_reject_unmeasured_head(tmp_path):
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'primary_backbone': 'kohaku_source_native',
                                 'answer_head': 'source_bound_scientific'}))
    with pytest.raises(ContractError, match='measured retention'):
        selected_head(policy)
    policy.write_text(json.dumps({'primary_backbone': 'kohaku_source_native', 'answer_head': 'native'}))
    assert selected_head(policy) == 'native'


def test_native_exact_replay_and_physical_bounds(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    budget = SharedBudget(tmp_path / 'ledger')
    raw = {'id': 'synthetic', 'usage': {'cost': '0.001'},
           'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    original = budget.call
    paid = []

    def call(*args, **kwargs):
        paid.append(1)
        return original(*args, **kwargs, transport=lambda *unused: raw)

    monkeypatch.setattr(budget, 'call', call)
    adapter = NativeBudget(budget, 'production')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    kwargs = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'planner'}]}
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'ignored-initial-binding', limits, kwargs, pricing_verified=True)
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'ignored-initial-binding', limits, kwargs, pricing_verified=True)
    assert len(paid) == 1 and adapter.calls[0]['replayed']
    adapter.begin('question')
    with pytest.raises(ContractError, match='changed'):
        adapter.call('kohaku_source_native', 'q', limits, dict(kwargs, messages=[{'role': 'user', 'content': 'changed'}]), pricing_verified=True)
    adapter.begin('question')
    adapter.call('kohaku_source_native', 'q', limits, kwargs, pricing_verified=True)
    adapter.call('kohaku_source_native', 'q', limits, dict(kwargs, messages=[{'role': 'user', 'content': 'synthesis'}]), pricing_verified=True)
    with pytest.raises(ContractError, match='bound'):
        adapter.call('kohaku_source_native', 'q', limits, kwargs, pricing_verified=True)


@pytest.mark.parametrize('scope_fallback', [True, False])
def test_proof_rejection_is_independent_of_operand_verifier_and_scope_fallback(tmp_path, monkeypatch, scope_fallback):
    policy = tmp_path / 'proof_only_policy.json'
    policy.write_text(json.dumps({
        'primary_backbone': 'kohaku_source_native',
        'answer_head': 'source_bound_scientific',
        'controlled_experiment': True,
        'source_span_selection': True,
        'source_operand_verification': False,
        'reject_native_fallback': True,
        'preserve_categorical_scope_fallback': scope_fallback,
    }), encoding='utf-8')
    monkeypatch.setattr(kohaku_production, 'selected_head', lambda unused: 'source_bound_scientific')
    root = Path(__file__).resolve().parents[1]
    bot = KohakuWattBot(root, tmp_path, tmp_path, None, None, policy)
    assert bot.source_operand_verification is False
    assert bot.reject_native_fallback is True
    monkeypatch.setattr(kohaku_production, 'native_packets', lambda native, corpus: [])
    monkeypatch.setattr(source_selection, 'evaluate_source_bound', lambda *args: None)
    monkeypatch.setattr(source_selection, 'source_prompt', lambda *args, **kwargs: '{}')

    class RecordedInsufficient:
        calls = []

        def __call__(self, system, prompt):
            return {'content': json.dumps({'status': 'insufficient', 'missing': ['the requested source fact']})}

    question = Question('q-test', 'What value is reported?', 'unit')
    native = {'status': 'answer', 'submission': {
        'id': 'q-test', 'answer_value': '7', 'answer_unit': 'unit', 'ref_id': '["source"]',
        'explanation': 'Unverified native value.'}, 'evidence': []}
    with pytest.raises(EvidenceError) as rejected:
        asyncio.run(bot.refine_native(question, native, complete=RecordedInsufficient(), max_attempts=1))
    assert rejected.value.failure_stage == 'model_reported_insufficient_evidence'
    assert bot.source_operand_verification is False


def test_scope_fallback_is_opt_out_only_for_isolated_proof_profile(monkeypatch):
    question = Question('fixture', 'Which lever did the source address?', 'is_blank')
    native = {'status': 'answer', 'submission': {'id': 'fixture', 'answer_value': 'time of day',
        'answer_unit': 'is_blank', 'ref_id': '["paper"]', 'explanation': 'native'}, 'evidence': []}
    proof = {'status': 'answer', 'answer_type': 'categorical', 'submission': {
        'id': 'fixture', 'answer_value': 'changing the time of day during which the model is run',
        'answer_unit': 'is_blank', 'ref_id': '["paper"]', 'explanation': 'verified proof'},
        'facts': [{'doc_id': 'paper', 'original_quote': 'We address changing the time of day.'}],
        'verification': 'source-bound proof'}

    def result_with_fallback(enabled):
        bot = KohakuWattBot.__new__(KohakuWattBot)
        bot.diagnostics = None
        bot.semantic_proof_integration_enabled = False
        bot.evidence_selection = False
        bot.source_span_selection = False
        bot.evidence_ordering = False
        bot.source_operand_verification = False
        bot.reject_native_fallback = True
        bot.preserve_categorical_scope_fallback = enabled
        bot.native_budget = None
        bot.pipeline = None
        bot.corpus = None
        bot.last_question_requirements = None
        bot.last_semantic_evidence_coverage = None
        bot.last_kohaku_evidence = []
        bot.last_evidence_gap_recovery_report = None
        bot.last_evidence_gap_recovery_controller = None
        bot.last_semantic_proof_receipt = None
        monkeypatch.setattr(kohaku_production, 'native_packets', lambda *_: [])
        monkeypatch.setattr(kohaku_production, 'refine', lambda *_args, **_kwargs: proof)
        monkeypatch.setattr(kohaku_production, 'serialize_runtime_answer', lambda _q, result, **_kw: result)
        result, _ = asyncio.run(bot.refine_native(question, native, complete=type('Complete', (), {'calls': []})()))
        return result

    legacy = result_with_fallback(True)
    isolated = result_with_fallback(False)
    assert legacy['verification'] == 'native_categorical_scope_fallback'
    assert legacy['submission'] == native['submission']
    assert legacy['facts'] == []
    assert isolated['submission'] == proof['submission']
    assert isolated['facts'] == proof['facts']
    assert isolated['verification'] == proof['verification']


def test_scope_fallback_opt_out_requires_controlled_fail_closed_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(kohaku_production, 'selected_head', lambda _path: 'source_bound_scientific')
    policy = tmp_path / 'policy.json'
    valid = {'controlled_experiment': True, 'source_span_selection': True,
        'source_operand_verification': False, 'reject_native_fallback': True,
        'preserve_categorical_scope_fallback': False}
    policy.write_text(json.dumps(valid), encoding='utf-8')
    bot = KohakuWattBot(Path(__file__).resolve().parents[1], tmp_path, tmp_path,
        None, None, policy)
    assert bot.preserve_categorical_scope_fallback is False
    assert bot.reject_native_fallback is True
    policy.write_text(json.dumps(dict(valid, controlled_experiment=False)), encoding='utf-8')
    with pytest.raises(ContractError, match='isolated fail-closed'):
        KohakuWattBot(Path(__file__).resolve().parents[1], tmp_path, tmp_path,
            None, None, policy)
