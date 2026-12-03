import sys,json,gzip,hashlib
from pathlib import Path
O=Path(__file__).resolve().parent; sys.path[:0]=[str(O),'.',str(O.parent/'hierarchical_group_promotion_20261130')]
import revised, map_nodes, builder as B
from builder import _parse_main,digest

def test_inventory_frozen_before_scores_and_scores_bound():
    for suf in ('','_q052'):
        f=O/f'INVENTORY_FROZEN{suf}.jsonl'
        assert hashlib.sha256(f.read_bytes()).hexdigest()==(O/f'INVENTORY_FROZEN{suf}.jsonl.sha256').read_text().strip()
        inv={json.loads(l)['id']:json.loads(l) for l in f.open()}
        sc=[json.loads(l) for l in (O/f'FINE_SCORES{suf}.jsonl').open()]
        assert len(sc)==len(inv) and all(s['status']=='ok' and not s['truncated'] for s in sc)
        for s in sc: assert s['evidence_sha256']==inv[s['id']]['text_sha256'] and s['question_sha256']==inv[s['id']]['question_sha256']

def test_scorer_parity_with_cached_scores():
    cached={json.loads(l)['id']:json.loads(l)['score'] for l in open(O.parent/'cp_transfer_audit_20261129/WP2_SPAN_SCORES.jsonl')}
    for l in open(O/'FINE_SCORES_parity.jsonl'):
        r=json.loads(l); assert abs(r['score']-cached[r['id']])<1e-4

def test_q029_seed_identities_and_authenticated_parents():
    res=map_nodes.map_context(map_nodes.frozen()['q029']['request'])[2]
    assert res[2]['node_id']=='amazon2023:sec42:p92:s1206' and res[3]['node_id']=='amazon2023:sec42:p92'
    assert res[59]['node_id']=='li2025b:sec4:p15:s106' and res[60]['node_id']=='li2025b:sec4:p15'
    assert res[98]['status']=='unresolved' and res[98]['table_grid']
    assert revised.auth_parents(res,[3,60,99])=={3:4,60:61}

def test_D_requests_integrity():
    fr=map_nodes.frozen()
    for x in map(json.loads,gzip.open(O/'REVISED_D_REQUESTS.jsonl.gz','rt')):
        base=fr[x['question_id']]['request']; assert digest(x['request'])==x['canonical_sha256']
        a=_parse_main(base['messages'][1]['content']); b=_parse_main(x['request']['messages'][1]['content'])
        assert sorted(a[4])==sorted(b[4]) and a[5]==b[5] and a[3]==b[3]
        assert {k:v for k,v in x['request'].items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'}
