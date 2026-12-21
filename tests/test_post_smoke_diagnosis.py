"""Stage diagnostics must not change proof/abstention safety decisions."""
from functools import partial
import json
from pathlib import Path

import pytest
from wattbot.contracts import EvidenceError, Question
from wattbot.grounding.scientific import refine
from wattbot.retrieval.source_selection import evaluate_source_bound
from wattbot.grounding.operand_verification import verify_operand_bindings
from test_scientific import packet, numeric_fact, answer


def test_model_insufficiency_is_distinct_from_verifier_rejection_and_keeps_packets():
    p = packet('Alpha training energy was 4 kWh.')
    raw = {'status': 'insufficient', 'missing': ['Requested source evidence'], 'recovery_queries': []}
    with pytest.raises(EvidenceError) as raised:
        refine(Question('fixture', 'What is Alpha training energy?', 'kWh'), {'submission': {}}, [p],
               lambda *args: {'content': json.dumps(raw)}, reject_native_fallback=True)
    error = raised.value
    assert error.failure_stage == 'model_reported_insufficient_evidence'
    assert 'no numeric proof was submitted' in str(error)
    assert all(a['decision_stage'] == 'model_reported_insufficient_evidence' for a in error.proof_attempts)
    assert error.evidence[0]['text'] == p.text


def test_malformed_insufficiency_does_not_hide_contract_error():
    p = packet('Alpha training energy was 4 kWh.')
    with pytest.raises(EvidenceError) as raised:
        refine(Question('fixture', 'What is Alpha training energy?', 'kWh'), {'submission': {}}, [p],
               lambda *args: {'content': '{"status":"insufficient","missing":[]}'}, reject_native_fallback=True)
    assert raised.value.failure_stage == 'source_bound_proof_unresolved'
    assert all('Insufficiency requires' in ' '.join(a['issues']) for a in raised.value.proof_attempts)


@pytest.mark.parametrize('value,valid', [('4', True), ('400', False)])
def test_numeric_positive_and_forged_value_decisions_unchanged(value, valid):
    p = packet('Alpha training energy was 4 kWh.')
    raw = answer([numeric_fact('energy', value, 'kWh')], {'fact': 'energy'})
    run = lambda: refine(Question('fixture', 'What is Alpha training energy?', 'kWh'), {'submission': {}}, [p],
        lambda *args: {'content': json.dumps(raw)}, reject_native_fallback=True)
    if valid:
        assert run()['submission']['answer_value'] == '4'
    else:
        with pytest.raises(EvidenceError) as raised:
            run()
        assert raised.value.failure_stage == 'source_bound_proof_unresolved'


def test_recovery_can_follow_insufficiency_with_valid_bound_proof():
    p = packet('Alpha training energy was 4 kWh.')
    responses = iter([{'status': 'insufficient', 'missing': ['Source evidence']},
                      answer([numeric_fact('energy', '4', 'kWh')], {'fact': 'energy'})])
    result = refine(Question('fixture', 'What is Alpha training energy?', 'kWh'), {'submission': {}}, [p],
        lambda *args: {'content': json.dumps(next(responses))}, recover_proof=lambda *args: ([], {}),
        reject_native_fallback=True)
    assert result['submission']['answer_value'] == '4'
    assert result['proof_attempts'][0]['decision_stage'] == 'model_reported_insufficient_evidence'
    assert result['proof_attempts'][1]['decision_stage'] == 'source_bound_proof_accepted'


def test_recovery_retry_transmits_missing_requirements_without_asserting_support():
    from wattbot.grounding.scientific import proof_prompt
    p = packet('Alpha training energy was 4 kWh.')
    prompts = []
    def complete(system, prompt):
        prompts.append(json.loads(prompt))
        return {'content': '{"status":"insufficient","missing":["No source-bound energy for Beta"]}'}
    with pytest.raises(EvidenceError):
        refine(Question('fixture', 'What is Beta training energy?', 'kWh'), {'submission': {}}, [p], complete,
               recover_proof=lambda *args: ([p], {}), reject_native_fallback=True)
    assert not prompts[0]['previous_issues']
    feedback = ' '.join(prompts[1]['previous_issues'])
    assert 'No source-bound energy for Beta' in feedback
    assert 'source' in feedback and 'not proof of support' in feedback
    assert prompts[0]['original_sources'] == prompts[1]['original_sources']


def test_exact_identifier_discovery_ignores_gold_document_names_and_lookalike_versions():
    from types import SimpleNamespace
    from wattbot.native.kohaku_recovery import question_anchor_pages
    corpus = SimpleNamespace(documents={'one': {}, 'two': {}, 'gold_name': {}}, chunks=[
        {'doc_id':'one','page_number':2,'text':'Atlas 2 training emissions table.','content_type':'table'},
        {'doc_id':'two','page_number':3,'text':'Atlas20 training emissions.','content_type':'text'}])
    q = Question('id_must_not_matter', 'Compare Atlas2 training emissions with Boreal.', 'multiplier')
    found = question_anchor_pages(q, corpus)
    assert [c['doc_id'] for c in found] == ['one']
    assert question_anchor_pages(Question('other', q.question, q.answer_unit), corpus) == found
    assert not question_anchor_pages(Question('gold_name', 'Training emissions in 2022?', 'kg'), corpus)
    assert not question_anchor_pages(Question('other', 'Training emissions in CO2e?', 'kg'), corpus)


