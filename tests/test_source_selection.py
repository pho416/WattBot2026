"""Verbatim source-native span recovery, never semantic paraphrase repair."""
from pathlib import Path

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.grounding.scientific import evaluate_proof
from wattbot.retrieval.source_selection import evaluate_source_bound, rate_requirements, source_coordinates, source_prompt
from wattbot.native.kohaku_recovery import recover_source_hierarchy
from types import SimpleNamespace
import asyncio
from test_scientific import answer, packet

ROOT = Path(__file__).resolve().parents[1]


def test_unique_quote_selects_real_span_and_line_end():
    source = packet('Earlier context.\nA scope statement spans\n two original lines.\nOther context.')
    selected = source_coordinates(ROOT, source, 'A scope statement spans two original lines.')
    assert selected['lines'] == [2, 3]
    assert source.text[selected['start']:selected['end']] == selected['original_quote']
    assert selected['original_quote'] == 'A scope statement spans\n two original lines.'
    with pytest.raises(EvidenceError):
        source_coordinates(ROOT, source, 'A scope assertion spans two original lines.')
    with pytest.raises(EvidenceError):
        source_coordinates(ROOT, packet('Repeated. Repeated.'), 'Repeated.')


def test_boolean_incomplete_line_pair_is_losslessly_recovered():
    source = packet('Other evidence.\nMulti-device behavior\n may differ.\nLast line.')
    question = Question('example', 'True or False: behavior must hold for multiple devices.', 'is_blank')
    raw = answer([dict(id='assertion', evidence_id='source', lines=[2, 2],
        text='Multi-device behavior may differ.', scope_rationale='Source states behavior may differ.')],
        {'op': 'statement', 'fact': 'assertion', 'verdict': 'contradicted', 'rationale': 'Not guaranteed.'}, 'boolean')
    with pytest.raises(EvidenceError):
        evaluate_proof(raw, question, [source])
    result = evaluate_source_bound(ROOT, raw, question, [source])
    assert result['submission']['answer_value'] == '0'
    assert result['source_coordinate_selection'][0]['selected_source_span']['lines'] == [2, 3]
    assert raw['facts'][0]['lines'] == [2, 2]


def test_boolean_copied_lines_preserve_verdict_and_original_citation():
    source = packet('Experimental behavior may differ.')
    raw = answer([dict(id='assertion', evidence_id='source', lines=[1, 1], quote_lines=True,
        scope_rationale='Original scope assertion.')],
        {'op': 'statement', 'fact': 'assertion', 'verdict': 'contradicted', 'rationale': 'Not guaranteed.'}, 'boolean')
    result = evaluate_source_bound(ROOT, raw, Question('example', 'True or False: guaranteed?', 'is_blank'), [source])
    assert result['submission']['answer_value'] == '0'
    assert result['facts'][0]['text'] == source.text
    assert result['submission']['ref_id'] == '["paper"]'
    raw['answer_type'] = 'categorical'
    with pytest.raises(ContractError):
        evaluate_source_bound(ROOT, raw, Question('example', 'Which term?', 'is_blank'), [source])


def test_finqa_navigation_remains_separate_from_original_sources():
    source = packet('| Metric | kWh |\n|---|---|\n| Energy | 2 |')
    prompt = source_prompt(ROOT, Question('example', 'Energy?', 'kWh'), [source])
    assert 'finqa_source_row_navigation' in prompt
    assert 'semantic_completeness_is_model_assessed' in prompt


def test_entity_requires_the_question_rate_not_a_nearby_scenario():
    question = Question('example', 'Which accelerator is idle at a request rate of 2-3 per second?', 'is_blank')
    source = packet('At 0-1 req/s Device-A is idle.\nAt 2–3 requests/s Device-B is idle.')
    raw = answer([dict(id='device', evidence_id='source', lines=[1, 1], text='Device-A',
        scope_rationale='Device at low request rate.')], {'fact': 'device'}, 'categorical')
    with pytest.raises(EvidenceError, match='request-rate range'):
        evaluate_source_bound(ROOT, raw, question, [source])
    raw['facts'][0].update(lines=[2, 2], text='Device-B')
    proof = evaluate_source_bound(ROOT, raw, question, [source])
    assert proof['submission']['answer_value'] == 'Device-B'
    assert proof['source_bound_rate_requirements'][0]['lower'] == '2'
    assert rate_requirements(Question('example', 'Which model has 2-3 layers?', 'is_blank')) == []


def test_scoped_recovery_uses_native_tree_not_flat_neighbors_or_gold():
    question = Question('example', 'Which device is idle at 2-3 per second?', 'is_blank')
    original = packet('At 0-1 req/s Device-A is idle.')
    metadata = {'document_id': 'paper', 'page': 1, 'source_sha256': 'a'*64}
    def node(identifier, kind, text, children=()):
        return SimpleNamespace(node_id=identifier, kind=SimpleNamespace(value=kind),
            text=text, child_ids=list(children), metadata=metadata)
    nodes = {'paper': node('paper', 'document', '', ['section']),
        'section': node('section', 'section', '', ['old', 'scoped']),
        'old': node('old', 'paragraph', original.text),
        'scoped': node('scoped', 'paragraph', 'At 2.0–3.0 requests/s Device-B is idle.')}
    observed = []
    class Store:
        async def get_node(self, identifier):
            observed.append(identifier)
            return nodes[identifier]
        async def get_context(self, identifier, *, parent_depth, child_depth):
            assert parent_depth == 1 and child_depth == 0
            return [nodes[identifier]]
    pipeline = SimpleNamespace(store=Store())
    corpus = SimpleNamespace(documents={'paper': {'source_sha256': 'a'*64}})
    recovered, trace = asyncio.run(recover_source_hierarchy(pipeline, question, corpus,
        {'facts': [{'evidence_id': 'source'}]}, [original]))
    assert observed == ['paper', 'section', 'old', 'scoped']
    assert recovered[0].text == nodes['scoped'].text
    assert trace[0]['selected_native_paragraphs'] == ['scoped']
