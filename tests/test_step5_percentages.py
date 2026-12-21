"""Source-bound percentage acceptance; no model or provider effects."""
import copy
from dataclasses import asdict
from decimal import Decimal

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.grounding.operand_verification import verify_operand_bindings
from wattbot.grounding.scientific import evaluate_proof
from wattbot.retrieval.source_selection import evaluate_source_bound
from test_scientific import answer, numeric_fact
from test_operand_verification import packet
from test_semantic_proof_integration import ROOT


def efficiency_fixture(text='Alpha efficiency was 25%.', value='25', source_unit='%',
        question='Alpha efficiency?', answer_unit='%'):
    source = packet(text)
    raw = answer([numeric_fact('efficiency', value, source_unit)], {'fact': 'efficiency'})
    return Question('percentage_fixture', question, answer_unit), [source], raw


def checked(question, sources, raw):
    proof = evaluate_source_bound(ROOT, raw, question, sources)
    proof['operand_binding_verification'] = verify_operand_bindings(question, proof, sources)
    return proof


@pytest.mark.parametrize('text,value', [
    ('Alpha efficiency was 25%.', '25'),
    ("Alpha's efficiency is 25 percent.", '25'),
    ('Alpha efficiency was 25.125%.', '25.125'),
    ('Alpha training efficiency was 25%.', '25'),
])
def test_direct_reported_efficiency_percentage(text, value):
    q, sources, raw = efficiency_fixture(text, value, question='Alpha training efficiency?' if 'training' in text else 'Alpha efficiency?')
    snapshot = copy.deepcopy([asdict(p) for p in sources])
    proof = checked(q, sources, raw)
    assert Decimal(proof['submission']['answer_value']) == Decimal(value)
    assert proof['operand_binding_verification']['status'] == 'source_constraints_checked'
    fact = proof['facts'][0]
    assert sources[0].text[fact['source_start']:fact['source_end']] == fact['original_quote']
    assert [asdict(p) for p in sources] == snapshot


@pytest.mark.parametrize('case', [
    'invented_value', 'rounded_value', 'wrong_subject', 'third_party_subject', 'wrong_metric',
    'negation', 'conditional', 'modal', 'question_in_source', 'proposed', 'wrong_unit',
    'unknown_source', 'percent_points_as_percentage', 'relative_change_as_level', 'incompatible_denominator',
    'different_population', 'forged_provenance',
    'missing_population', 'implicit_rate_denominator',
])
def test_direct_percentage_rejects_unsupported_value_or_attribution(case):
    q, sources, raw = efficiency_fixture()
    if case == 'invented_value': raw['facts'][0]['value'] = '75'
    elif case == 'rounded_value':
        q, sources, raw = efficiency_fixture('Alpha efficiency was 25.125%.', '25.13')
    elif case == 'wrong_subject':
        q, sources, raw = efficiency_fixture('Beta efficiency was 25%.')
    elif case == 'third_party_subject':
        q, sources, raw = efficiency_fixture('Alpha reports Beta efficiency was 25%.')
    elif case == 'wrong_metric':
        q, sources, raw = efficiency_fixture('Alpha failure rate was 25%.')
    elif case == 'negation':
        q, sources, raw = efficiency_fixture('Alpha efficiency was not 25%.')
    elif case == 'conditional':
        q, sources, raw = efficiency_fixture('If Alpha efficiency was 25%, a test would run.')
    elif case == 'modal':
        q, sources, raw = efficiency_fixture('Alpha efficiency might be 25%.')
    elif case == 'question_in_source':
        q, sources, raw = efficiency_fixture('Was Alpha efficiency 25%?')
    elif case == 'proposed':
        q, sources, raw = efficiency_fixture('Alpha proposed efficiency was 25%.')
    elif case == 'wrong_unit': raw['facts'][0]['unit'] = 'kWh'
    elif case == 'unknown_source': raw['facts'][0]['evidence_id'] = 'unprovided'
    elif case == 'percent_points_as_percentage':
        q, sources, raw = efficiency_fixture('Alpha efficiency increased by 25 percentage points.')
    elif case == 'relative_change_as_level':
        q, sources, raw = efficiency_fixture('Alpha efficiency increased by 25%.')
    elif case == 'incompatible_denominator':
        q, sources, raw = efficiency_fixture('Alpha efficiency was 25% per hour.')
        raw['facts'][0]['unit'] = '%/hour'
    elif case == 'different_population':
        q, sources, raw = efficiency_fixture('Alpha efficiency for children was 25%.', question='Alpha efficiency for adults?')
    elif case == 'missing_population':
        q, sources, raw = efficiency_fixture(question='Alpha efficiency for adults?')
    elif case == 'implicit_rate_denominator':
        q, sources, raw = efficiency_fixture('Alpha efficiency was 25% per hour.')
    elif case == 'forged_provenance':
        proof = evaluate_source_bound(ROOT, raw, q, sources)
        sources[0].source_sha256 = 'b' * 64
        with pytest.raises(EvidenceError, match='provenance'):
            verify_operand_bindings(q, proof, sources)
        return
    with pytest.raises((ContractError, EvidenceError)):
        checked(q, sources, raw)


