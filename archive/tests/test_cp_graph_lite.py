import json
from wattbot_research import cp_graph_lite as gl
from wattbot.grounding import strategy_vote as ev

CTX = ('Question: q\n\nContext:\n[ref_id=patterson2021] Training GPT-3 consumed 1287 MWh of electricity.\n---\n'
       '[ref_id=dodge2022] Training a 6.1B model consumed 103.5 MWh.\n---\n[ref_id=luccioni2023] Unrelated text about water.'
       '\n\nReturn STRICT JSON with keys\n\n[ref_id=chen2025grid] GPT-3 training consumed 1.29 GWh [5].\n\nJSON Answer:')
REQ = {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': CTX}]}


def test_gate():
    assert gl.applies('How many times more energy is used to train GPT-3 than X?', 'multiplier')
    assert gl.applies('Two documents report BLOOM energy and disagree. By how many MWh do they differ?', 'MWh')
    assert not gl.applies('What is the name of the dataset used?', 'is_blank')


def test_passages_keep_provenance_including_post_contract_evidence():
    ps = gl.select_passages(REQ, 'How much electricity did training GPT-3 consume?', k=3)
    refs = [r for _, r, _ in ps]
    assert 'patterson2021' in refs and 'chen2025grid' in refs and all(t for _, _, t in ps)
    assert [n for n, _, _ in ps] == list(range(1, len(ps) + 1))


def test_parse_graph_validates_provenance_same_passage_gate_and_labels():
    ps = [(1, 'patterson2021', 'a'), (2, 'chen2025grid', 'b')]
    content = json.dumps({'claims': [
        {'id': 'c1', 'passage': 'P1', 'text': 'Training GPT-3 consumed 1287 MWh', 'value': '1287', 'unit': 'MWh', 'entity': 'GPT-3 training'},
        {'id': 'c2', 'passage': 'P2', 'text': 'GPT-3 training consumed 1.29 GWh', 'value': '1.29', 'unit': 'GWh', 'entity': 'GPT-3 training'},
        {'id': 'c3', 'passage': 'P9', 'text': 'ghost claim'},
        {'id': 'c4', 'passage': 'P1', 'text': 'Training GPT-3 used V100 GPUs'}],
        'edges': [{'a': 'c1', 'b': 'c2', 'label': 'supports'}, {'a': 'c1', 'b': 'c4', 'label': 'contradicts', 'cause': 'temporal'},
                  {'a': 'c1', 'b': 'c2', 'label': 'contradicts', 'cause': 'operational'}, {'a': 'c1', 'b': 'c2', 'label': 'contradicts', 'cause': 'bogus'},
                  {'a': 'c1', 'b': 'c3', 'label': 'supports'}, {'a': 'c1', 'b': 'c2', 'label': 'maybe'}]})
    g = gl.parse_graph('noise ' + content, ps)
    assert set(g['claims']) == {'c1', 'c2', 'c4'} and g['claims']['c2']['ref_id'] == 'chen2025grid' and g['dropped_claims'] == 1
    labels = [(e['label'], e['cause']) for e in g['edges']]
    assert ('supports', None) in labels and ('contradicts', 'operational') in labels and ('contradicts', None) in labels
    assert not any(e['a'] == 'c1' and e['b'] == 'c4' for e in g['edges'])          # same-passage pair dropped
    assert gl.parse_graph('not json', ps) == {'claims': {}, 'edges': [], 'dropped_claims': 0, 'rejected_edges': 0}


def test_graph_informed_request_preserves_original_evidence():
    g = {'claims': {'c1': {'text': 't', 'value': '1', 'unit': 'MWh', 'entity': '', 'scope': '', 'time': '', 'passage': 'P1', 'ref_id': 'patterson2021'}},
         'edges': [], 'dropped_claims': 0, 'rejected_edges': 0}
    out = gl.graph_informed_request(REQ, gl.render_graph(g))
    assert out['messages'][1] == REQ['messages'][1] and '[ref_id=patterson2021]' in out['messages'][0]['content'] and REQ['messages'][0]['content'] == 'S'
    assert gl.render_graph({'claims': {}, 'edges': []}) == ''


def _stage(question, unit, graph_ok=True):
    calls = []
    def dispatch(body):
        calls.append(body)
        if body['messages'][0]['content'] == gl.SYSTEM:
            c = json.dumps({'claims': [{'id': 'c1', 'passage': 'P1', 'text': 'Training GPT-3 consumed 1287 MWh'}], 'edges': []}) if graph_ok else 'garbage'
            return {'choices': [{'finish_reason': 'stop', 'message': {'content': c}}]}
        return {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps({'answer_value': '12.4', 'ref_id': ['patterson2021'], 'explanation': 'e'})}}]}
    out = ev.run_evirag_answer_stage(REQ, question, unit, metadata_index={}, dispatch=dispatch, parse_native_answer=lambda r, q, u, deterministic_v2=True: json.loads(r),
                                     validate_and_ground_citations=lambda p, visible_refs, metadata_index: (p, {}), serialize=lambda g: g, graph_lite=True)
    return out, calls


def test_integration_replaces_evidence_centric_sample_only_for_gated_questions():
    out, calls = _stage('How many times more energy did GPT-3 use?', 'multiplier')
    assert [s['strategy'] for s in out['samples']] == ['production', 'graph_lite'] and out['graph_lite']['used']
    assert 'Evidence graph' in calls[2]['messages'][0]['content'] and ev.EVIDENCE_CENTRIC not in calls[2]['messages'][0]['content']
    assert out['output']['answer_value'] == '12.4' and out['output']['ref_id'] == ['patterson2021']
    out, calls = _stage('What is the dataset name?', 'is_blank')                    # gate closed: no graph call
    assert out['graph_lite'] is None and not any(c['messages'][0]['content'] == gl.SYSTEM for c in calls)
    out, calls = _stage('How many times more energy did GPT-3 use?', 'multiplier', graph_ok=False)   # empty graph -> evidence-centric
    assert [s['strategy'] for s in out['samples']] == ['production', 'evidence_centric'] and not out['graph_lite']['used']
