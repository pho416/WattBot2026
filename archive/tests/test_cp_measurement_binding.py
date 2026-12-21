import json

from wattbot_research import cp_measurement_binding as mb

Q = 'How much energy did training model X consume in 2022, in MWh?'


def _req(blocks):
    ctx = '\n---\n'.join(f'[ref_id={r}] {t}' for r, t in blocks)
    return {'model': 'm', 'messages': [{'role': 'system', 'content': 'S'},
                                       {'role': 'user', 'content': f'Question: {Q}\n\nContext:\n{ctx}\n\nReturn STRICT JSON tail'}]}


def _embed(texts):                                    # deterministic bag-of-keywords vectors
    keys = ['energy', 'model x', 'mwh', 'water', 'cooling', 'gpu']
    return [[1.0 if k in t.lower() else 0.0 for k in keys] + [0.01] for t in texts]


def test_unbiased_selection_is_origin_blind_and_deduplicates():
    a = 'Training model X consumed 520 MWh of energy in 2022.'
    req = _req([('orig', 'Water cooling towers evaporate water.'), ('sup', a), ('sup', a), ('orig2', 'Model X energy was 433 MWh per another estimate.')])
    ps = mb.select_passages_unbiased(req, Q, _embed, k=2)
    assert {p['ref_id'] for p in ps} == {'sup', 'orig2'} and len(ps) == 2       # relevance decides, duplicate removed, origin ignored


def _resp(obj):
    return {'choices': [{'message': {'content': json.dumps(obj)}, 'finish_reason': 'stop'}]}


def test_structured_parse_render_and_scoped_graph_never_turn_distinct_into_conflict():
    ps = [{'chunk_id': 'P1', 'ref_id': 'd1', 'text': 't1'}, {'chunk_id': 'P2', 'ref_id': 'd2', 'text': 't2'}]
    out = {'question': {'entity': 'model X', 'attribute': 'training energy', 'unit': 'MWh', 'time': '2022', 'answer_form': 'single value',
                        'operands': []},
           'claims': [{'passage': 'P1', 'entity': 'model X', 'attribute': 'training energy', 'value': '520', 'unit': 'MWh', 'time': '2022',
                       'differs_from_question': [], 'text': 'Training model X consumed 520 MWh of energy.'},
                      {'passage': 'P2', 'entity': 'model Y', 'attribute': 'training energy', 'value': '433', 'unit': 'MWh',
                       'differs_from_question': ['entity'], 'text': 'Training model Y consumed 433 MWh of energy.'},
                      {'passage': 'P9', 'value': '1', 'text': 'unknown passage is dropped'}]}
    st = mb.parse_structured(json.dumps(out), ps)
    assert [c['doc_id'] for c in st['claims']] == ['d1', 'd2'] and st['claims'][1]['differs'] == ['entity']
    t = mb.render_table(st)
    assert 'matches the question' in t and 'differs from question in: entity' in t and t.endswith(mb.INSTR)
    sent = []

    def dispatch(body):
        sent.append(body); return _resp({'1': 'distinct'})
    g = mb.build_scoped_graph({'model': 'm', 'messages': []}, Q, st, dispatch=dispatch, embed=_embed)
    assert Q in sent[0]['messages'][0]['content'] and 'entity=model Y' in sent[0]['messages'][1]['content']    # question-conditioned
    r = mb.render_scoped_graph(g)
    assert 'Genuine conflicts' not in r and 'must not be confused' in r and len(g['communities']) == 2


def test_operands_rendered_without_computation():
    st = {'question': {'entity': 'US', 'attribute': 'ratio', 'operands': [{'name': 'A', 'description': 'off-site L/kWh'}]},
          'claims': [{'id': 'm1', 'doc_id': 'd', 'value': '3.1', 'unit': 'L/kWh', 'operand': 'A', 'differs': []}]}
    r = mb.render_table(st)
    assert 'Required operands' in r and 'supplies operand: A' in r and '17' not in r


def test_hybrid_selection_origin_blind_and_all_passages_untruncated():
    long = 'GPU table for model X ' + 'row 520 MWh energy ' * 400
    req = _req([('orig', 'Water cooling towers evaporate water.'), ('sup', 'Training model X consumed 520 MWh of energy in 2022.'), ('t', long)])
    rev = _req([('t', long), ('sup', 'Training model X consumed 520 MWh of energy in 2022.'), ('orig', 'Water cooling towers evaporate water.')])
    assert [p['ref_id'] for p in mb.select_passages_hybrid(req, Q, _embed, k=1)] == ['sup'] == \
           [p['ref_id'] for p in mb.select_passages_hybrid(rev, Q, _embed, k=1)]                  # relevance, not position or origin
    full = mb.all_passages(req)
    assert [p['ref_id'] for p in full] == ['orig', 'sup', 't'] and len(full[2]['text']) > 4000
