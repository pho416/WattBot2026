"""Source-native helper, evidence completeness and recovery boundary checks."""
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import asyncio
import json

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.evidence.selection import evaluate_selection, operand_inventory, question_contract
from wattbot.native.kohaku_recovery import recover_incomplete, recover_native
from wattbot.grounding.scientific import evaluate_proof, numbers, refine
from wattbot.evidence.upstream_mechanisms import helpers
from test_scientific import answer, numeric_fact, packet


ROOT = Path(__file__).resolve().parents[1]


def requirements(raw, question, scopes=(), source=None):
    if source:
        for fact in raw['facts']:
            if 'value' in fact:
                match = next(match for match, value in numbers(source.text) if value == Decimal(fact['value']))
                fact['number_span'] = {'start': match.start(), 'end': match.end()}
    raw['requirements'] = [{'id': fact['id'], 'question_quote': question.question,
        'role': role, 'fact_ids': [fact['id']], 'scope_bindings': list(scopes)}
        for fact, role in zip(raw['facts'], ['numerator', 'denominator'])]
    return raw


def test_real_pinned_helpers_and_source_offsets():
    assert helpers(ROOT, 'TAT-QA')['get_continuous_tag_slots']([0, 1, 1, 0, 1]) == [(1, 3), (4, 5)]
    assert helpers(ROOT, 'FinQA')['table_row_to_text'](['Metric', '2024', '2023'],
        ['Energy', '2 kWh', '1 kWh']) == 'Metric the Energy of 2024 is 2 kWh ; the Energy of 2023 is 1 kWh ;'
    source = packet('Energy A: 2 kWh.\nEnergy B: 1,000 Wh.\nNo number.')
    item = operand_inventory(ROOT, [source])[0]
    assert item['tagop_numeric_line_groups'] == [[1, 2]]
    for candidate in item['candidate_numbers']:
        assert source.text[candidate['start']:candidate['end']] == candidate['original_token']
    assert item['candidate_numbers'][1]['value'] == '1000'


def test_table_render_is_navigation_not_original_quote():
    source = packet('| Metric | kWh |\n|---|---|\n| Energy | 2 |')
    row = operand_inventory(ROOT, [source])[0]['table_rows'][0]
    assert row['cells'][1] == {'row': 0, 'column': 1, 'original_cell': '2', 'original_header': 'kWh'}
    assert row['navigation_only_finqa_rendering'] not in source.text


def test_upstream_hash_change_is_rejected(tmp_path):
    with pytest.raises(ContractError, match='changed or absent'):
        helpers(tmp_path / 'project', 'FinQA')


def test_complete_division_and_missing_operand_role():
    question = Question('example', 'How many times greater is energy A than B?', 'multiplier')
    source = packet('Energy A is 2 kWh; energy B is 1000 Wh.')
    raw = requirements(answer([numeric_fact('a', '2', 'kWh'), numeric_fact('b', '1000', 'Wh')],
        {'op': 'divide', 'args': [{'fact': 'a'}, {'fact': 'b'}]}), question, source=source)
    proof = evaluate_selection(raw, question, [source])
    assert Decimal(proof['submission']['answer_value']) == 2
    assert proof['evidence_completeness']['all_expression_operands_assigned']
    raw['requirements'][1]['role'] = 'numerator'
    with pytest.raises(EvidenceError, match='denominator'):
        evaluate_selection(raw, question, [source])


