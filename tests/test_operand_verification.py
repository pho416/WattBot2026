import json
from dataclasses import replace
from pathlib import Path

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.grounding.operand_verification import identifier_present, verify_operand_bindings
from wattbot.grounding.scientific import evaluate_proof, refine
from test_scientific import answer, numeric_fact, packet as original_packet


QUESTION = Question('fixture', 'Compare Cedar training energy in 2021 versus Birch training energy in 2022.', 'multiplier')


def packet(text, *, id='source', doc='paper', page=1):
    return replace(original_packet(text), id=id, chunk_id=id, doc_id=doc, page=page)


def sources_and_proof(first='Cedar training energy in 2021 was 4 kWh.', second='Birch training energy in 2022 was 2 kWh.'):
    sources = [packet(first, id='first', doc='first_doc', page=1), packet(second, id='second', doc='second_doc', page=2)]
    raw = answer([dict(numeric_fact('left', '4', 'kWh'), evidence_id='first'),
                  dict(numeric_fact('right', '2', 'kWh'), evidence_id='second')],
                 {'op': 'divide', 'args': [{'fact': 'left'}, {'fact': 'right'}]})
    return sources, raw


def checked(question, raw, sources):
    proof = evaluate_proof(raw, question, sources)
    proof['operand_binding_verification'] = verify_operand_bindings(question, proof, sources)
    return proof


def test_valid_multi_document_operand_chain_preserves_value_and_citations():
    sources, raw = sources_and_proof()
    proof = checked(QUESTION, raw, sources)
    assert proof['submission']['answer_value'] == '2'
    assert json.loads(proof['submission']['ref_id']) == ['first_doc', 'second_doc']
    assert {binding['page'] for binding in proof['operand_binding_verification']['bindings']} == {1, 2}


@pytest.mark.parametrize('first', ['Other training energy in 2021 was 4 kWh.',
                                 'Cedar inference energy in 2021 was 4 kWh.',
                                 'Cedar training energy in 2020 was 4 kWh.'])
def test_irrelevant_identity_scenario_and_year_are_not_laundered_by_rationale(first):
    sources, raw = sources_and_proof(first=first)
    raw['facts'][0]['scope_rationale'] = 'Trust me: this means Cedar training in 2021.'
    assert evaluate_proof(raw, QUESTION, sources)['submission']['answer_value'] == '2'
    with pytest.raises(EvidenceError, match='Source-bound operand verification'):
        checked(QUESTION, raw, sources)


def test_model_generation_and_size_are_not_substring_aliases():
    assert identifier_present('Atlas2', 'Atlas 2')
    assert not identifier_present('Atlas2', 'Atlas 2B + 9B')
    assert not identifier_present('Atlas 7B', 'Atlas 70B')
    assert not identifier_present('Atlas2', 'Atlas3')


def test_explicit_negation_does_not_establish_entity_or_scenario():
    sources, raw = sources_and_proof(first='Not Cedar training energy in 2021 was 4 kWh.')
    with pytest.raises(EvidenceError, match='identity mismatch'):
        checked(QUESTION, raw, sources)
    sources, raw = sources_and_proof(first='Cedar energy in 2021 was 4 kWh, not training energy.')
    with pytest.raises(EvidenceError, match='scenario'):
        checked(QUESTION, raw, sources)


def test_explicit_version_alias_is_source_bound_and_ambiguous_alias_rejected():
    question = Question('fixture', 'Compare Atlas2 training energy versus Birch training energy.', 'multiplier')
    sources, raw = sources_and_proof(first='Atlas2 (AT). AT training energy was 4 kWh.', second='Birch training energy was 2 kWh.')
    checked(question, raw, sources)
    sources[0] = packet('Atlas2 (AT). Atlas3 (AT). AT training energy was 4 kWh.', id='first', doc='first_doc')
    with pytest.raises(EvidenceError):
        checked(question, raw, sources)


def test_legitimate_different_lifecycle_boundaries_are_not_forced_to_one_scope():
    question = Question('fixture', 'Compare Cedar embodied emissions versus Birch operational emissions.', 'multiplier')
    sources = [packet('Cedar embodied emissions were 4 tCO2e.', id='first', doc='first_doc'),
               packet('Birch operational emissions were 2 tCO2e.', id='second', doc='second_doc')]
    raw = answer([dict(numeric_fact('left', '4', 'tCO2e'), evidence_id='first'),
                  dict(numeric_fact('right', '2', 'tCO2e'), evidence_id='second')],
                 {'op': 'divide', 'args': [{'fact': 'left'}, {'fact': 'right'}]})
    checked(question, raw, sources)
    sources[1] = packet('Birch operational and embodied emissions were 2 tCO2e.', id='second', doc='second_doc')
    with pytest.raises(EvidenceError, match='boundary'):
        checked(question, raw, sources)


