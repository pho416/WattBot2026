"""Freeze the S1 execution manifest. Offline. Verifies plan/request identities before anything can be dispatched."""
import gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;Q=P/'qwen_original_runtime_restoration_20261130'
sys.path.insert(0,str(R))
from wattbot.common import digest
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=json.load(open(Q/'SCREENING_PLAN_UPDATED.json'));inv=json.load(open(Q/'ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
assert plan['dispatched'] is False and plan['valid_original_C']==25 and plan['fail_closed']==['q150'] and plan['unresolved']==[]
C={x['question_id']:x for x in map(json.loads,gzip.open(Q/'VALID_C_REQUESTS_COMPLETED.jsonl.gz','rt'))}
A={x['question_id']:x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))}
assert 'q150' not in C and {r['question_id'] for r in plan['per_question'] if r['valid_C']}<=set(C) and 'q183' not in {r['question_id'] for r in plan['per_question']}  # q183 is outside the frozen cohort and is never dispatched
rows=[];sched=[]
for r in plan['per_question']:
    q=r['question_id']
    if not r['valid_C']: continue
    a=A[q];c=C[q];assert digest(a['request'])==a['canonical_sha256']==inv[q]['A_canonical_sha256'] and digest(c['request'])==c['canonical_sha256']==r['C_canonical_sha256']==inv[q]['C_canonical_sha256']
    for arm,x in (('A',a),('C',c)):
        b=x['request'];wire=json.dumps(b,ensure_ascii=False).encode();assert hashlib.sha256(wire).hexdigest()==(inv[q]['A_wire_sha256'] if arm=='A' else r['C_wire_sha256']) and len(wire)<=256000
        assert b['max_tokens']==8192 and b['temperature']==0 and b['reasoning']=={'effort':'medium'} and b['provider']['allow_fallbacks'] is False
        rows.append({'question_id':q,'arm':arm,'canonical_sha256':digest(b),'wire_sha256':hashlib.sha256(wire).hexdigest(),'request':b})
    assert {k:v for k,v in a['request'].items() if k!='messages'}=={k:v for k,v in c['request'].items() if k!='messages'}
    order='AC' if r['S1_order']=='AC' else 'CA'
    for arm in order: sched.append({'question_id':q,'arm':arm,'ordinal':len(sched),'replicate':1,'canonical_sha256':next(x['canonical_sha256'] for x in rows if x['question_id']==q and x['arm']==arm),'wire_sha256':next(x['wire_sha256'] for x in rows if x['question_id']==q and x['arm']==arm),'stage':1,'index_in_26':r['S1_chronological_index'],'order':order})
assert len(sched)==50 and len({s['ordinal'] for s in sched})==50
with gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','wt') as f:
    for x in rows: f.write(json.dumps(x,ensure_ascii=False)+'\n')
man={'experiment':'S1 original score-aware C vs original CP, one fresh sample per arm per valid question','cohort_26':[r['question_id'] for r in plan['per_question']],'valid_pairs':25,'fail_closed':['q150'],
     'q112_note':'C byte-identical to A: unchanged-context generation-variability control','schedule':sched,'sources':{n:sha(Q/n) for n in ('SCREENING_PLAN_UPDATED.json','ORIGINAL_C_59_INVENTORY_COMPLETED.json','VALID_C_REQUESTS_COMPLETED.jsonl.gz')},
     'authorization':{'max_calls':50,'cumulative_cap':'0.450','prior_committed':'0.345948620','reservation':'0.041844736'},'q150_dispatched':False}
(O/'FROZEN_S1_MANIFEST.json').write_text(json.dumps(man,indent=1))
print('frozen',len(sched),'calls','q112 A==C bytes',digest(A['q112']['request'])==digest(C['q112']['request']));print({n:sha(O/n) for n in ('FROZEN_REQUESTS.jsonl.gz','FROZEN_S1_MANIFEST.json')})
