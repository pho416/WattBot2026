from decimal import Decimal

import pytest

from wattbot import cp_evirag_retrieval as er
from wattbot import cp_evirag_graph as eg

TAIL = '\n\nReturn STRICT JSON with the following keys:\n- explanation'


def req(blocks):
    ctx = 'Question: q?\n\nContext:\n' + '\n---\n'.join(blocks)
    return {'model': 'm', 'provider': {'only': ['x']}, 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': ctx + TAIL}]}


ORIG = ['[ref_id=a1] Alpha model used 10 MWh to train on the cluster in 2020.', '[ref_id=b2] Beta inference cost table | 3 Wh per query.']


def test_role_query_request_uses_upstream_instruction_and_disables_reasoning():
    body = er.role_query_request(req(ORIG), 'How much energy?')
    assert body['model'] == 'm' and body['provider'] == {'only': ['x']} and body['reasoning'] == {'enabled': False} and body['temperature'] == 0
    u = body['messages'][1]['content']
    for name, _, aim in er.ROLES:
        assert f'- {name}: Write one short scientific search query for {aim} about: How much energy?. Return the query only.' in u
    assert [r[:2] for r in er.ROLES] == [('precision', 3), ('recall', 5), ('skeptic', 4), ('counterfactual', 3)]


def test_parse_role_queries_falls_back_to_question_like_upstream():
    got = er.parse_role_queries('```json\n{"precision": "alpha training energy MWh", "recall": "", "skeptic": 5}\n```', 'Q?')
    assert got == {'precision': 'alpha training energy MWh', 'recall': 'Q?', 'skeptic': 'Q?', 'counterfactual': 'Q?'}
    assert er.parse_role_queries('garbage', 'Q?') == {n: 'Q?' for n, _, _ in er.ROLES}


def test_split_context_keeps_inline_ref_mentions_in_block():
    r = req(['[ref_id=a1] text citing [ref_id=zz] inline', '[ref_id=b2] second'])
    head, blocks, tail = er.split_context(r)
    assert head.endswith('Context:\n') and blocks == ['[ref_id=a1] text citing [ref_id=zz] inline', '[ref_id=b2] second'] and tail == TAIL


def fake_embed(texts):
    keys = ['energy', 'criticism', 'population', 'water']
    return [[1.0 + t.lower().count(k) * 5 if j == i else 0.1 for j in range(4)] if False else [t.lower().count(k) + 0.01 for k in keys] for i, t in enumerate(texts)]


def test_role_select_preserves_original_excludes_visible_and_tracks_provenance():
    orig = req(ORIG)
    pool = req([ORIG[0],                                                         # already visible -> excluded
                '[ref_id=c3] Energy energy measurement of training runs for large language models in data centers.',
                '[ref_id=d4] Criticism: criticism of energy estimates that overstate emissions by an order of magnitude.',
                '[ref_id=e5] Population of water water usage in a different population of hyperscale data centers.'])
    rq = {'precision': 'energy', 'recall': 'energy', 'skeptic': 'criticism', 'counterfactual': 'population water'}
    out, rc = er.role_select(orig, pool, rq, fake_embed)
    old, new = orig['messages'][1]['content'], out['messages'][1]['content']
    assert new.startswith(old[:old.index(TAIL)]) and new.endswith(TAIL)            # original context verbatim, tail untouched
    assert orig['messages'][1]['content'] == old and out['messages'][0] == orig['messages'][0]
    assert rc['status'] == 'applied' and rc['pool_new'] == 3 and new.count('[ref_id=a1]') == 1
    refs = [a['ref_id'] for a in rc['admitted']]
    assert set(refs) == {'c3', 'd4', 'e5'} and len(refs) == 3                    # union, first-occurrence de-duplication
    assert rc['admitted'][0]['roles'][0]['role'] == 'precision'                   # role order
    assert all(a['head'] and not a['head'].startswith('[ref_id') for a in rc['admitted'])
    assert '\n---\n[ref_id=c3] Energy energy measurement' in new


def test_role_select_no_change_and_byte_budget():
    orig = req(ORIG)
    same, rc = er.role_select(orig, req(ORIG), {n: 'x' for n, _, _ in er.ROLES}, fake_embed)
    assert same is orig and rc['status'] == 'no_change'
    big = req(['[ref_id=z9] ' + 'energy ' * 300])
    same2, rc2 = er.role_select(orig, big, {n: 'energy' for n, _, _ in er.ROLES}, fake_embed, byte_budget=500)
    assert same2 is orig and rc2['status'] == 'no_change' and rc2['skipped_byte_budget'] == 1


def test_graph_boost_forces_new_role_passage_into_graph():
    blocks = [f'[ref_id=r{i}] energy training question words {i} 5 MWh' for i in range(12)] + ['[ref_id=new] unrelated sentence about rebound']
    r = req(blocks)
    base = eg.select_passages(r, 'energy training question words', k=10)
    assert 'new' not in [p['ref_id'] for p in base]
    boosted = eg.select_passages(r, 'energy training question words', k=10, boost=['unrelated sentence about rebound'])
    assert 'new' in [p['ref_id'] for p in boosted] and len(boosted) == 10


def test_shared_cap_counts_in_flight_across_workers(tmp_path, monkeypatch):
    import importlib.util, sys, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / 'repro/cp_runtime/evirag_retrieval_regen.py'
    spec = importlib.util.spec_from_file_location('err', p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    a = m.SharedCap(tmp_path / 'cap.json', Decimal('0.10')); b = m.SharedCap(tmp_path / 'cap.json', Decimal('0.10'))
    a.reserve(Decimal('0.04')); b.reserve(Decimal('0.04'))                       # two workers in flight: 0.08
    with pytest.raises(m.CapReached):
        a.reserve(Decimal('0.04'))                                               # 0.12 > 0.10 although nothing committed yet
    a.settle(Decimal('0.003'), Decimal('0.04')); b.settle(Decimal('0.04'), Decimal('0.04'))   # b: uncertain -> full reservation
    a.reserve(Decimal('0.04'))                                                   # 0.043 + 0.04 <= 0.10
    with pytest.raises(m.CapReached):
        b.reserve(Decimal('0.04'))
