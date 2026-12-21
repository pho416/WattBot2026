"""Scope navigation fixtures, not model accuracy or semantic verification."""
import asyncio
from dataclasses import replace
from pathlib import Path
import json

import pytest

from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_recovery import recover_question_pages
from wattbot.retrieval.scope_selection import ScopeSelector
from test_question_page_recovery import fixture_store, run_recovery
from test_scientific import packet


def select(texts, question, **kwargs):
    pipeline, corpus, nodes, reads = fixture_store(texts)
    recovered, trace = run_recovery(pipeline, corpus, question=question,
                                   scope_operand_selection=True, **kwargs)
    return recovered, trace


def test_entity_saturation_fixed_without_larger_budget():
    question = Question('fixture', 'How much energy did Cedar use in 2022?', 'kWh')
    texts = {f'wrong{index}': f'Other energy models did use much energy in 2022: {index} kWh.' for index in range(7)}
    texts['target'] = 'Cedar consumed 4 kWh during 2022.'
    recovered, trace = select(texts, question)
    assert [source.id for source in recovered] == ['kohaku:target']
    assert not trace['scope_operand_selection']['unresolved_roles']
    assert trace['new_prompt_bytes'] <= 32768


def test_explicit_alias_preserves_source_and_year_conflicts():
    question = Question('fixture', 'How much energy did Cedar use in 2022?', 'kWh')
    texts = {'definition': 'Cedar system (CS) is described here.',
             'alias': 'CS consumed 4 kWh in 2022.', 'wrong': 'Cedar used 9 kWh in 2021.'}
    recovered, trace = select(texts, question)
    assert [source.id for source in recovered] == ['kohaku:alias']
    assert trace['scope_operand_selection']['profiles']['wrong']['conflicts']
    assert recovered[0].text == texts['alias']


def test_two_entity_year_operands_preserve_comparison_arms():
    question = Question('fixture', 'Compare Cedar training energy in 2021 versus Birch training energy in 2022.', 'kWh')
    recovered, trace = select({'a': 'Cedar training used 4 kWh in 2021.',
        'b': 'Birch training used 2 kWh in 2022.', 'wrong': 'Birch training used 9 kWh in 2021.'}, question)
    assert {source.id for source in recovered} == {'kohaku:a', 'kohaku:b'}
    assert not trace['scope_operand_selection']['unresolved_roles']


def test_multi_document_role_coverage_does_not_require_every_entity_in_each_packet():
    question = Question('fixture', 'Compare Cedar energy versus Birch energy.', 'kWh')
    pipeline, corpus, nodes, reads = fixture_store({'a': 'Cedar energy is 4 kWh.'})
    from types import SimpleNamespace
    nodes['other'] = SimpleNamespace(node_id='other', kind=SimpleNamespace(value='document'), text='',
        child_ids=['b'], metadata={'document_id': 'other', 'source_sha256': 'a'*64})
    nodes['b'] = SimpleNamespace(node_id='b', kind=SimpleNamespace(value='paragraph'), text='Birch energy is 2 kWh.',
        child_ids=[], metadata={'document_id': 'other', 'source_sha256': 'a'*64, 'page': 2})
    corpus.documents['other'] = {'source_sha256': 'a'*64}
    sources = [packet('Earlier context.'), replace(packet('Other context.'), id='other_base', doc_id='other')]
    recovered, trace = asyncio.run(recover_question_pages(pipeline, question, corpus, {}, sources, scope_operand_selection=True))
    assert {source.doc_id for source in recovered} == {'paper', 'other'}
    assert not trace['scope_operand_selection']['unresolved_roles']


def test_missing_operand_role_is_not_fabricated():
    question = Question('fixture', 'Compare Cedar energy versus Birch energy.', 'kWh')
    recovered, trace = select({'a': 'Cedar energy is 4 kWh.'}, question)
    assert len(recovered) == 1 and trace['scope_operand_selection']['unresolved_roles']


def test_table_header_and_footnote_features_do_not_rewrite_original_text():
    text = '| Model | Training energy kWh |\n|---|---|\n| Cedar | 4 |\nNote: measured site energy.'
    recovered, trace = select({'table': text}, Question('fixture', 'Cedar training energy?', 'kWh'))
    assert recovered[0].text == text and recovered[0].page == 1
    assert not trace['scope_operand_selection']['unresolved_roles']


def test_wrong_rate_scope_does_not_outrank_exact_rate():
    question = Question('fixture', 'Which accelerator is underutilized at 1-2 per second?', 'is_blank')
    recovered, trace = select({'wrong': 'At 3-4 req/s A100 is underutilized.',
                              'correct': 'At 1-2 req/s H100 is underutilized.'}, question)
    assert [source.id for source in recovered] == ['kohaku:correct']