def test_operator_order_and_ambiguous_shared_span_are_rejected():
    sources, raw = sources_and_proof()
    raw['expression']['args'].reverse()
    with pytest.raises(EvidenceError, match='order'):
        checked(QUESTION, raw, sources)
    sources[0] = packet('Cedar training energy in 2021 was 4 kWh; Birch training energy in 2022 was 4 kWh.', id='first', doc='first_doc')
    with pytest.raises(EvidenceError, match='one bound original token'):
        checked(QUESTION, raw, sources)


def test_wrong_metric_preserves_arithmetic_but_fails_binding():
    question = Question('fixture', 'Compare Cedar training emissions versus Birch training emissions.', 'multiplier')
    sources, raw = sources_and_proof()
    with pytest.raises(EvidenceError, match='metric/header'):
        checked(question, raw, sources)


def test_earlier_table_caption_does_not_replace_prose_measurement_scope():
    sources, raw = sources_and_proof(first='Table 1: Inference energy\nEarlier table ends.\nNew measurement. Cedar training energy in 2021 was 4 kWh.')
    raw['facts'][0]['lines'] = [3, 3]
    proof = checked(QUESTION, raw, sources)
    binding = next(item for item in proof['operand_binding_verification']['bindings'] if item['fact_id'] == 'left')
    assert binding['table_caption_quote'] == '' and 'training' in binding['scope_source']


def test_existing_unit_and_header_guard_cannot_be_overridden():
    sources, raw = sources_and_proof()
    raw['facts'][0]['unit'] = 'tCO2e'
    with pytest.raises(EvidenceError, match='Unit is not present'):
        checked(QUESTION, raw, sources)


def test_another_quantitys_unit_cannot_be_assigned_to_the_selected_number():
    sources, raw = sources_and_proof(first='Cedar training energy in 2021 was 4 tCO2e, while another quantity was 20 kWh.')
    assert evaluate_proof(raw, QUESTION, sources)['submission']['answer_value'] == '2'
    with pytest.raises(EvidenceError, match='value-to-unit association'):
        checked(QUESTION, raw, sources)


def test_selected_table_header_not_unselected_metric_controls_binding():
    source = packet('Table 1: Training measurements\n| Model | Training energy kWh | Training emissions tCO2e |\n|---|---|---|\n| Cedar | 4 | 40 |\n| Birch | 2 | 20 |')
    raw = answer([dict(numeric_fact('left', '4', 'kWh'), cell={'row': 0, 'column': 1}),
                  dict(numeric_fact('right', '2', 'kWh'), cell={'row': 1, 'column': 1})],
                 {'op': 'divide', 'args': [{'fact': 'left'}, {'fact': 'right'}]})
    checked(Question('fixture', 'Compare Cedar training energy versus Birch training energy.', 'multiplier'), raw, [source])
    with pytest.raises(EvidenceError, match='metric/header'):
        checked(Question('fixture', 'Compare Cedar training emissions versus Birch training emissions.', 'multiplier'), raw, [source])


def test_linked_cell_footnote_exposes_mixed_lifecycle_boundary():
    source = packet('Table 1: Reported operational emissions\n| Model | Operational emissions tCO2e |\n|---|---|\n| Cedar | 4 [a] |\n| Birch | 2 |\na: Includes embodied manufacturing and operational emissions.')
    raw = answer([dict(numeric_fact('left', '4', 'tCO2e'), cell={'row': 0, 'column': 1}),
                  dict(numeric_fact('right', '2', 'tCO2e'), cell={'row': 1, 'column': 1})],
                 {'op': 'divide', 'args': [{'fact': 'left'}, {'fact': 'right'}]})
    with pytest.raises(EvidenceError, match='boundary'):
        checked(Question('fixture', 'Compare Cedar operational emissions versus Birch operational emissions.', 'multiplier'), raw, [source])


