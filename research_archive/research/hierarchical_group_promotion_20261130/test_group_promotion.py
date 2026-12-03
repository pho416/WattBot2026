import gzip, json, sys
from pathlib import Path
O = Path(__file__).resolve().parent; sys.path.insert(0, str(O))
import builder as B
from builder import digest, _parse_main

TAIL = '\n\nReturn STRICT JSON with the following keys\n\nJSON Answer:'
def req(blocks):
    ctx = ''.join(blocks)
    return {'model': 'm', 'messages': [{'role': 'system', 'content': 's'},
            {'role': 'user', 'content': 'Question: q\n\nContext:\n' + ctx + TAIL}]}
S = '[ref_id=p] The WUE is 0.18 L/kWh.\n---\n'
L = '[ref_id=p] Intro. The WUE is 0.18 L/kWh. More text.\n---\n'
X = '[ref_id=z] other\n---\n'
T = '[ref_id=t] Pinned-PDF table grid t:pdf1:table0 row\n---\n'

def test_group_moves_child_with_parent_and_preserves_order():
    r = req([X, S, X.replace('other', 'o2'), L, T])
    b, rb = B.build_arm(r, [1], contextualize=False)
    c, rc = B.build_arm(r, [1], contextualize=True)
    assert rb['promoted'] == [2] and rc['promoted'] == [2, 4]
    assert rc['order_1based'] == [2, 4, 1, 3, 5]          # non-promoted order unchanged
    assert digest(b) != digest(c)

def test_table_seed_atomic_C_equals_B():
    r = req([X, T, L])
    b, _ = B.build_arm(r, [1], contextualize=True)
    c, _ = B.build_arm(r, [1], contextualize=False)
    assert digest(b) == digest(c)

def test_multiplicity_and_fixed_regions():
    r = req([X, S, X, L])
    c, rep = B.build_arm(r, [1], contextualize=True)
    a, b, cc, pre, bl, gp = _parse_main(c['messages'][1]['content'])
    _, _, _, _, bl0, gp0 = _parse_main(r['messages'][1]['content'])
    assert sorted(bl) == sorted(bl0) and gp == gp0
    assert c['messages'][1]['content'].endswith(TAIL) and c['messages'][0] == r['messages'][0]

def test_default_off_and_fail_closed_return_original_object():
    r = req([X, S, L])
    assert B.build_arm(r, [1], contextualize=True, enabled=False)[0] is r
    out, rep = B.build_arm(r, [9], contextualize=True)
    assert out is r and rep['fail_closed']

def test_ambiguous_parent_left_alone():
    r = req([S, L, L.replace('Intro.', 'Intro2.')])
    rel = B.wire_literal_relations(_parse_main(r['messages'][1]['content'])[4])
    assert rel[0]['status'] == 'ambiguous_parents'
    _, rep = B.build_arm(r, [0], contextualize=True)
    assert rep['promoted'] == [1]

def test_artifacts_internally_consistent():
    L_ = json.load(open(O / 'LINEAGE_AND_INTEGRITY.json'))
    reqs = {x['canonical_sha256']: x['request'] for x in map(json.loads, gzip.open(O / 'ABC_REQUESTS.jsonl.gz', 'rt'))}
    for rec in L_:
        for arm in rec.get('arms', {}).values():
            if 'canonical_sha256' in arm:
                assert arm['canonical_sha256'] in reqs and digest(reqs[arm['canonical_sha256']]) == arm['canonical_sha256']
                assert all(arm['checks'].values()) and arm['wire_bytes'] < B.MAX_WIRE_BYTES
