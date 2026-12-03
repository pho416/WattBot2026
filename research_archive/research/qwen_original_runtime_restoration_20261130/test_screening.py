import sys,json,gzip,glob,collections
from pathlib import Path
O=Path(__file__).resolve().parent; sys.path[:0]=[str(O),'.','outputs/research/qwen_continuous_signal_audit_20261129']
from offline_policy import _parse_main
from wattbot.common import digest
def test_new_scores_unique_ok_and_not_overwriting_history():
    hist=set()
    for f in ['WP2_FULL_CONTEXT_SCORES','VAL6_SCORES_REUSED','VAL6_SCORES_p1','VAL6_SCORES_p2']:
        hist|={(z['qid'],z['ordinal']) for z in map(json.loads,open(O.parent/f'cp_transfer_audit_20261129/{f}.jsonl'))}
    seen=collections.Counter()
    for f in glob.glob(str(O/'NEW_SCORES_w*.jsonl')):
        for z in map(json.loads,open(f)):
            assert z['status']=='ok' and not z['truncated'] and z['cache_provenance'].startswith('new_original') and '5.3.0' in z['runtime_id']
            seen[(z['qid'],z['ordinal'])]+=1
    assert seen and max(seen.values())==1 and not (set(seen)&hist)
def test_gate_and_complete_reproduction_recorded():
    g=json.load(open(O/'GATE_REFERENCE_RESULTS.json')); assert len(g['results'])==15 and g['max_abs_diff']<1e-5
    c=json.load(open(O/'COMPLETE_CONTEXT_REPRODUCTION.json'))
    for q in ('q025','q052'): assert c[q]['permutation_equal'] and c[q]['equals_frozen_factorial_C'] and c[q]['eligibility_flips']==0 and c[q]['pair_order_flips']==0
def test_completed_C_requests_valid_and_cohort_frozen():
    inv=json.load(open(O/'ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
    coh=json.load(open(O.parent/'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'))['selected_ids']; assert len(coh)==26
    assert inv['q150']['status']=='invalid_fail_closed'
    fr={r['question_id']:r for r in map(json.loads,gzip.open(O.parent/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))}
    for x in map(json.loads,gzip.open(O/'VALID_C_REQUESTS_COMPLETED.jsonl.gz','rt')):
        q=x['question_id']; assert q!='q150' and digest(x['request'])==x['canonical_sha256']==inv[q]['C_canonical_sha256']
        a=_parse_main(fr[q]['request']['messages'][1]['content']); b=_parse_main(x['request']['messages'][1]['content'])
        assert collections.Counter(a[4])==collections.Counter(b[4]) and a[5]==b[5] and a[3]==b[3]
    plan=json.load(open(O/'SCREENING_PLAN_UPDATED.json')); assert plan['dispatched'] is False and 'q150' in plan['fail_closed']
