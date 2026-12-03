import json,gzip,hashlib,collections
from pathlib import Path
from decimal import Decimal
from wattbot.common import digest
R=Path('outputs/research'); P=R/'post_oracle_cp_60q_prep_20261127';OUT=R/'cp_full60_stability_prep_20261128';m=json.load(open(P/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json'));rows={r['question_id']:r for r in m['rows'] if r['arm']=='cp'};assert len(rows)==60
body={}
with gzip.open(P/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
 for l in f:
  r=json.loads(l)
  if r['effective_sha256'] in {x['effective_sha256'] for x in rows.values()}:
   assert digest(r['request'])==r['effective_sha256'];body[r['effective_sha256']]=r['request']
assert len(body)==60
q_by_sha={r['effective_sha256']:q for q,r in rows.items()};assert len(q_by_sha)==60
old=json.load(open(R/'cp_native_stability_20261128/HISTORICAL_STABILITY_OBSERVATIONS.json')); sources={r['store'] for r in m['rows']}
for group in old['exact_repeat_groups']+old['model_visible_groups']:
 for obs in group['observations']:
  if obs.get('source'):sources.add(obs['source'])
sources.add(str(R/'cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl'))
by=collections.defaultdict(dict);candidate_records=0
for source in sorted(sources):
 p=Path(source)
 if not p.exists():continue
 with p.open('rb') as f:
  for line_no,b in enumerate(f,1):
   # Filter by exact pinned SHA bytes before JSON decoding; no protected question text is parsed.
   hits=[h for h in q_by_sha if h.encode() in b]
   if not hits:continue
   try:r=json.loads(b)
   except ValueError:continue
   h=r.get('request_sha256');q=q_by_sha.get(h)
   if not q or r.get('provider')!='Wafer' or r.get('finish_reason') not in ('stop',None) or not r.get('raw_content'):continue
   qids={str(r.get('question_id',''))}|{str(z[0]) for z in r.get('rows',[]) if isinstance(z,list) and z}
   if q not in qids:continue
   candidate_records+=1
   # Collapse identical raw + usage + charge, even when distinct response IDs exist: conservative on independence.
   fingerprint=hashlib.sha256(json.dumps({'raw':r['raw_content'],'usage':r.get('usage'),'actual_cost_usd':r.get('actual_cost_usd')},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
   info={'source':source,'line':line_no,'response_fingerprint':fingerprint,'response_id':r.get('response_id'),'usage':r.get('usage'),'actual_cost_usd':r.get('actual_cost_usd')}
   by[q].setdefault(fingerprint,info)
# q057 unresolved reservation is a separate ledger; do not mutate or schedule its interrupted body.
ledger=json.load(open(P/'CP_60Q_WAFER_EXECUTION_LEDGER.json'));unresolved=[e for e in ledger['entries'] if e['status'] not in ('completed','cancelled')];assert len(unresolved)==1 and any(z[0]=='q057' for z in unresolved[0]['rows']);assert unresolved[0]['request_sha256']==rows['q057']['effective_sha256']
request_rows=[]
for q in sorted(rows):
 h=rows[q]['effective_sha256'];rq=body[h];wire=json.dumps(rq,ensure_ascii=False).encode();existing=list(by[q].values()); existing.sort(key=lambda v:(v['source'],v['line'])); reused=existing[:5];missing=max(0,5-len(reused));request_rows.append({'question_id':q,'request_sha256':h,'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'exact_existing_unique':len(existing),'exact_reused_count':len(reused),'reused_responses':reused,'needed_new':missing,'dispatch_blocked_by_uncertain_request':q=='q057','request_model':rq.get('model'),'max_tokens':rq.get('max_tokens'),'provider':rq.get('provider')})
# Historical 24 fresh stability observations include billed completion/reasoning and actual prompt tokens.
usage=[json.loads(l)['usage'] for l in open(R/'cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl')];pt=sum(x['prompt_tokens'] for x in usage)/len(usage);ct=sum(x['completion_tokens'] for x in usage)/len(usage);rt=sum((x.get('completion_tokens_details') or {}).get('reasoning_tokens',0) for x in usage)/len(usage)
print('sources',len(sources),'matched records',candidate_records,'existing unique',sum(x['exact_existing_unique'] for x in request_rows),'reused',sum(x['exact_reused_count'] for x in request_rows),'new',sum(x['needed_new'] for x in request_rows),'q057 missing',next(x['needed_new'] for x in request_rows if x['question_id']=='q057'),'hist means',pt,ct,rt,'distribution',dict(collections.Counter(x['exact_reused_count'] for x in request_rows)))
result={'rows':request_rows,'sample_basis':{'source':'24 fresh exact pinned native stability responses, billed output includes reasoning','n':len(usage),'mean_prompt_tokens':pt,'mean_completion_tokens':ct,'mean_reasoning_tokens':rt},'source_files_scanned':sorted(sources),'candidate_records':candidate_records,'question_count':60,'target_samples_each':5,'reused_count':sum(x['exact_reused_count'] for x in request_rows),'needed_new':sum(x['needed_new'] for x in request_rows),'unresolved_q057':{'retained_reservation_usd':unresolved[0]['reserved_usd'],'request_sha256':unresolved[0]['request_sha256'],'additional_calls_blocked':next(x['needed_new'] for x in request_rows if x['question_id']=='q057')},'source_scan_scope':'known 60q response stores, historical stability observed stores, and exact repeat store; not a global exhaustive artifact search','provenance_caveat':'distinct records lacking provider generation IDs can still be copies; conservative identical raw+usage+cost collapsed','paid_calls':0}
(OUT/'STABILITY_EXACT_REUSE_INVENTORY.json').write_text(json.dumps(result,indent=2)+'\n')
with gzip.open(OUT/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for q in sorted(rows):
  sha=rows[q]['effective_sha256'];f.write(json.dumps({'question_id':q,'canonical_sha256':sha,'request':body[sha]},ensure_ascii=False)+'\n')
