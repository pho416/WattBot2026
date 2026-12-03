"""Freeze the authorized reported-Wafer compatibility plan; no dispatch."""
import collections,gzip,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
OUT=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';R=ROOT/'outputs/research'
def main():
 a=json.loads((OUT/'WAFER_ROUTING_COMPATIBILITY_AUDIT.json').read_text());old=json.loads((OUT/'CP_60Q_MANIFEST.json').read_text());m=json.loads((OUT/'CP_60Q_WAFER_PREFLIGHT.json').read_text());l=json.loads((OUT/'CP_60Q_WAFER_EXECUTION_LEDGER.json').read_text());assert l['status']=='stopped_user_request'
 assert a['plans']['wafer_reported']['new_requests_excluding_unresolved']==27 and not a['plans']['wafer_reported']['unresolved_do_not_retry']
 pending=set(a['plans']['wafer_reported']['remaining_request_sha256']);assert len(pending)==27
 pin={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};original={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(OUT/'CP_60Q_REQUESTS.jsonl.gz','rt'))}
 already={e['request_sha256'] for e in l['entries']};assert not pending & already
 fresh={r['request_sha256']:r for r in map(json.loads,(OUT/'CP_60Q_WAFER_NEW_RESPONSES.jsonl').open())};assert len(fresh)==15
 oldrows={x['question_id']:x for x in old['matched_rows']};bysha=collections.defaultdict(list)
 for r in a['rows']:bysha[r['pinned_sha256']].append(r)
 rows=[];groups={}
 for h,group in bysha.items():
  rq=pin[h];assert digest(rq)==h
  for r in group:assert {k:v for k,v in rq.items() if k!='provider'}=={k:v for k,v in original[r['historical_sha256']].items() if k!='provider'}
  if h in fresh:source={'reuse_class':'exact_pinned_sha','response_sha256':h,'store':'outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_NEW_RESPONSES.jsonl'}
  elif h in pending:source={'reuse_class':'fresh_required','response_sha256':h,'store':'outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_NEW_RESPONSES.jsonl'}
  else:
   candidates=[]
   for r in group:
    for z in r['wafer_history']:
     path=z['path'];base=oldrows[r['question_id']];wanted=base[r['arm']+'_response_store'];priority=0 if path==wanted else 1
     candidates.append((priority,path,r['question_id'],r['historical_sha256']))
   assert candidates,(h,group);_,path,q,oldsha=sorted(candidates)[0]
   found=[]
   with (ROOT/path).open(encoding='utf8') as f:
    for line in f:
     if oldsha in line:
      rr=json.loads(line)
      if rr.get('request_sha256')==oldsha and rr.get('question_id')==q and rr.get('provider')=='Wafer' and rr.get('raw_content') and rr.get('finish_reason') in (None,'stop'):found.append(rr)
   assert found;source={'reuse_class':'conditional_wafer_compatible','response_sha256':oldsha,'store':path,'source_question_id':q}
  groups[h]=source
  for r in group:rows.append({'question_id':r['question_id'],'arm':r['arm'],'effective_sha256':h,'original_sha256':r['historical_sha256'],**source})
 counts=collections.Counter(x['reuse_class'] for x in groups.values());assert counts=={'exact_pinned_sha':15,'fresh_required':27,'conditional_wafer_compatible':57},counts
 out={'status':'AUTHORIZED_SEQUENTIAL_CAP_0.09','authorization':'User accepted conditional Wafer compatibility; q057 unresolved reservation retained, no retries.','cap_usd':'0.09','source_audit_sha256':hashlib.sha256((OUT/'WAFER_ROUTING_COMPATIBILITY_AUDIT.json').read_bytes()).hexdigest(),'source_preflight_sha256':hashlib.sha256((OUT/'CP_60Q_WAFER_PREFLIGHT.json').read_bytes()).hexdigest(),'fresh_request_sha256':[x['effective_sha256'] for x in m['fresh_requests'] if x['effective_sha256'] in pending],'reuse_group_counts':dict(counts),'rows':rows,'q057_unresolved_is_not_retried':True,'q004_historical_regression':'unwaived','exceptions':['q092','q194','q241','q437']}
 (OUT/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json').write_text(json.dumps(out,indent=2)+'\n');print('prepared',dict(counts),'total rows',len(rows))
if __name__=='__main__':main()
