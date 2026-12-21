import asyncio
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.native.kohaku_recovery import operand_recovery_queries, recover_incomplete, recover_question_pages
from test_question_page_recovery import fixture_store
from test_scientific import packet


QUESTION = Question('synthetic', "How many times greater are the reported training emissions of Example's Atlas2 than those reported for Boreal?", 'multiplier')


def receipts(nodes, identifiers):
    return [{'node_id': identifier, 'doc_id': nodes[identifier].metadata['document_id'],
             'page': nodes[identifier].metadata['page'], 'text': nodes[identifier].text}
            for identifier in identifiers]


def test_question_only_queries_preserve_owner_and_operand_identity():
    assert operand_recovery_queries(QUESTION) == ['Example Atlas2', 'Boreal training emissions']
    assert operand_recovery_queries(replace(QUESTION, id='different')) == operand_recovery_queries(QUESTION)


def test_queries_preserve_role_years_and_scenarios():
    question = Question('synthetic', 'Compare Cedar training energy in 2021 versus Birch training energy in 2022.', 'kWh')
    assert operand_recovery_queries(question) == ['Cedar 2021', 'Birch 2022 training energy']
    repeated = Question('synthetic', 'Compare Cedar training energy versus Cedar inference energy.', 'kWh')
    assert operand_recovery_queries(repeated) == ['Cedar training energy', 'Cedar inference energy']


def test_multiple_roles_do_not_spend_both_queries_on_the_first_entity():
    question = Question('synthetic', 'Compare Cedar training and inference energy versus Birch training energy.', 'kWh')
    queries = operand_recovery_queries(question)
    assert len(queries) == 2 and queries[0].startswith('Cedar') and queries[1].startswith('Birch')


@pytest.mark.parametrize('question', [
    Question('synthetic', 'Which accelerator is underutilized at 1-2 per second?', 'is_blank'),
    Question('synthetic', 'How much energy did Cedar use?', 'kWh'),
    Question('synthetic', 'What happened next?', 'is_blank'),
    Question('synthetic', 'Compare Cedar energy versus Birch energy versus Maple energy.', 'kWh'),
])
def test_unsupported_decomposition_falls_back_without_silent_role_loss(question):
    assert operand_recovery_queries(question) == []


def test_queries_are_bounded_and_contain_no_source_or_answer_facts():
    assert len(operand_recovery_queries(QUESTION)) == 2
    assert all(len(query) <= 500 and '131' not in query for query in operand_recovery_queries(QUESTION))
    long_name = 'A' * 501
    assert operand_recovery_queries(Question('synthetic', f'Compare {long_name} energy versus Birch energy.', 'kWh')) == []


def test_late_parent_reuses_existing_lexical_packer_with_selector_off():
    texts = {f'distractor{index}': f'Other training emissions: {index} tCO2e.' for index in range(39)}
    texts['target'] = 'Training emissions: Atlas2 40 tCO2e; Boreal 2 tCO2e. Note: includes equipment manufacturing.'
    pipeline, corpus, nodes, reads = fixture_store(texts)
    selected, trace = asyncio.run(recover_question_pages(pipeline, QUESTION, corpus, {},
        [packet('Original context.')], candidate_evidence=receipts(nodes, list(texts))))
    assert selected[0].chunk_id == 'target'
    assert 'Atlas2 40' in selected[0].text and 'Boreal 2' in selected[0].text
    assert len(selected) <= 6 and trace['new_prompt_bytes'] <= 32768
    assert 'scope_operand_selection' not in trace
    assert selected[0].source_sha256 == 'a' * 64 and selected[0].page == 1


def test_followup_pool_duplicates_and_byte_overflow_are_bounded():
    texts = {'large': 'Atlas2 Boreal training emissions ' * 10000,
             'small': 'Atlas2 training emissions 4 tCO2e; Boreal 2 tCO2e.'}
    pipeline, corpus, nodes, reads = fixture_store(texts)
    evidence = receipts(nodes, list(texts)) * 2
    selected, trace = asyncio.run(recover_question_pages(pipeline, QUESTION, corpus, {},
        [packet('Original context.')], candidate_evidence=evidence))
    assert [source.chunk_id for source in selected] == ['small']
    assert trace['native_candidate_reads'] == 2 and trace['new_prompt_bytes'] <= 32768
    assert trace['rejected_packets'][0]['reason'] == 'new_prompt_byte_cap'


