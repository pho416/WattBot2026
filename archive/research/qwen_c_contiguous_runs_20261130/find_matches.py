import gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path.insert(0,str(R));from wattbot.common import digest
res=json.load(open(O/'RUN_RESULTS.json'));target={v['RUN_canonical']:q for q,v in res.items() if v['status']=='valid'};hits={q:[] for q in target.values()};files=0;count=0;errors=[]
for p in P.rglob('*.jsonl.gz'):
 if O in p.parents:continue
 files+=1
 try:
  with gzip.open(p,'rt',encoding='utf8') as f:
   for l in f:
    if not any(q in l for q in hits):continue
    try:x=json.loads(l)
    except json.JSONDecodeError:continue
    if not isinstance(x,dict):continue
    q=x.get('question_id',x.get('qid'));body=x.get('request')
    if q not in hits or not isinstance(body,dict):continue
    count+=1;h=digest(body)
    if h in target and target[h]==q:
     wire=hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest();hits[q].append({'path':str(p.relative_to(R)),'arm':x.get('arm'),'canonical_sha256':h,'wire_sha256':wire,'wire_matches':wire==res[q]['RUN_wire']})
 except (OSError,UnicodeError) as e:errors.append(str(p))
out={'archives_checked':files,'relevant_request_bodies_hashed':count,'errors':errors,'matches':hits};(O/'EXACT_MATCHES.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