@pytest.mark.parametrize('wrong_hash', [False, True])
def test_nonretrieved_identifier_page_uses_native_identity_before_prompt(wrong_hash):
    import asyncio
    from types import SimpleNamespace
    from dataclasses import replace
    from wattbot.contracts import ContractError
    from wattbot.native.kohaku_recovery import recover_question_pages
    from test_question_page_recovery import fixture_store
    pipeline, corpus, nodes, reads = fixture_store({})
    metadata = {'document_id':'new_doc','page':2,'source_sha256':'a'*64}
    corpus.documents['new_doc'] = {'source_sha256':'a'*64}
    corpus.chunks = [{'doc_id':'new_doc','page_number':2,'text':'Atlas2 training emissions table.','content_type':'table'}]
    nodes['new_doc'] = SimpleNamespace(node_id='new_doc',kind=SimpleNamespace(value='document'),text='',child_ids=['new_page'],metadata=metadata)
    nodes['new_page'] = SimpleNamespace(node_id='new_page',kind=SimpleNamespace(value='paragraph'),
        text='Atlas2 training emissions were 8 kg CO2e.',child_ids=[],metadata=dict(metadata))
    if wrong_hash:
        nodes['new_page'].metadata['source_sha256'] = 'b'*64
    run = lambda: asyncio.run(recover_question_pages(pipeline, Question('synthetic','What were Atlas2 training emissions?', 'kg CO2e'),
        corpus, {'missing':['reported emissions'], 'ref_id':['gold_only']}, [packet('Unrelated initial context.')]))
    if wrong_hash:
        with pytest.raises(ContractError, match='identity'):
            run()
    else:
        extra, trace = run()
        assert extra[0].doc_id == 'new_doc' and extra[0].page == 2
        assert extra[0].text == nodes['new_page'].text
        assert extra[0].source_sha256 == 'a'*64
        assert trace['question_anchor_page_discovery'][0]['doc_id'] == 'new_doc'
        assert 'gold_only' not in reads


def test_recovered_entity_table_is_not_starved_by_unrelated_preferred_pages():
    from types import SimpleNamespace
    from dataclasses import replace
    from wattbot.native.kohaku_recovery import recover_geometry_tables
    q = Question('synthetic','Compare Atlas2 training emissions with Boreal.', 'multiplier')
    sources = [replace(packet('Unrelated material.'),doc_id='dense_a',page=1,id='a'),
               replace(packet('Other material.'),doc_id='dense_b',page=2,id='b'),
               replace(packet('Table 1: Reported training emissions. Atlas2 and Boreal.'),doc_id='recovered',page=3,id='c')]
    inspected = []
    corpus = SimpleNamespace(documents={p.doc_id:{'source_sha256':p.source_sha256} for p in sources},
                             recover_tables=lambda doc,page,**kwargs: inspected.append((doc,page)) or [])
    _, trace = recover_geometry_tables(q,corpus,sources,{},preferred_pages={('dense_a',1),('dense_b',2)})
    assert inspected[0] == ('recovered',3)
    assert trace['eligible_pages'][0]['doc_id'] == 'recovered'


def test_identifier_discovery_remains_bounded_without_truncating_source():
    from types import SimpleNamespace
    from wattbot.native.kohaku_recovery import question_anchor_pages
    corpus = SimpleNamespace(documents={str(i):{} for i in range(10)},chunks=[
        {'doc_id':str(i),'page_number':1,'text':'Atlas2 training emissions table.','content_type':'table'} for i in range(10)])
    assert len(question_anchor_pages(Question('fixture','Atlas2 training emissions?', 'kg'), corpus)) == 4


def test_metric_table_caption_breaks_same_entity_tie_without_inventing_proof():
    from types import SimpleNamespace
    from dataclasses import replace
    from wattbot.native.kohaku_recovery import recover_geometry_tables
    q = Question('synthetic','Compare Atlas2 training emissions with Boreal.', 'multiplier')
    sources = [replace(packet('Table 1: Quantization accuracy. Atlas2 and Boreal.'),doc_id='a_distractor',id='a'),
               replace(packet('Table 1: Reported training carbon emissions. Atlas2 and Boreal.'),doc_id='z_target',id='z')]
    inspected = []
    corpus = SimpleNamespace(documents={p.doc_id:{'source_sha256':p.source_sha256} for p in sources},
        recover_tables=lambda doc,page,**kwargs: inspected.append(doc) or [])
    extra, trace = recover_geometry_tables(q,corpus,sources,{},preferred_pages={('a_distractor',1)})
    assert inspected[0] == 'z_target'
    assert extra == []  # Navigation alone cannot manufacture a table/proof.


def test_recovery_navigation_recognizes_parameter_and_pretraining_inflections():
    from wattbot.native.kohaku_recovery import page_terms
    assert page_terms('pretraining parameters') == page_terms('training parameter')
    # Recognition is lexical navigation only; contradictory/different source
    # claims still require the original scoped proof and operand verifier.
    assert page_terms('inference parameters') != page_terms('training parameters')


def test_page_number_placeholders_do_not_consume_recovery_evidence_slots():
    import asyncio
    from types import SimpleNamespace
    from wattbot.native.kohaku_recovery import recover_question_pages
    from test_question_page_recovery import fixture_store
    pipeline, corpus, nodes, reads = fixture_store({'first':'Model parameter count is 8.',
                                                   'second':'Model parameter count is 9.'})
    async def contexts(identifier, **kwargs):
        return [nodes[identifier], SimpleNamespace(node_id=identifier+'_section',
            kind=SimpleNamespace(value='section'),text='Page 1',metadata=nodes[identifier].metadata)]
    pipeline.store.get_context = contexts
    selected, trace = asyncio.run(recover_question_pages(pipeline,Question('synthetic','Model parameter count?', 'parameters'),
        corpus,{'missing':['parameter count']},[packet('Old context.')]))
    assert [p.id for p in selected] == ['kohaku:first','kohaku:second']
    assert len(trace['navigation_only_sections_skipped']) == 2