def test_scopes_training_and_inference_both_reserved():
    question = Question('fixture', 'Compare Cedar training energy versus Cedar inference energy.', 'kWh')
    recovered, trace = select({'training': 'Cedar training used 4 kWh.',
                              'inference': 'Cedar inference used 2 kWh.'}, question)
    assert len(recovered) == 2 and not trace['scope_operand_selection']['unresolved_roles']


def test_year_is_not_itself_a_numeric_operand_and_no_alias_is_invented():
    recovered, trace = select({'year': 'Cedar energy in 2022 was not disclosed.',
        'unknown': 'Unknown system used 4 kWh in 2022.'}, Question('fixture', 'Cedar energy in 2022?', 'kWh'))
    assert not recovered and trace['scope_operand_selection']['unresolved_roles']


def test_budget_rejection_does_not_consume_role_reservation():
    question = Question('fixture', 'Cedar energy?', 'kWh')
    def request_check(prompt):
        if 'OVERSIZE' in prompt:
            raise ContractError('Too large')
    recovered, trace = select({'a': 'Cedar energy is 4 kWh. OVERSIZE',
                              'b': 'Cedar energy is 2 kWh.'}, question, request_check=request_check)
    assert [source.id for source in recovered] == ['kohaku:b']


def test_already_covered_roles_add_no_redundant_context():
    source = packet('Cedar energy is 0 kWh in 2022.')
    recovered, trace = select({'a': 'Cedar energy is 4 kWh in 2022.'},
        Question('fixture', 'Cedar energy in 2022?', 'kWh'), sources=[source])
    assert not recovered and source.text == 'Cedar energy is 0 kWh in 2022.'


def test_id_invariance_and_contradiction_cue_not_truth_verification():
    texts = {'a': 'Cedar energy is not 4 kWh in 2022.'}
    question = Question('fixture', 'Cedar energy in 2022?', 'kWh')
    first, trace = select(texts, question)
    second, other_trace = select(texts, replace(question, id='changed'))
    assert first == second and trace == other_trace
    assert trace['scope_operand_selection']['selected'][0]['contradiction_cue']


def test_possible_contradictory_same_scope_evidence_is_retained():
    question = Question('fixture', 'Cedar energy in 2022?', 'kWh')
    recovered, trace = select({'a': 'Cedar energy is 4 kWh in 2022.',
                              'b': 'Cedar energy is not 4 kWh in 2022.'}, question)
    assert len(recovered) == 2
    assert trace['scope_operand_selection']['selected'][1]['possible_conflicting_quantity_or_polarity']


def test_different_accounting_boundaries_are_not_interchangeable():
    question = Question('fixture', 'Cedar operational energy?', 'kWh')
    recovered, trace = select({'a': 'Cedar embodied energy is 9 kWh.',
                              'b': 'Cedar operational energy is 4 kWh.'}, question)
    assert [source.id for source in recovered] == ['kohaku:b']


def test_incompatible_metric_does_not_fill_energy_role():
    recovered, trace = select({'a': 'Cedar water is 4 liters.', 'b': 'Cedar energy is 2 kWh.'},
                              Question('fixture', 'Cedar energy?', 'kWh'))
    assert [source.id for source in recovered] == ['kohaku:b']


def test_generic_metric_in_initial_context_does_not_certify_missing_operand():
    question = Question('fixture', 'What parameter count was used for training?', 'parameters')
    recovered, trace = select({'a': 'Training used 6.1 billion parameters.'}, question,
                              sources=[packet('Other training parameters were 2.')])
    assert recovered and not trace['scope_operand_selection']['initial_covered_roles']


def test_scope_selector_is_wired_through_real_production_proof(tmp_path, monkeypatch):
    import wattbot.retrieval.scope_selection as selection
    from test_question_page_recovery import test_real_source_proof_recovers_missing_operand_in_production_callback
    import wattbot.native.kohaku_production as production
    original_read = production.read
    observed = []
    original_retain = selection.ScopeSelector.retain
    def read_policy(path):
        return dict(original_read(path), scope_operand_selection=True)
    def retain(self, source):
        observed.append(source.id)
        return original_retain(self, source)
    monkeypatch.setattr(production, 'read', read_policy)
    monkeypatch.setattr(selection.ScopeSelector, 'retain', retain)
    test_real_source_proof_recovers_missing_operand_in_production_callback(tmp_path, monkeypatch)
    assert 'kohaku:new' in observed


@pytest.mark.parametrize('value,recovery,controlled', [('true',True,True),(True,False,True),(True,True,False)])
def test_strict_scope_flag(tmp_path, monkeypatch, value, recovery, controlled):
    import wattbot.native.kohaku_production as production
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'scope_operand_selection': value, 'question_page_recovery': recovery,
        'controlled_experiment': controlled, 'source_span_selection': True}))
    with pytest.raises(ContractError, match='Scope operand'):
        production.KohakuWattBot(Path.cwd(), None, None, None, None, policy)