def test_versioned_entity_cannot_use_family_number():
    question = Question('example', 'Energy for Model2 in 2024?', 'kWh')
    assert question_contract(question)['critical_anchors'] == ['2024', 'Model2']
    source = packet('Model family in 2024 consumed 2 kWh.')
    binding = dict(dimension='entity', question_quote='Model2', evidence_id='source',
        lines=[1, 1], source_quote=source.text, relation='supported_alias', rationale='Same family.')
    raw = requirements(answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'}), question, [binding], source)
    with pytest.raises(EvidenceError, match='version'):
        evaluate_selection(raw, question, [source])
    source = packet('Model2 in 2024 consumed 2 kWh.')
    requirements(raw, question, [binding], source)
    raw['requirements'][0]['scope_bindings'][0]['source_quote'] = source.text
    with pytest.raises(EvidenceError, match='2024'):
        evaluate_selection(raw, question, [source])
    raw['requirements'][0]['scope_bindings'].append(dict(binding, dimension='year',
        question_quote='2024', source_quote=source.text, relation='exact'))
    assert evaluate_selection(raw, question, [source])['evidence_completeness']['critical_anchors_bound'] == ['2024', 'Model2']


def test_scope_quote_fabrication_and_cross_document_binding_rejected():
    question = Question('example', 'Energy A?', 'kWh')
    source = packet('Energy A is 2 kWh.')
    binding = dict(dimension='metric', question_quote='Energy', evidence_id='source',
        lines=[1, 1], source_quote='Energy B', relation='exact', rationale='Metric.')
    raw = requirements(answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'}), question, [binding], source)
    with pytest.raises(EvidenceError, match='source span'):
        evaluate_selection(raw, question, [source])
    other = packet('Energy A is 2 kWh.')
    other.id, other.doc_id = 'other', 'other-paper'
    binding.update(evidence_id='other', source_quote=other.text)
    with pytest.raises(EvidenceError, match='different operand document'):
        evaluate_selection(raw, question, [source, other])


def test_exact_numeric_span_and_adjacent_units_prevent_borrowing():
    source = packet('Energy A is 2 MWh; energy B is 3 kWh.')
    question = Question('example', 'Energy A?', 'kWh')
    raw = requirements(answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'}), question, source=source)
    with pytest.raises(EvidenceError, match='adjacent source unit'):
        evaluate_selection(raw, question, [source])
    raw['facts'][0]['unit'] = 'MWh'
    assert evaluate_selection(raw, question, [source])['submission']['answer_value'] == '2000'
    raw['facts'][0]['number_span']['end'] += 1
    with pytest.raises(EvidenceError, match='offsets/value'):
        evaluate_selection(raw, question, [source])


def test_lists_preserve_all_elements_order_and_zero():
    source = packet('Energy values are 0 kWh, 2 kWh, and 3 kWh.')
    raw = answer([numeric_fact('a', '0', 'kWh'), numeric_fact('b', '2', 'kWh'),
                  numeric_fact('c', '3', 'kWh')],
        {'op': 'list', 'args': [{'fact': fid} for fid in ['a', 'b', 'c']]}, 'list')
    result = evaluate_proof(raw, Question('example', 'List energy values.', 'kWh'), [source])
    assert json.loads(result['submission']['answer_value']) == [0, 2, 3]
    raw['facts'] = [dict(id=fid, evidence_id='source', lines=[1, 1], text=text,
        scope_rationale='Requested entity.') for fid, text in [('a', 'Energy'), ('b', 'values')]]
    raw['expression']['args'] = [{'fact': 'b'}, {'fact': 'a'}]
    assert json.loads(evaluate_proof(raw, Question('example', 'List names.', 'is_blank'),
                                   [source])['submission']['answer_value']) == ['values', 'Energy']


def test_native_recovery_keeps_pipeline_and_planner_unchanged():
    calls = []
    original_planner = object()
    class NativePipeline:
        _planner = original_planner
        async def retrieve(self, question):
            calls.append(await self._planner.plan(question))
            return SimpleNamespace(snippets=[SimpleNamespace(node_id='node', text='Energy is 2 kWh.',
                metadata={'document_id': 'paper', 'page': 1, 'source_sha256': 'a'*64})])
    pipeline = NativePipeline()
    corpus = SimpleNamespace(documents={'paper': {'source_sha256': 'a'*64}})
    packets, trace = asyncio.run(recover_native(pipeline, Question('example', 'Energy?', 'kWh'),
        corpus, ['requested energy']))
    assert calls == [['requested energy']] and pipeline._planner is original_planner
    assert packets[0].id == 'kohaku:node' and trace['paid_recovery_calls'] == 0
    with pytest.raises(ContractError):
        asyncio.run(recover_native(pipeline, Question('example', 'Energy?', 'kWh'), corpus, []))


def test_table_recovery_is_diagnosed_source_page_only_and_cached():
    class NativePipeline:
        async def retrieve(self, question):
            return SimpleNamespace(snippets=[])
    source = packet('Energy is 2 kWh.')
    calls = []
    corpus = SimpleNamespace(documents={'paper': {'source_sha256': 'a'*64}},
        recover_tables=lambda doc_id, page: calls.append((doc_id, page)) or [source])
    question = Question('example', 'Energy?', 'kWh')
    raw = {'facts': [{'evidence_id': 'source'}]}
    cache = {}
    for _ in range(2):
        extra, trace = asyncio.run(recover_incomplete(NativePipeline(), question, corpus, raw,
                                  [source], ['Missing original table header'], cache))
        assert extra == [source] and trace['targeted_original_page_tables'][0]['page'] == 1
    assert calls == [('paper', 1)]
    extra, trace = asyncio.run(recover_incomplete(NativePipeline(), question, corpus, raw,
                              [source], ['Missing entity'], cache))
    assert not extra and not trace['targeted_original_page_tables']


def test_refine_uses_selection_and_recovers_once():
    question = Question('example', 'Energy?', 'kWh')
    source = packet('Energy is 2 kWh.')
    native = {'status': 'abstain', 'submission': {'answer_value': 'is_blank'}}
    calls = []
    raw = requirements(answer([numeric_fact('a', '2', 'kWh')], {'fact': 'a'}), question, source=source)
    responses = iter([{'status': 'insufficient', 'missing': ['Energy operand'],
                       'recovery_queries': ['Energy operand']}, raw])
    result = refine(question, native, [], lambda *unused: {'content': json.dumps(next(responses))},
        recover=lambda queries: (calls.append(queries) or [source], {'queries': queries}),
        proof_evaluator=evaluate_selection)
    assert result['submission']['answer_value'] == '2' and len(calls) == 1
    assert result['evidence_completeness']['mechanically_checked']
