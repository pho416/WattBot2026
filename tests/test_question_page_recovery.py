"""Offline native candidate coverage contracts, not accuracy measurements."""
import asyncio
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.native.kohaku_recovery import PAGE_RECOVERY_LIMITS, recover_incomplete, recover_question_pages
from wattbot.grounding.scientific import refine
from test_scientific import packet


QUESTION = Question('example', 'What is the model parameter count in 2022?', 'parameters')


def fixture_store(texts, *, documents=('paper',), parents=False):
    nodes, reads = {}, []
    for doc_id in documents:
        metadata = {'document_id': doc_id, 'source_sha256': 'a' * 64, 'page': 1}
        nodes[doc_id] = SimpleNamespace(node_id=doc_id, kind=SimpleNamespace(value='document'),
            text='', child_ids=list(texts), metadata=dict(metadata))
        for identifier, text in texts.items():
            nodes[identifier] = SimpleNamespace(node_id=identifier, kind=SimpleNamespace(value='paragraph'),
                text=text, child_ids=[], metadata=dict(metadata))

    class Store:
        async def get_node(self, identifier):
            reads.append(identifier)
            return nodes[identifier]

        async def get_context(self, identifier, *, parent_depth, child_depth):
            assert parent_depth == 1 and child_depth == 0
            context = [nodes[identifier]]
            if parents:
                context.append(SimpleNamespace(node_id='parent', kind=SimpleNamespace(value='section'),
                    text='Original page header: Model parameter count in 2022.',
                    metadata=dict(nodes[identifier].metadata)))
            return context

    corpus = SimpleNamespace(documents={doc_id: {'source_sha256': 'a' * 64} for doc_id in documents})
    return SimpleNamespace(store=Store()), corpus, nodes, reads


def run_recovery(pipeline, corpus, *, question=QUESTION, sources=None, raw=None, **kwargs):
    return asyncio.run(recover_question_pages(pipeline, question, corpus,
        {'missing': ['model parameter count']} if raw is None else raw,
        [packet('Old context about a different metric.')] if sources is None else sources, **kwargs))


def test_original_passage_parent_and_citation_identity():
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count in 2022 is 6.1 billion.'}, parents=True)
    selected, trace = run_recovery(pipeline, corpus)
    assert [source.id for source in selected] == ['kohaku:new', 'kohaku:parent']
    assert selected[0].text == nodes['new'].text
    assert selected[0].spans[0].text == nodes['new'].text
    assert selected[0].doc_id == 'paper' and selected[0].page == 1
    assert selected[0].source_sha256 == 'a' * 64
    assert reads == ['paper', 'new']
    assert trace['paid_recovery_calls'] == 0 and not trace['index_rebuilt']


def test_deterministic_ties_scope_navigation_and_question_id_invariance():
    texts = {'wrong': 'Model parameter count in 2021 is 2.',
             'z': 'Model parameter count in 2022 is 3.', 'a': 'Model parameter count in 2022 is 4.'}
    pipeline, corpus, nodes, reads = fixture_store(texts)
    selected, trace = run_recovery(pipeline, corpus)
    again, other_trace = run_recovery(pipeline, corpus, question=replace(QUESTION, id='changed'))
    assert [source.id for source in selected] == ['kohaku:a', 'kohaku:z', 'kohaku:wrong']
    assert selected == again and trace == other_trace
    assert trace['candidate_scores'][0]['score'][0] == 1


def test_non_candidate_document_is_never_scanned_and_duplicate_text_is_not_added():
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count in 2022 is 4.'})
    corpus.documents['gold_only'] = {'source_sha256': 'a' * 64}
    source = packet(nodes['new'].text)
    selected, trace = run_recovery(pipeline, corpus, sources=[source], raw={'missing': [], 'ref_id': ['gold_only']})
    assert not selected and 'gold_only' not in reads
    assert trace['eligible_documents'] == ['paper']


@pytest.mark.parametrize('location,field,value', [
    ('new', 'document_id', 'foreign'), ('new', 'source_sha256', 'b' * 64),
    ('paper', 'source_sha256', None), ('new', 'page', None), ('new', 'page', True)])
def test_source_identity_and_page_fail_closed(location, field, value):
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count.'})
    nodes[location].metadata[field] = value
    with pytest.raises(ContractError):
        run_recovery(pipeline, corpus)


def test_parent_identity_is_authenticated():
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count.'})
    async def context(*args, **kwargs):
        return [SimpleNamespace(kind=SimpleNamespace(value='section'),
            metadata={'document_id': 'foreign', 'source_sha256': 'a' * 64})]
    pipeline.store.get_context = context
    with pytest.raises(ContractError, match='context crossed'):
        run_recovery(pipeline, corpus)