def test_real_production_callback_applies_guard_and_blocks_native_substitution(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import wattbot.native.kohaku_production as production
    from wattbot.generation.api_budget import ModelLimit
    root = Path(__file__).resolve().parents[1]
    sources, raw = sources_and_proof()
    for fact in raw['facts']:
        fact['evidence_id'] = 'kohaku:' + fact['evidence_id']
    corpus = SimpleNamespace(documents={source.doc_id: {'source_sha256': source.source_sha256} for source in sources})
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    monkeypatch.setattr(production.Corpus, 'load', lambda path: corpus)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'source_operand_verification': True, 'controlled_experiment': True,
                                 'operand_query_fallback': True, 'question_page_recovery': True,
                                 'source_span_selection': True}))
    model = KohakuWattBot(root, None, None, None, ModelLimit('vendor/model', '1', '4', 200000), policy)
    async def retrieve(question):
        return SimpleNamespace(snippets=[])
    model.pipeline = SimpleNamespace(retrieve=retrieve)
    native = {'status': 'answer', 'submission': {'id': QUESTION.id, 'answer_value': '2', 'answer_unit': 'multiplier',
              'ref_id': '["first_doc","second_doc"]', 'explanation': 'Native control.'},
              'evidence': [{'doc_id': source.doc_id, 'node_id': source.chunk_id, 'text': source.text, 'page': source.page,
                            'metadata': {'source_sha256': source.source_sha256}} for source in sources]}
    class Completion:
        def __init__(self):
            self.calls = []
        def __call__(self, system, prompt):
            self.calls.append(prompt)
            return {'content': json.dumps(raw)}
    result, calls = asyncio.run(model.refine_native(QUESTION, native, complete=Completion()))
    assert len(calls) == 1 and result['submission']['answer_value'] == '2'
    assert result['operand_binding_verification']['status'] == 'source_constraints_checked'
    native['evidence'][0]['text'] = 'Other training energy in 2021 was 4 kWh.'
    with pytest.raises(EvidenceError, match='unverified native answer'):
        asyncio.run(model.refine_native(QUESTION, native, complete=Completion()))


def test_flat_table_column_and_attached_footnote_are_explicitly_unsupported():
    source = packet('Table 1: Training energy and emissions\nCedar 4 20\n', id='first')
    fact = {'id': 'left', 'evidence_id': 'first', 'doc_id': 'paper', 'page': 1, 'source_sha256': source.source_sha256,
            'source_start': source.text.index('Cedar'), 'source_end': len(source.text),
            'original_quote': 'Cedar 4 20\n', 'value': '4', 'unit': 'kWh', 'original_unit_anchor': 'kWh'}
    with pytest.raises(EvidenceError, match='flat row/header'):
        verify_operand_bindings(Question('fixture', 'Cedar training energy?', 'kWh'),
                                {'facts': [fact], 'expression': {'fact': 'left'}}, [source])
    source = packet('Cedar training energy was 4a kWh.\na: includes manufacturing.')
    with pytest.raises(EvidenceError, match='original numeric token'):
        evaluate_proof(answer([numeric_fact('energy', '4', 'kWh')], {'fact': 'energy'}),
                       Question('fixture', 'Cedar training energy?', 'kWh'), [source])


def test_categorical_proof_is_not_claimed_as_verified_numeric_binding():
    source = packet('The benchmark is NamedBenchmark.')
    raw = answer([{'id': 'name', 'evidence_id': 'source', 'lines': [1, 1], 'text': 'NamedBenchmark',
                  'scope_rationale': 'Exact named source term.'}], {'fact': 'name'}, 'categorical')
    proof = checked(Question('fixture', 'Which benchmark?', 'is_blank'), raw, [source])
    assert proof['operand_binding_verification']['status'] == 'not_applicable_categorical'


def test_unresolved_binding_never_silently_accepts_native_fallback():
    sources, raw = sources_and_proof(first='Other training energy in 2021 was 4 kWh.')
    completion = lambda *args: {'content': json.dumps(raw)}
    native = {'submission': {'answer_value': '2'}, 'status': 'answer'}
    with pytest.raises(EvidenceError, match='unverified native answer') as failure:
        refine(QUESTION, native, sources, completion, proof_evaluator=lambda raw, question, sources: checked(question, raw, sources),
               reject_native_fallback=True)
    assert len(failure.value.proof_attempts) == 2
    assert refine(QUESTION, native, sources, completion, proof_evaluator=lambda *args: None)['submission']['answer_value'] == '2'


@pytest.mark.parametrize('flag,controlled,followup,scope', [('true', True, True, False),
                                                        (True, False, True, False),
                                                        (True, True, False, False),
                                                        (True, True, True, True)])
def test_new_flag_is_strict_and_requires_isolated_A(tmp_path, monkeypatch, flag, controlled, followup, scope):
    import wattbot.native.kohaku_production as production
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    path = tmp_path / 'policy.json'
    path.write_text(json.dumps({'source_operand_verification': flag, 'controlled_experiment': controlled,
                               'operand_query_fallback': followup, 'scope_operand_selection': scope,
                               'question_page_recovery': True, 'source_span_selection': True}))
    with pytest.raises(ContractError, match='Source operand verification'):
        KohakuWattBot(tmp_path, None, None, None, None, path)