def test_candidate_text_page_and_source_provenance_fail_closed():
    pipeline, corpus, nodes, reads = fixture_store({'target': 'Atlas2 training emissions 4 tCO2e.'})
    evidence = receipts(nodes, ['target'])
    evidence[0]['page'] = 99
    with pytest.raises(ContractError, match='provenance changed'):
        asyncio.run(recover_question_pages(pipeline, QUESTION, corpus, {}, [], candidate_evidence=evidence))
    evidence[0]['page'] = 1
    nodes['target'].metadata['source_sha256'] = 'b' * 64
    with pytest.raises(ContractError, match='PDF identity'):
        asyncio.run(recover_question_pages(pipeline, QUESTION, corpus, {}, [], candidate_evidence=evidence))


def test_new_pool_uses_multi_document_sources_without_root_order_exclusion():
    pipeline, corpus, nodes, reads = fixture_store({'target': 'Atlas2 training emissions 40 tCO2e.'})
    metadata = {'document_id': 'second', 'source_sha256': 'b' * 64, 'page': 2}
    nodes['other'] = SimpleNamespace(node_id='other', kind=SimpleNamespace(value='paragraph'),
                                    text='Boreal training emissions 2 tCO2e.', metadata=metadata)
    corpus.documents['second'] = {'source_sha256': 'b' * 64}
    selected, trace = asyncio.run(recover_question_pages(pipeline, QUESTION, corpus, {}, [],
        candidate_evidence=receipts(nodes, ['target', 'other'])))
    assert {source.doc_id for source in selected} == {'paper', 'second'}
    assert {source.page for source in selected} == {1, 2}


def test_empty_query_branch_routes_once_without_appending_the_pool(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    pipeline, corpus, nodes, reads = fixture_store({'target': 'Atlas2 training emissions 40 tCO2e; Boreal 2 tCO2e.'})
    calls = []
    async def native(pipeline, question, corpus, queries):
        calls.append(queries)
        return [packet('This unbounded pool must not be appended.')], {'evidence': receipts(nodes, ['target'])}
    monkeypatch.setattr(recovery, 'recover_native', native)
    selected, trace = asyncio.run(recover_incomplete(pipeline, QUESTION, corpus, {},
        [packet('Original context.')], ['Missing required operand'], {}, operand_query_fallback=True))
    assert calls == [['Example Atlas2', 'Boreal training emissions']]
    assert [source.chunk_id for source in selected] == ['target']
    assert trace['operand_followup']['llm_planner_calls'] == 0


def test_existing_proof_queries_and_rate_override_take_priority(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    calls = []
    async def native(pipeline, question, corpus, queries):
        calls.append(queries)
        return [], {}
    async def hierarchy(*args):
        return [], {}
    monkeypatch.setattr(recovery, 'recover_native', native)
    monkeypatch.setattr(recovery, 'recover_source_hierarchy', hierarchy)
    asyncio.run(recover_incomplete(None, QUESTION, None, {'recovery_queries': ['existing valid query']}, [], [], {}, operand_query_fallback=True))
    assert calls[-1] == ['existing valid query']
    question = Question('synthetic', 'Which accelerator is underutilized at 1-2 per second?', 'is_blank')
    asyncio.run(recover_incomplete(None, question, None, {}, [], ['request-rate range missing'], {}, operand_query_fallback=True))
    assert calls[-1] != [question.question] and any('1-2' in query for query in calls[-1])


def test_failed_followup_and_empty_pool_preserve_base(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    base = [packet('Original context.')]
    async def fail(*args):
        raise OSError('offline search unavailable')
    monkeypatch.setattr(recovery, 'recover_native', fail)
    selected, trace = asyncio.run(recover_incomplete(None, QUESTION, None, {}, base,
        ['Missing operand'], {}, operand_query_fallback=True))
    assert selected == [] and trace['retention_gate'] == 'retrieval_failed_no_change'
    assert base[0].text == 'Original context.'


@pytest.mark.parametrize('flag,controlled,pages', [('true', True, True), (True, False, True), (True, True, False)])
def test_flag_requires_explicit_controlled_policy(tmp_path, monkeypatch, flag, controlled, pages):
    import wattbot.native.kohaku_production as production
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'operand_query_fallback': flag, 'question_page_recovery': pages,
                                 'controlled_experiment': controlled, 'source_span_selection': True}))
    with pytest.raises(ContractError, match='Operand query fallback'):
        KohakuWattBot(tmp_path, None, None, None, None, policy)


