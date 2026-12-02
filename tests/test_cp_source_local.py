import sqlite3
import pytest
from wattbot.cp_source_local import source_local_recover
from repro.cp_runtime import pipeline_config as pc

TAIL = '\n\nReturn STRICT JSON with the following keys\n\nJSON Answer:'


@pytest.fixture
def fts(tmp_path):
    p = tmp_path / 'fts.sqlite'
    db = sqlite3.connect(p)
    db.execute("CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, document_id UNINDEXED, page UNINDEXED, kind UNINDEXED, text, tokenize='unicode61')")
    rows = [('a:p1:s1', 'a', 1, 'sentence', 'The largest model emits less carbon per query than smaller ones.'),
            ('a:p1:s2', 'a', 1, 'sentence', 'Carbon per query is measured for every model.'),
            ('a:p1:s3', 'a', 1, 'sentence', 'Unrelated sentence about water.'),
            ('a:p1', 'a', 1, 'paragraph', 'The largest model emits less carbon per query than smaller ones.'),
            ('b:p1:s1', 'b', 1, 'sentence', 'Another largest model carbon query statement from b.'),
            ('c:p1:s1', 'c', 1, 'sentence', 'Largest model carbon query from the least represented source c.')]
    db.executemany('INSERT INTO node_fts VALUES (?,?,?,?,?)', rows); db.commit(); db.close()
    return p


def _req(ctx):
    return {'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'Question: q\n\nContext:\n' + ctx + TAIL}]}


CTX = '[ref_id=a] alpha one\n---\n[ref_id=a] alpha two\n---\n[ref_id=b] beta one\n---\n[ref_id=c] gamma'


def test_appends_only_hits_from_most_represented_sources_and_keeps_context(fts):
    req = _req(CTX)
    out, rc = source_local_recover(req, ['largest model carbon per query'], fts_db_path=fts, top_docs=2)
    assert rc['top_docs'] == ['a', 'b'] and rc['status'] == 'applied'
    msg = out['messages'][1]['content']
    assert msg.startswith(req['messages'][1]['content'][:-len(TAIL)]) and msg.endswith(TAIL)       # existing context untouched, tail kept
    assert 'least represented source c' not in msg and all(n.split(':')[0] in ('a', 'b') for n in rc['admitted_node_ids'])
    assert out['messages'][0] == req['messages'][0] and req['messages'][1]['content'] == 'Question: q\n\nContext:\n' + CTX + TAIL   # input not mutated


def test_visible_text_is_not_duplicated_and_limits_hold(fts):
    ctx = CTX.replace('alpha one', 'The largest model emits less carbon per query than smaller ones.')
    out, rc = source_local_recover(_req(ctx), ['largest model carbon per query'], fts_db_path=fts, max_spans=1)
    assert 'a:p1:s1' not in rc['admitted_node_ids'] and len(rc['admitted_node_ids']) == 1
    assert out['messages'][1]['content'].count('The largest model emits less carbon') == 1
    out2, rc2 = source_local_recover(_req(CTX), ['largest model carbon per query'], fts_db_path=fts, byte_budget=10)
    assert rc2['status'] == 'no_change' and out2['messages'][1]['content'] == _req(CTX)['messages'][1]['content']


def test_unrecognized_layout_and_empty_queries_are_no_ops(fts):
    req = {'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'no tail here [ref_id=a] x'}]}
    assert source_local_recover(req, ['largest'], fts_db_path=fts)[0] is req
    r2 = _req(CTX)
    assert source_local_recover(r2, [], fts_db_path=fts)[0] is r2


def test_registry_switch_is_opt_in_and_frozen_cp_refuses_it():
    assert pc.resolve_effective_config('candidate_v2', source_local_mode='off')['fingerprint'] == pc.resolve_effective_config('candidate_v2', packer_mode='on', source_local_mode='off')['fingerprint']
    on = pc.resolve_effective_config('candidate_v2', source_local_mode='on')
    assert on['components']['source_local_recovery']['config']['llm_calls'] == 0 and on['source_local_mode'] == 'on'
    with pytest.raises(pc.ConfigDriftError):
        pc.resolve_effective_config('frozen_cp', source_local_mode='on')