@pytest.mark.parametrize('question,expression', [
    ('Alpha efficiency?', {'op': 'divide', 'args': [{'fact': 'efficiency'}, {'fact': 'efficiency'}]}),
    ('What is the relative percentage change in Alpha efficiency?', {'fact': 'efficiency'}),
    ('What is the percentage-point difference in Alpha efficiency?', {'fact': 'efficiency'}),
    ('What is Alpha efficiency divided by Beta efficiency?', {'fact': 'efficiency'}),
    ('How much higher is Alpha efficiency?', {'fact': 'efficiency'}),
])
def test_direct_level_cannot_substitute_for_ratio_or_change(question, expression):
    q, sources, raw = efficiency_fixture(question=question)
    raw['expression'] = expression
    with pytest.raises((ContractError, EvidenceError)):
        checked(q, sources, raw)


@pytest.mark.parametrize('explicit_dimensionless_label', [True, False])
def test_fraction_conversion_requires_a_source_bound_dimensionless_label(explicit_dimensionless_label):
    text = 'Alpha efficiency was 0.25' + (' as a dimensionless fraction.' if explicit_dimensionless_label else ' as reported.')
    q, sources, raw = efficiency_fixture(text,
        value='.25', source_unit='1')
    raw['facts'][0]['unitless_rationale'] = 'The source explicitly labels a dimensionless fraction.'
    proof = evaluate_source_bound(ROOT, raw, q, sources)
    assert proof['submission']['answer_value'] == '25'
    if explicit_dimensionless_label:
        assert verify_operand_bindings(q, proof, sources)['status'] == 'source_constraints_checked'
    else:
        # A model-supplied unitless rationale cannot invent an original unit.
        with pytest.raises(EvidenceError): verify_operand_bindings(q, proof, sources)


@pytest.mark.parametrize('denominator_unit,accepted', [('kWh', True), ('liters', False)])
def test_computed_energy_ratio_preserves_authoritative_dimensions(denominator_unit, accepted):
    sources = [packet('Alpha training energy was 2 kWh.', id='first', doc='alpha'),
               packet('Beta training energy was 8 '+denominator_unit+'.', id='second', doc='beta')]
    q = Question('ratio_percentage', 'Alpha training energy divided by Beta training energy as a percentage?', '%')
    raw = answer([dict(numeric_fact('left','2','kWh'), evidence_id='first'),
                  dict(numeric_fact('right','8',denominator_unit), evidence_id='second')],
                  {'op':'divide','args':[{'fact':'left'},{'fact':'right'}]})
    if accepted:
        assert checked(q, sources, raw)['submission']['answer_value'] == '25'
    else:
        with pytest.raises(EvidenceError): checked(q, sources, raw)


@pytest.mark.parametrize('wrong_column', [False, True])
def test_reported_table_efficiency_keeps_exact_column_identity(wrong_column):
    from test_pdf_tables import native_fixture, numeric_proof
    from wattbot.corpus.pdf_tables import table_packet
    native = native_fixture()
    native.header.names = ['Model', 'Efficiency (%)', 'Failure rate (%)']
    native.extract = lambda: [native.header.names, ['Alpha', '25', '25'], ['Beta', '20', '8']]
    source = table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)
    q = Question('efficiency_table', 'Alpha efficiency?', '%')
    raw = numeric_proof(source, value='25', unit='%', column=2 if wrong_column else 1)
    if wrong_column:
        with pytest.raises(EvidenceError): checked(q, [source], raw)
    else:
        assert checked(q, [source], raw)['submission']['answer_value'] == '25'


@pytest.mark.parametrize('operand_guard', [False, True])
def test_efficiency_canonical_refine_keeps_source_proof_and_off_prompt(monkeypatch, operand_guard):
    import json
    from test_semantic_proof_integration import fixture_native, invoke, run, Completion
    from wattbot.grounding.scientific import native_packets
    from wattbot.retrieval.source_selection import source_prompt
    from types import SimpleNamespace
    import hashlib
    q = Question('efficiency_canonical', 'Alpha efficiency?', '%')
    native = fixture_native()
    native['evidence'] = [native['evidence'][1]]
    native['evidence'][0]['text'] = 'Alpha efficiency was 25%.'
    native['submission'].update(id=q.id, answer_value='25', answer_unit='%')
    raw = copy.deepcopy(Completion().response)
    raw['facts'][0].update(value='25', unit='%', scope_rationale='Alpha efficiency is directly reported.')
    raw['explanation'] = 'Alpha efficiency was 25%.'
    corpus = SimpleNamespace(documents={'model-paper': {'source_sha256': hashlib.sha256(b'model-paper').hexdigest()}})
    capture = []
    result, completion, _bot = run(invoke(monkeypatch, native_override=native,
        question=q, response=raw, operand_guard=operand_guard, verifier_capture=capture,
        corpus_override=corpus))
    assert result['submission']['answer_value'] == '25'
    assert capture[0]['decision'] == 'accepted'
    assert completion.requests[0][1] == source_prompt(ROOT, q, native_packets(native, corpus))
    if operand_guard:
        assert result['operand_binding_verification']['status'] == 'source_constraints_checked'
    else:
        assert 'operand_binding_verification' not in result
    assert [p['id'] for p in json.loads(completion.requests[0][1])['original_sources']] == [p['id'] for p in capture[0]['packets']]
