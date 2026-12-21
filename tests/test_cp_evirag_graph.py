import json
from wattbot.retrieval import claim_graph as eg
from wattbot.grounding import strategy_vote as ev

C = lambda n: [{'id': f'c{i}', 'text': '', 'chunk_id': '', 'doc_id': ''} for i in range(n)]
E = lambda a, b, l: {'source': a, 'target': b, 'label': l, 'cda7': None}


def test_upstream_signed_partition_separates_conflict():            # graph.rs test, ported
    g = eg.communities(C(3), [E('c0', 'c1', 'supports'), E('c0', 'c2', 'contradicts')])
    assert any('c0' in x and 'c1' in x for x in g) and not any('c0' in x and 'c2' in x for x in g)


def test_upstream_signed_louvain_recovers_two_camps():               # graph.rs test, ported
    edges = [E(f'c{i}', f'c{j}', 'supports' if i // 3 == j // 3 else 'contradicts') for i in range(6) for j in range(i + 1, 6)]
    g = eg.communities(C(6), edges)
    assert sorted(sorted(x) for x in g) == [['c0', 'c1', 'c2'], ['c3', 'c4', 'c5']]


def test_upstream_negative_star_groups_the_leaves():                 # graph.rs test, ported
    g = eg.communities(C(5), [E('c0', f'c{i}', 'contradicts') for i in range(1, 5)])
    assert ['c0'] in g and any(set(x) == {'c1', 'c2', 'c3', 'c4'} for x in g)


def test_claims_keep_provenance_and_fallback_to_sentences():
    ps = [{'chunk_id': 'P1', 'ref_id': 'patterson2021', 'text': 'GPT-3 training consumed 1287 MWh of electricity. It used V100 GPUs in a data center.'},
          {'chunk_id': 'P2', 'ref_id': 'chen2025grid', 'text': 'Training GPT-3 is estimated to have consumed 1.29 GWh.'}]
    cl = eg.parse_claims(json.dumps({'P1': ['GPT-3 training used 1287 MWh'], 'P2': []}), ps)
    assert cl[0]['doc_id'] == 'patterson2021' and cl[0]['chunk_id'] == 'P1' and cl[1]['doc_id'] == 'chen2025grid'   # P2 fell back to sentences


def test_cosine_gate_skips_same_chunk_and_low_similarity():
    cl = [{'id': 'c0', 'chunk_id': 'P1'}, {'id': 'c1', 'chunk_id': 'P1'}, {'id': 'c2', 'chunk_id': 'P2'}, {'id': 'c3', 'chunk_id': 'P3'}]
    v = [[1, 0], [1, 0], [0.9, 0.1], [0, 1]]
    assert sorted(eg.candidate_pairs(cl, v)) == [(0, 2), (1, 2)]             # (0,1) same chunk; c3 orthogonal (< 0.35)


def test_label_and_cda_parsing():
    assert eg.parse_labels('x {"1": "Supports.", "2": "contradicts", "3": "unsure"} y', 3, ['supports', 'contradicts', 'neutral']) == ['supports', 'contradicts', None]
    assert eg.parse_labels('{"1": "temporal"}', 1, eg.CDA7) == ['temporal']


def test_integration_graph_replaces_second_sample_and_preserves_evidence():
    req = {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content':
           'Context:\n[ref_id=patterson2021] GPT-3 training consumed 1287 MWh.\n---\n[ref_id=chen2025grid] GPT-3 training consumed 1.29 GWh.\n\nReturn STRICT JSON'}]}
    calls = []
    def dispatch(body):
        calls.append(body); sysm = body['messages'][0]['content']
        if sysm.startswith('For EACH passage'):
            c = json.dumps({'P1': ['GPT-3 training consumed 1287 MWh'], 'P2': ['GPT-3 training consumed 1.29 GWh']})
        elif 'Compare these scientific claims' in sysm:
            c = json.dumps({'1': 'supports'})
        else:
            c = json.dumps({'answer_value': '1287', 'ref_id': ['patterson2021'], 'explanation': 'e'})
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': c}}]}
    out = ev.run_evirag_answer_stage(req, 'How many times more energy than X did GPT-3 use?', 'multiplier', metadata_index={}, dispatch=dispatch,
                                     parse_native_answer=lambda r, q, u, deterministic_v2=True: json.loads(r),
                                     validate_and_ground_citations=lambda p, visible_refs, metadata_index: (p, {}), serialize=lambda g: g,
                                     graph_lite=True, embed=lambda texts: [[1.0, 0.0] for _ in texts])
    assert [s['strategy'] for s in out['samples']] == ['production', 'evirag_graph'] and out['graph_lite']['used']
    answer_call = calls[-1]
    assert 'EviRAG claim graph' in answer_call['messages'][0]['content'] and answer_call['messages'][1] == req['messages'][1]
    assert out['graph_lite']['communities'] == [['c0', 'c1']] and out['output']['ref_id'] == ['patterson2021']


def test_graph_calls_disable_reasoning_like_upstream():
    shape = {'model': 'm', 'reasoning': {'effort': 'medium'}, 'max_tokens': 8192, 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'U'}]}
    cl = [{'id': 'c0', 'text': 'a'}, {'id': 'c1', 'text': 'b'}]
    for body in (eg.extraction_request(shape, [{'chunk_id': 'P1', 'ref_id': 'r', 'text': 't'}]), eg.label_request(shape, cl, [(0, 1)]), eg.cda_request(shape, cl, [(0, 1)])):
        assert body['reasoning'] == {'enabled': False} and body['temperature'] == 0