def test_native_sections_inherit_only_verified_root_hash():
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count.'})
    nodes['section'] = SimpleNamespace(node_id='section', kind=SimpleNamespace(value='section'),
        text='Original page header.', child_ids=['new'], metadata={'document_id': 'paper', 'page': 1})
    nodes['paper'].child_ids = ['section']
    async def context(*args, **kwargs):
        return [nodes['new'], nodes['section']]
    pipeline.store.get_context = context
    selected, trace = run_recovery(pipeline, corpus)
    assert selected[1].source_sha256 == 'a' * 64 and reads == ['paper', 'section', 'new']
    nodes['section'].metadata['source_sha256'] = 'b' * 64
    with pytest.raises(ContractError):
        run_recovery(pipeline, corpus)


def test_semantic_production_search_adds_authenticated_pages_before_assessment():
    pipeline, corpus, nodes, _reads = fixture_store(
        {'new': 'Model parameter count in 2022 is over 6.1 billion.'})
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.question_page_recovery = True
    bot.semantic_evidence_chains_enabled = True
    bot.evidence_gap_recovery_enabled = True
    bot.pipeline = pipeline
    bot.corpus = corpus
    bot.last_question_requirements = None
    bot.scope_operand_selection = False
    bot.diagnostics = None
    native = {'evidence': [{'doc_id': 'paper', 'node_id': 'old',
        'text': 'Old context about a different metric.', 'page': 1,
        'metadata': {'document_id': 'paper', 'page': 1, 'source_sha256': 'a' * 64}}]}

    receipt = asyncio.run(bot._search_question_pages_before_assessment(QUESTION, native))

    assert receipt['status'] == 'source_packets_added'
    assert receipt['support_or_identity_promoted'] is False
    assert receipt['provider_requests'] == 0
    assert receipt['selected_ids'] == ['kohaku:new']
    assert native['evidence'][-1]['text'] == nodes['new'].text
    assert native['evidence'][-1]['metadata']['source_sha256'] == 'a' * 64


def test_semantic_production_page_search_is_opt_in():
    bot = KohakuWattBot.__new__(KohakuWattBot)
    bot.question_page_recovery = False
    bot.semantic_evidence_chains_enabled = True
    bot.evidence_gap_recovery_enabled = True
    assert asyncio.run(bot._search_question_pages_before_assessment(QUESTION, {'evidence': []})) is None


def test_packet_and_prompt_byte_caps_skip_oversize_without_truncating():
    texts = {'huge': '2022 model parameter count ' * 10000,
             **{f'item{index}': f'Model parameter count in 2022 is {index}.' for index in range(10)}}
    pipeline, corpus, nodes, reads = fixture_store(texts)
    selected, trace = run_recovery(pipeline, corpus)
    assert len(selected) == PAGE_RECOVERY_LIMITS['packets']
    assert trace['new_prompt_bytes'] <= PAGE_RECOVERY_LIMITS['new_prompt_bytes']
    assert {'id': 'kohaku:huge', 'reason': 'new_prompt_byte_cap'} in trace['rejected_packets']
    assert all(source.text == nodes[source.chunk_id].text for source in selected)


def test_complete_request_check_and_empty_or_unrelated_candidates():
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count in 2022 is 4.'})
    checked = []
    def request_check(prompt):
        checked.append(prompt)
        raise ContractError('Full request exceeds token/byte contract')
    selected, trace = run_recovery(pipeline, corpus, request_check=request_check)
    assert checked and not selected and trace['rejected_packets'][0]['reason'] == 'request_contract'
    selected, trace = run_recovery(pipeline, corpus, sources=[])
    assert not selected and not trace['visited_nodes']
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Unrelated emissions story.'})
    assert not run_recovery(pipeline, corpus)[0]


def test_global_node_document_caps_and_cycles():
    texts = {f'item{index}': 'Model parameter count.' for index in range(2100)}
    pipeline, corpus, nodes, reads = fixture_store(texts)
    nodes['paper'].child_ids += ['paper', 'item0']
    selected, trace = run_recovery(pipeline, corpus)
    assert len(reads) == PAGE_RECOVERY_LIMITS['nodes'] == trace['visited_nodes']
    assert trace['traversal_incomplete'] and len(reads) == len(set(reads))
    documents = [f'doc{index}' for index in range(10)]
    pipeline, corpus, nodes, reads = fixture_store({}, documents=documents)
    sources = [replace(packet('Old context.'), doc_id=doc_id, id=doc_id) for doc_id in documents]
    selected, trace = run_recovery(pipeline, corpus, sources=sources)
    assert trace['eligible_documents'] == documents and reads == documents


