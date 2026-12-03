import gzip,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path.insert(0,str(R));from wattbot.common import digest
res=json.load(open(O/'PLACEMENT_RESULTS.json')); targets={v['RF_canonical']:q for q,v in res.items() if v['status']=='valid'};matches={q:[] for q in targets.values()}; files=0;checks=0;errors=[]
for p in P.rglob('*.jsonl.gz'):
 if O in p.parents:continue
 files+=1
 try:
  with gzip.open(p,'rt',encoding='utf8') as f:
   for line in f:
    if not any(q in line for q in targets.values()):continue
    try:x=json.loads(line)
    except json.JSONDecodeError:continue
    if not isinstance(x,dict):continue
    q=x.get('question_id',x.get('qid'))
    if q not in matches or not isinstance(x.get('request'),dict):continue
    checks+=1;h=digest(x['request'])
    if h in targets and targets[h]==q:matches[q].append({'path':str(p.relative_to(R)),'canonical':h,'arm':x.get('arm'),'claimed_wire':x.get('wire_sha256')})
 except (OSError,UnicodeError) as e:errors.append({'path':str(p.relative_to(R)),'error':str(e)})
out={'archives_checked':files,'relevant_bodies_hashed':checks,'errors':errors,'matches':matches,'match_definition':'canonical effective request equality; wire and saved response must independently match before reuse'}
(O/'REQUEST_MATCHES.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