def test_default_off_does_not_derive_operand_queries(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    async def native(pipeline, question, corpus, queries):
        assert queries == [question.question]
        return [], {}
    monkeypatch.setattr(recovery, 'recover_native', native)
    monkeypatch.setattr(recovery, 'operand_recovery_queries', lambda question: pytest.fail('Default-off feature executed'))
    asyncio.run(recover_incomplete(None, QUESTION, None, {}, [], ['missing'], {}))


def test_retention_timeout_and_request_rejection_leave_original_context(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    async def native(*args):
        return [], {'evidence': []}
    async def timeout(*args, **kwargs):
        raise TimeoutError('synthetic retention timeout')
    monkeypatch.setattr(recovery, 'recover_native', native)
    monkeypatch.setattr(recovery, 'recover_question_pages', timeout)
    base = [packet('Original context.')]
    selected, trace = asyncio.run(recover_incomplete(None, QUESTION, None, {}, base,
        ['missing operand'], {}, operand_query_fallback=True))
    assert not selected and trace['retention_gate'] == 'retention_timeout_no_change'
    assert base[0].text == 'Original context.'


def test_generic_query_helper_has_no_diagnostic_or_source_literals():
    import inspect
    import ast
    tree = ast.parse(inspect.getsource(operand_recovery_queries))
    constants = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert not constants & {'q222', 'gao2025', 'luccioni2025c', 'Gemma2', 'BLOOM', '1247.61', '50.5'}


def test_production_callback_retains_bound_operands_before_second_proof(tmp_path, monkeypatch):
    from pathlib import Path
    import wattbot.native.kohaku_production as production
    from wattbot.generation.api_budget import ModelLimit
    from test_scientific import answer, numeric_fact
    root = Path(__file__).resolve().parents[1]
    text = 'Atlas2 training emissions 40 tCO2e; Boreal training emissions 2 tCO2e.'
    pipeline, corpus, nodes, reads = fixture_store({'target': text})
    async def retrieve(question):
        return SimpleNamespace(snippets=[SimpleNamespace(node_id='target', text=text, metadata=nodes['target'].metadata)])
    pipeline.retrieve = retrieve
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    monkeypatch.setattr(production.Corpus, 'load', lambda path: corpus)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'operand_query_fallback': True, 'question_page_recovery': True,
                                 'source_span_selection': True, 'controlled_experiment': True}))
    model = KohakuWattBot(root, None, None, None, ModelLimit('vendor/model', '1', '4', 200000), policy)
    model.pipeline = pipeline
    calls = []
    class Completion:
        def __init__(self):
            self.calls = calls
        def __call__(self, system, prompt):
            calls.append(prompt)
            if len(calls) == 1:
                raw = {'status': 'insufficient', 'missing': ['required training emission operands']}
            else:
                assert text in prompt
                facts = [dict(numeric_fact('numerator', '40', 'tCO2e'), evidence_id='kohaku:target'),
                         dict(numeric_fact('denominator', '2', 'tCO2e'), evidence_id='kohaku:target')]
                raw = answer(facts, {'op': 'divide', 'args': [{'fact': 'numerator'}, {'fact': 'denominator'}]})
            return {'content': json.dumps(raw)}
    native = {'status': 'abstain', 'submission': {'id': QUESTION.id, 'answer_value': 'is_blank',
              'answer_unit': 'multiplier', 'ref_id': 'is_blank', 'explanation': 'Missing evidence.'},
              'evidence': [{'doc_id': 'paper', 'node_id': 'old', 'page': 1,
                            'text': 'Original context.', 'metadata': {'source_sha256': 'a' * 64}}]}
    result, calls = asyncio.run(model.refine_native(QUESTION, native, complete=Completion()))
    assert len(calls) == 2 and result['submission']['answer_value'] == '20'
    assert result['submission']['ref_id'] == '["paper"]'
    assert all(fact['page'] == 1 and fact['source_sha256'] == 'a' * 64 for fact in result['facts'])
    assert result['recovery_trace']['operand_followup']['retention']['selected_ids'] == ['kohaku:target']
