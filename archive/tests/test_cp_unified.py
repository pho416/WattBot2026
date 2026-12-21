import asyncio
import json
import sys
import types

import pytest

from wattbot_research import cp_unified_planner as up
from wattbot_research import cp_unified_answer as ua
from wattbot_research.cp_p0_contract import PLANNER_SYSTEM_PROMPT


def test_unified_planner_prompt_extends_p0_with_grounded_roles():
    body = up.build_unified_planner_request('m', 'Q?')
    sysmsg = body['messages'][0]['content']
    assert sysmsg.startswith(PLANNER_SYSTEM_PROMPT.split(' Return ONLY')[0]) and body['messages'][1]['content'] == 'Q?'
    for name, _, aim in up.ROLES:
        assert f'{name}: {aim}' in sysmsg
    assert 'grounded' in sysmsg and 'unit' in sysmsg and 'scope' in sysmsg and '"queries"' in sysmsg
    assert up.ROLE_DEPTH == {'precision': 3, 'recall': 5, 'skeptic': 4, 'counterfactual': 3}


def test_parse_unified_planner_object_array_and_fallbacks():
    obj = {'queries': ['a b', ' ', 'c', 'd', 'e'], 'precision': 'p', 'recall': '', 'skeptic': 's'}
    got = up.parse_unified_planner('```json\n' + json.dumps(obj) + '\n```', 'Q?')
    assert got['queries'] == ['a b', 'c', 'd'] and got['planner_status'] == 'success'
    assert got['role_queries'] == {'precision': 'p', 'recall': 'Q?', 'skeptic': 's', 'counterfactual': 'Q?'}
    arr = up.parse_unified_planner('["x", "y"]', 'Q?')
    assert arr['queries'] == ['x', 'y'] and arr['planner_status'] == 'decomposition_fallback_array'
    bad = up.parse_unified_planner('', 'Q?')
    assert bad['queries'] == ['Q?'] and bad['fallback_used'] and set(bad['role_queries'].values()) == {'Q?'}


def test_merge_queries_dedupes_and_tags_roles():
    final, role_of = up.merge_queries(['a', 'b', 'a'], {'precision': 'a', 'recall': 'r', 'skeptic': 'r', 'counterfactual': 'c'})
    assert final == ['a', 'b', 'r', 'c'] and role_of == {'r': 'recall', 'c': 'counterfactual'}


def test_dense_role_depth_hook_limits_only_role_queries(monkeypatch):
    calls = []

    class Store:
        async def search(self, vector, k, **kw):
            calls.append((vector, k)); return []

    class Planner:
        async def plan(self, q):
            return ['p0 query', 'role query', 'other']

    class RAGPipeline:
        def __init__(self):
            self._store, self._planner = Store(), Planner()

        async def retrieve(self, question, *, top_k=None, bm25_top_k=None):
            for i, q in enumerate(await self._planner.plan(question)):
                await self._store.search(i, k=16, kinds=None)
            return 'ok'
    kp = types.ModuleType('kohakurag.pipeline'); kp.RAGPipeline = RAGPipeline
    monkeypatch.setitem(sys.modules, 'kohakurag', types.ModuleType('kohakurag')); monkeypatch.setitem(sys.modules, 'kohakurag.pipeline', kp)
    from wattbot.retrieval import role_depth as ur
    pipe = RAGPipeline()
    with ur.role_dense_depth({'role query': 3}):
        assert asyncio.run(pipe.retrieve('Q')) == 'ok'
    assert calls == [(0, 16), (1, 3), (2, 16)]
    assert 'search' not in vars(pipe._store)                                     # instance patch removed
    calls.clear(); asyncio.run(pipe.retrieve('Q'))
    assert calls == [(0, 16), (1, 16), (2, 16)]                                  # outside the block: production depth


def _env(answers):
    seq = iter(answers)
    calls = []

    def dispatch(body):
        calls.append(body)
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': next(seq)}}]}
    parse = lambda raw, q, u, deterministic_v2=True: {'answer_value': raw, 'ref_id': ['a1']}          # noqa: E731
    ground = lambda p, visible_refs, metadata_index: (p, {'ok': True})                                 # noqa: E731
    return calls, dict(dispatch=dispatch, parse_native_answer=parse, validate_and_ground_citations=ground, metadata_index={})