def test_missing_descriptions_must_be_strings():
    pipeline, corpus, nodes, reads = fixture_store({})
    with pytest.raises(ContractError):
        run_recovery(pipeline, corpus, raw={'missing': [12]})


def test_disabled_flag_preserves_recovery_output(monkeypatch):
    import wattbot.native.kohaku_recovery as recovery
    async def native(*args):
        return [], {'queries': ['question']}
    async def forbidden(*args, **kwargs):
        pytest.fail('Disabled experiment scanned pages')
    monkeypatch.setattr(recovery, 'recover_native', native)
    monkeypatch.setattr(recovery, 'recover_question_pages', forbidden)
    result = asyncio.run(recover_incomplete(None, QUESTION, None, {}, [], ['Missing passage'], {}))
    assert result == ([], {'queries': ['question'], 'targeted_original_page_tables': [], 'diagnosis': 'Missing passage'})


@pytest.mark.parametrize('value,controlled,span,head', [
    ('true', True, True, 'source_bound_scientific'),
    (True, False, True, 'source_bound_scientific'),
    (True, 'true', True, 'source_bound_scientific'),
    (True, True, False, 'source_bound_scientific'), (True, True, True, 'native')])
def test_experimental_flag_requires_strict_policy(tmp_path, monkeypatch, value, controlled, span, head):
    import wattbot.native.kohaku_production as production
    monkeypatch.setattr(production, 'selected_head', lambda path: head)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'question_page_recovery': value, 'controlled_experiment': controlled,
                                  'source_span_selection': span}))
    with pytest.raises(ContractError, match='Question page recovery'):
        KohakuWattBot(tmp_path, None, None, None, None, policy)


def test_full_callback_integration_recovers_before_second_proof(tmp_path, monkeypatch):
    import wattbot.native.kohaku_production as production
    from wattbot.generation.api_budget import ModelLimit
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count in 2022 is 4.'})
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    monkeypatch.setattr(production.Corpus, 'load', lambda root: corpus)
    monkeypatch.setattr(production, 'preserve_categorical_scope', lambda result, native: result)
    import wattbot.retrieval.source_selection as selection
    from wattbot.grounding.scientific import proof_prompt
    monkeypatch.setattr(selection, 'source_prompt', lambda root, *args, **kwargs: proof_prompt(*args, **kwargs))
    monkeypatch.setattr(selection, 'plain_source_control', lambda *args: {})
    monkeypatch.setattr(selection, 'evaluate_source_bound', lambda root, raw, question, packets:
        {'status': 'answer', 'submission': {'answer_value': '4'}} if raw.get('status') == 'answer' else None)
    async def retrieve(question):
        return SimpleNamespace(snippets=[])
    pipeline.retrieve = retrieve
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'question_page_recovery': True, 'controlled_experiment': True,
                                  'source_span_selection': True}))
    model = KohakuWattBot(tmp_path, None, None, None,
        ModelLimit('vendor/model', '1', '4', 200000), policy)
    model.pipeline = pipeline
    class Completion:
        calls = []
        def __call__(self, system, prompt):
            self.calls.append(prompt)
            if len(self.calls) == 1:
                return {'content': json.dumps({'status': 'insufficient', 'missing': ['model parameter count']})}
            assert 'Model parameter count in 2022 is 4.' in prompt
            return {'content': '{"status":"answer"}'}
    result, calls = asyncio.run(model.refine_native(QUESTION,
        {'status': 'abstain', 'submission': {'answer_value': 'is_blank'}, 'evidence': [
            {'doc_id': 'paper', 'node_id': 'old', 'text': 'Old context about a different metric.',
             'page': 1, 'metadata': {'source_sha256': 'a' * 64}}]}, complete=Completion()))
    assert len(calls) == 2
    assert result['recovery_trace']['question_page_recovery']['selected_ids'] == ['kohaku:new']


def test_accepted_proof_does_not_trigger_recovery():
    calls = []
    def recover(*args):
        pytest.fail('Accepted proof must not run recovery')
    result = refine(QUESTION, {'submission': {}, 'status': 'answer'}, [packet('Source text.')],
        lambda *args: calls.append(args) or {'content': '{"status":"answer"}'},
        proof_evaluator=lambda *args: {'status': 'answer', 'submission': {'answer_value': '0'}},
        recover_proof=recover)
    assert result['submission']['answer_value'] == '0' and len(calls) == 1


