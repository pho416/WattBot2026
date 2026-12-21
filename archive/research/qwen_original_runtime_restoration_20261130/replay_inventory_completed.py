import collections,gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path.insert(0,str(R));from wattbot.common import digest
x=json.load(open(O/'ORIGINAL_C_59_INVENTORY_COMPLETED.json'));z=x['questions'];targets={v['C_canonical_sha256']:q for q,v in z.items() if v['status'] in ('valid_changed','valid_unchanged')};hits={q:[] for q in targets.values()};n=0
for p in P.rglob('*.jsonl.gz'):
 if O in p.parents:continue
 n+=1
 try:
  with gzip.open(p,'rt',encoding='utf8') as f:
   for l in f:
    if not any(q in l for q in hits):continue
    try:r=json.loads(l)
    except (json.JSONDecodeError,ValueError):continue
    if not isinstance(r,dict) or not isinstance(r.get('request'),dict):continue
    q=r.get('question_id',r.get('qid'));body=r['request']
    if q not in hits:continue
    h=digest(body)
    if targets.get(h)!=q:continue
    wire=hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest()
    if wire==z[q]['C_wire_sha256']:hits[q].append({'archive':str(p.relative_to(R)),'arm':r.get('arm'),'canonical':h,'wire':wire})
 except (OSError,UnicodeError):pass
# Exact live responses only if retained ledger request/config hash and matching canonical+wire.
ledgers=[]
for p in P.rglob('*LEDGER.json'):
 if O in p.parents:continue
 try:
  data=json.load(open(p)); entries=data.get('entries',[]) if isinstance(data,dict) else []
  for e in entries:
   if not isinstance(e,dict):continue
   h=e.get('canonical_sha256');q=targets.get(h)
   if q is None or e.get('question_id')!=q or e.get('status')!='completed' or e.get('wire_sha256')!=z[q]['C_wire_sha256']:continue
   if e.get('response') and e['response'].get('id'):ledgers.append({'q':q,'source':str(p.relative_to(R)),'response_id':e['response']['id'],'arm':e.get('arm'),'replicate':e.get('replicate'),'stage':e.get('stage')})
 except (ValueError,OSError,UnicodeError):pass
out={'archives_scanned':n,'request_matches':hits,'verified_live_records':ledgers,'caveat':'matching ledger response IDs are distinct records; only streams with verified chronological configuration and E5 stopping eligibility count as complete; never pool incompatible records'};(O/'EXACT_HISTORICAL_REPLAY_INVENTORY_COMPLETED.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'archives_scanned':n,'matching_counts':{q:len(v) for q,v in hits.items()},'ledger_record_counts':dict(collections.Counter(e['q'] for e in ledgers))},indent=2))