REQ = {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'Question: q\n\nContext:\n[ref_id=a1] x 5\n\nReturn STRICT JSON'}]}


def test_answer_stage_single_call_when_supported(monkeypatch):
    monkeypatch.setattr(ua, 'should_run_layer2_citation_lock', lambda p, g: False)
    calls, kw = _env(['42'])
    res = ua.run_unified_answer_stage(REQ, 'What is x?', 'kWh', **kw)
    assert len(calls) == 1 and res['output']['answer_value'] == '42' and res['selection']['decision'] == 'SINGLE_CALL'


def test_answer_stage_blank_triggers_targeted_samples_and_keeps_supported_abstention(monkeypatch):
    monkeypatch.setattr(ua, 'should_run_layer2_citation_lock', lambda p, g: False)
    calls, kw = _env(['is_blank', '7', 'is_blank'])
    res = ua.run_unified_answer_stage(REQ, 'What is x?', 'kWh', **kw)
    assert len(calls) == 3 and res['selection']['trigger'] == 'unsupported_answer' and res['output']['answer_value'] == 'is_blank'
    assert ua.EVIDENCE_CENTRIC in calls[1]['messages'][0]['content'] and ua.SKEPTIC in calls[2]['messages'][0]['content']
    calls, kw = _env(['is_blank', '7', '7'])
    assert ua.run_unified_answer_stage(REQ, 'What is x?', 'kWh', **kw)['output']['answer_value'] == '7'


def test_cross_source_contradiction_detection():
    g = {'claims': [{'id': 'c1', 'doc_id': 'a'}, {'id': 'c2', 'doc_id': 'b'}, {'id': 'c3', 'doc_id': 'a'}],
         'edges': [{'source': 'c1', 'target': 'c3', 'label': 'contradicts'}]}
    assert not ua.cross_source_contradiction(g)
    g['edges'].append({'source': 'c1', 'target': 'c2', 'label': 'contradicts'})
    assert ua.cross_source_contradiction(g) and not ua.cross_source_contradiction(None)


def test_planner_disables_reasoning_and_salvages_truncated_object():
    assert up.build_unified_planner_request('m', 'Q?')['reasoning'] == {'enabled': False}
    cut = '{"queries":["a b","c"],"precision":"p q","recall":"r s","skeptic":"criticism of'
    got = up.parse_unified_planner(cut, 'Q?')
    assert got['queries'] == ['a b', 'c'] and got['role_queries'] == {'precision': 'p q', 'recall': 'r s', 'skeptic': 'Q?', 'counterfactual': 'Q?'}


def test_gated_first_call_is_production_and_graph_drives_targeted_second(monkeypatch):
    monkeypatch.setattr(ua, 'should_run_layer2_citation_lock', lambda p, g: False)
    g = {'passages': [], 'claims': [{'id': 'c1', 'doc_id': 'a', 'text': 't'}, {'id': 'c2', 'doc_id': 'b', 'text': 'u'}], 'pairs': 1,
         'edges': [{'source': 'c1', 'target': 'c2', 'label': 'contradicts', 'cda7': 'temporal'}], 'communities': [['c1'], ['c2']]}
    monkeypatch.setattr(ua.eg, 'build_graph', lambda *a, **k: g)
    monkeypatch.setattr(ua.eg, 'render', lambda graph: 'GRAPH BLOCK')
    calls, kw = _env(['83', '83'])
    res = ua.run_unified_answer_stage(REQ, 'What is the ratio of x compared to y?', 'multiplier', embed=lambda t: [[1.0]] * len(t), **kw)
    assert 'GRAPH BLOCK' not in calls[0]['messages'][0]['content'] and 'GRAPH BLOCK' in calls[1]['messages'][0]['content']
    assert res['selection']['trigger'] == 'cross_source_contradiction' and [s['strategy'] for s in res['samples']] == ['production', 'graph_informed']
    assert res['output']['answer_value'] == '83' and len(calls) == 2