def test_real_source_proof_recovers_missing_operand_in_production_callback(tmp_path, monkeypatch):
    from pathlib import Path
    import wattbot.native.kohaku_production as production
    from wattbot.generation.api_budget import ModelLimit
    from test_scientific import answer, numeric_fact
    root = Path(__file__).resolve().parents[1]
    pipeline, corpus, nodes, reads = fixture_store({'new': 'The model used 4 kWh in 2022.'})
    async def retrieve(question):
        return SimpleNamespace(snippets=[])
    pipeline.retrieve = retrieve
    monkeypatch.setattr(production, 'selected_head', lambda path: 'source_bound_scientific')
    monkeypatch.setattr(production.Corpus, 'load', lambda path: corpus)
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps({'question_page_recovery': True, 'controlled_experiment': True,
                                  'source_span_selection': True}))
    model = KohakuWattBot(root, None, None, None, ModelLimit('vendor/model', '1', '4', 200000), policy)
    model.pipeline = pipeline
    question = Question('fixture', 'How much energy did the model use in 2022?', 'kWh')
    calls = []
    class Completion:
        def __init__(self):
            self.calls = calls
        def __call__(self, system, prompt):
            calls.append(prompt)
            if len(calls) == 1:
                raw = {'status': 'insufficient', 'missing': ['Energy operand in 2022']}
            else:
                assert 'The model used 4 kWh in 2022.' in prompt
                raw = answer([dict(numeric_fact('energy', '4', 'kWh'), evidence_id='kohaku:new')], {'fact': 'energy'})
            return {'content': json.dumps(raw)}
    native = {'status': 'abstain', 'submission': {'id': 'fixture', 'answer_value': 'is_blank',
        'answer_unit': 'kWh', 'ref_id': 'is_blank', 'explanation': 'Missing source quantity.'},
        'evidence': [{'doc_id': 'paper', 'node_id': 'old', 'text': 'Earlier unrelated energy context.',
                      'page': 1, 'metadata': {'source_sha256': 'a' * 64}}]}
    result, calls = asyncio.run(model.refine_native(question, native, complete=Completion()))
    assert result['submission']['answer_value'] == '4'
    assert result['submission']['ref_id'] == '["paper"]' and len(calls) == 2
    assert result['facts'][0]['evidence_id'] == 'kohaku:new'
    assert result['facts'][0]['page'] == 1 and result['facts'][0]['source_sha256'] == 'a' * 64
    assert result['facts'][0]['original_quote'] == nodes['new'].text


def test_wrong_page_cannot_supply_an_operand_from_another_page():
    from wattbot.contracts import EvidenceError
    from wattbot.grounding.scientific import evaluate_proof
    from test_scientific import answer, numeric_fact
    pipeline, corpus, nodes, reads = fixture_store({'page1': 'Model energy is 2 kWh in 2022.',
                                                   'page2': 'Model energy is 7 kWh in 2022.'})
    nodes['page2'].metadata['page'] = 2
    selected, trace = run_recovery(pipeline, corpus)
    by_id = {source.id: source for source in selected}
    raw = answer([dict(numeric_fact('energy', '7', 'kWh'), evidence_id='kohaku:page1')], {'fact': 'energy'})
    question = Question('fixture', 'Energy?', 'kWh')
    with pytest.raises(EvidenceError, match='original numeric token'):
        evaluate_proof(raw, question, selected)
    raw['facts'][0]['evidence_id'] = 'kohaku:page2'
    result = evaluate_proof(raw, question, selected)
    assert result['facts'][0]['page'] == by_id['kohaku:page2'].page == 2


def test_actual_request_context_bound_rejects_addition_without_erasing_base():
    from wattbot.generation.api_budget import ModelLimit
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model parameter count in 2022 ' * 60})
    source = packet('Base source must remain unchanged.')
    before = replace(source)
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_request_bytes=1100)
    def request_check(prompt):
        limits.request({'model': limits.model, 'messages': [{'role': 'user', 'content': prompt}], 'max_tokens': 100})
    selected, trace = run_recovery(pipeline, corpus, sources=[source], request_check=request_check)
    assert not selected and trace['rejected_packets'][0]['reason'] == 'request_contract'
    assert source == before


