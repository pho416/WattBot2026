"""Freeze the S2 manifest (4 remaining S1 calls + 28 targeted replication calls). Offline."""
import gzip,hashlib,json
from decimal import Decimal
from pathlib import Path
O=Path(__file__).parent;S1=O.parent/'qwen_original_c_s1_screen_20261130'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
led=json.load(open(S1/'EXECUTION_LEDGER.json'));man=json.load(open(S1/'FROZEN_S1_MANIFEST.json'))
es=led['entries'];assert len(es)==46 and all(e['status']=='completed' for e in es)
spent=Decimal(led['prior_including_q057'])+sum((Decimal(e['cost']) for e in es),Decimal());assert spent==Decimal('0.408360176')
done={(e['question_id'],e['arm']) for e in es};pairs=collections=None
import collections
c=collections.Counter(e['question_id'] for e in es);assert sum(v==2 for v in c.values())==23
rem=man['schedule'][46:];assert [(s['question_id'],s['arm']) for s in rem]==[('q471','A'),('q471','C'),('q499','C'),('q499','A')] and not any((s['question_id'],s['arm']) in done for s in rem)
rows={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(S1/'FROZEN_REQUESTS.jsonl.gz','rt'))}
S2Q=['q004','q009','q025','q029','q052','q252','q293'];sched=[]
for s in rem: sched.append(dict(s,stage='S1-remaining',replicate=1,ordinal=len(sched)))
for rep in (2,3):                                   # predeclared: rep-major, question blocks, AC/CA alternates by (index+rep)
    for qi,q in enumerate(S2Q):
        for arm in ('AC' if (qi+rep)%2==0 else 'CA'):
            x=rows[q,arm];sched.append({'question_id':q,'arm':arm,'replicate':rep,'stage':'S2','ordinal':len(sched),'canonical_sha256':x['canonical_sha256'],'wire_sha256':x['wire_sha256']})
assert len(sched)==32
m={'experiment':'complete S1 (4 calls) + targeted S2 replication (7 questions x 2 arms x 2 new samples)','s2_cohort':S2Q,'s2_cohort_note':'selected after S1: targeted replication, not independent confirmation','schedule':sched,
   'same_request_bodies_as_S1':True,'start_committed':'0.408360176','cap':'0.500','reservation':'0.041844736','max_calls':32,'s1_ledger_sha256':sha(S1/'EXECUTION_LEDGER.json'),'s1_requests_sha256':sha(S1/'FROZEN_REQUESTS.jsonl.gz')}
(O/'FROZEN_S2_MANIFEST.json').write_text(json.dumps(m,indent=1));print(sha(O/'FROZEN_S2_MANIFEST.json'),m['s1_ledger_sha256'],m['s1_requests_sha256']);print([(s['question_id'],s['arm'],s['replicate']) for s in sched][:12])