def test_unhelpful_or_conflicting_context_does_not_manufacture_answer():
    pipeline, corpus, nodes, reads = fixture_store({'a': 'Model parameter count in 2022 is 4.',
                                                   'b': 'Model parameter count in 2022 is 9.'})
    source = packet('The model was studied in 2022.')
    native = {'status': 'abstain', 'submission': {'answer_value': 'is_blank', 'ref_id': 'is_blank'}}
    calls, recoveries = [], []
    def recover(raw, packets, issues):
        recovered, trace = run_recovery(pipeline, corpus, sources=packets, raw=raw)
        recoveries.append(trace)
        return recovered, trace
    def complete(*args):
        calls.append(args)
        return {'content': json.dumps({'status': 'insufficient', 'missing': ['Contradictory scoped counts; no supported resolution']})}
    result = refine(QUESTION, native, [source], complete, recover_proof=recover)
    assert result['submission'] == native['submission'] and len(calls) == 2 and len(recoveries) == 1
    assert result['verification'] == 'unverified_native_fallback'
    assert {item['text'] for item in result['evidence']} >= {nodes['a'].text, nodes['b'].text}


def test_missing_denominator_remains_unanswered_after_recovery():
    from test_scientific import answer, numeric_fact
    pipeline, corpus, nodes, reads = fixture_store({'new': 'Model training energy in 2022 is 4 kWh.'})
    question = Question('fixture', 'Ratio of model training energy to inference energy in 2022?', '1')
    selected, trace = run_recovery(pipeline, corpus, question=question)
    raw = answer([dict(numeric_fact('training', '4', 'kWh'), evidence_id='kohaku:new')],
        {'op': 'divide', 'args': [{'fact': 'training'}, {'fact': 'inference'}]})
    native = {'status': 'abstain', 'submission': {'answer_value': 'is_blank', 'ref_id': 'is_blank'}}
    result = refine(question, native, selected, lambda *args: {'content': json.dumps(raw)})
    assert result['submission'] == native['submission']
    assert result['verification'] == 'unverified_native_fallback'


def test_retrieved_distractor_documents_do_not_automatically_enter_citations():
    from wattbot.grounding.scientific import evaluate_proof
    from test_scientific import answer, numeric_fact
    source = packet('Energy is 2 kWh.')
    distractor = replace(packet('Another model uses 8 kWh.'), id='other', doc_id='other_paper', page=8)
    raw = answer([numeric_fact('used', '2', 'kWh'),
                  dict(numeric_fact('unused', '8', 'kWh'), evidence_id='other')], {'fact': 'used'})
    result = evaluate_proof(raw, Question('fixture', 'Energy?', 'kWh'), [source, distractor])
    assert result['submission']['ref_id'] == '["paper"]'
    assert len(result['facts']) == 1 and result['facts'][0]['page'] == 1


def test_scope_distractor_saturation_is_an_explicit_candidate_limitation():
    question = Question('fixture', 'How much energy did Cedar use in 2022?', 'kWh')
    texts = {f'wrong{index}': f'Other energy models did use much energy in 2022: {index} kWh.' for index in range(7)}
    texts['target'] = 'Cedar consumed 4 kWh during 2022.'
    pipeline, corpus, nodes, reads = fixture_store(texts)
    selected, trace = run_recovery(pipeline, corpus, question=question)
    assert len(selected) == PAGE_RECOVERY_LIMITS['packets']
    assert 'kohaku:target' not in trace['selected_ids']
    assert all('Other' in source.text for source in selected)


@pytest.mark.parametrize('text,question_text', [
    ('Cedar used 9 kWh in 2021.', 'How much energy did Cedar use in 2022?'),
    ('Birch used 9 kWh in 2022.', 'How much energy did Cedar use in 2022?')])
def test_source_membership_is_not_general_year_or_entity_entailment(text, question_text):
    from pathlib import Path
    from wattbot.retrieval.source_selection import evaluate_source_bound
    from test_scientific import answer, numeric_fact
    raw = answer([numeric_fact('energy', '9', 'kWh')], {'fact': 'energy'})
    result = evaluate_source_bound(Path(__file__).resolve().parents[1], raw,
        Question('fixture', question_text, 'kWh'), [packet(text)])
    assert result['submission']['answer_value'] == '9'
    assert result['facts'][0]['semantic_scope_and_unit_binding_are_model_assessed'] is True


def test_wrong_table_header_unit_is_still_rejected():
    from wattbot.contracts import EvidenceError
    from wattbot.grounding.scientific import evaluate_proof
    from test_scientific import answer, numeric_fact
    source = packet('| Model | kWh | liters |\n|---|---|---|\n| Cedar | 2 | 9 |')
    raw = answer([numeric_fact('energy', '9', 'kWh', cell={'row': 0, 'column': 2})], {'fact': 'energy'})
    with pytest.raises(EvidenceError, match='source/header'):
        evaluate_proof(raw, Question('fixture', 'Energy?', 'kWh'), [source])
