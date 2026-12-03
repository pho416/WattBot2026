import gzip,hashlib,json,re,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=P/'screen_b_citation_lock_20261201';D=P/'p0_clean_impl_v2_20261130';B=P/'cp_full60_stability_prep_20261128'
from experiments.m1_scope_and_citation_v1.api_verifier import build_compact_verifier_packet,parse_citation_proposal,make_parsed_verifier,CITATION_VERIFIER_SYSTEM
from experiments.m1_scope_and_citation_v1.citation_lock import build_packet,apply_citation_proposal
from repro.m1_scn import auto_p3_safe_dispatch as tr,run_capability_diagnostic as provider
from repro.stage15.stage15_runner import parse_native_answer,_load_openrouter_key
from repro.stage17.submit_pipeline import load_metadata_index
from wattbot.common import digest
Q=['q086','q138','q150','q156','q171','q190','q252','q025','q004','q029','q009','q052','q061'];PRIOR=Decimal('.533090584');CAP=Decimal('.600');RES=Decimal('.041844736');ledger=O/'EXECUTION_LEDGER.json'
if ledger.exists():raise RuntimeError('Existing ledger: no automatic restart')
m=json.loads((D/'P0_CLEAN_IMPL_MANIFEST.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for group in ('new_or_updated_files','unchanged_baseline_files'):
 for path,h in m[group].items():
  if sha(path)!=h:raise ValueError('manifest hash mismatch: '+path)
rows=[json.loads(line) for line in (D/'CITATION_VERIFIER_DRYRUN_PACKETS.jsonl').read_text().splitlines()];assert [r['question_id'] for r in rows]==Q and [r['cohort'] for r in rows]==['citation_loss']*8+['control']*5
prior=json.loads((P/'candidate_v2_v2f_reduce_replay_20261130/EXECUTION_LEDGER.json').read_text());assert prior['status']=='completed' and len(prior['entries'])==7 and all(e['status']=='settled' for e in prior['entries']);assert Decimal(prior['starting_committed_including_q057_once'])+sum(Decimal(e['cost']) for e in prior['entries'])==PRIOR
base=json.loads((B/'STABILITY_59_F1_RESULTS.json').read_text());prefix=json.loads((P/'e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json').read_text());idx={x['question_id']:x['selected_index'] for x in prefix['actual_prefixes'] if x['question_id'] in Q};samples={x['question_id']:x['samples'][idx[x['question_id']]-1] for x in base['questions'] if x['question_id'] in Q};assert set(samples)==set(Q)
reqs={}
with gzip.open(B/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in Q):continue
  z=json.loads(line)
  if z['question_id'] in Q:reqs[z['question_id']]=z['request']
assert set(reqs)==set(Q)
for r in rows:
 q=r['question_id'];b=r['request'];cp=reqs[q];user=cp['messages'][1]['content'];question=user.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(user.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];pkt=build_packet(cp,samples[q]['raw'],question,unit)
 assert build_compact_verifier_packet(pkt)==r['packet'] and b['messages']==[{'role':'system','content':CITATION_VERIFIER_SYSTEM},{'role':'user','content':json.dumps(r['packet'],ensure_ascii=False)}]
 assert {k:v for k,v in b.items() if k!='messages'}=={k:v for k,v in cp.items() if k!='messages'} and b['model']==tr.MODEL and b['temperature']==0 and b['reasoning']=={'effort':'medium'} and b['max_tokens']==8192 and b['provider']=={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}} and len(json.dumps(b,ensure_ascii=False).encode())<256000
assert Decimal('1048576')*Decimal('.000000036')+Decimal('8192')*Decimal('.0000005')==RES
meta=load_metadata_index();_load_openrouter_key();print('PRECHECK PASSED: 13 packet hashes and exact bodies, cited source occurrences, model config, frozen inputs, and committed spend',flush=True)
if '--preflight' in sys.argv:sys.exit(0)
st={'starting_committed_including_q057_once':str(PRIOR),'cap':str(CAP),'reservation':str(RES),'cohort':Q,'entries':[],'status':'preflight'};tr._save(ledger,st)
try:provider.endpoint()
except Exception as ex:
 st.update(status='preflight_failed',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);print('STOP preflight',st['reason'],flush=True);sys.exit(1)
tr.LIVE_DISPATCH_ENABLED=True;st['status']='running';tr._save(ledger,st)
for r in rows:
 q=r['question_id'];body=r['request'];spent=PRIOR+sum((Decimal(e['cost']) for e in st['entries'] if e['status']=='settled'),Decimal())
 if spent+RES>CAP:
  st.update(status='budget_interruption',reason='next reservation exceeds cap');tr._save(ledger,st);break
 try:provider.endpoint()
 except Exception as ex:
  st.update(status='endpoint_failure',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);break
 wire=json.dumps(body,ensure_ascii=False).encode();e={'question_id':q,'group':r['cohort'],'phase':'CITATION_VERIFIER','status':'reserved','committed_before':str(spent),'reservation':str(RES),'wire_bytes':len(wire),'wire_sha256':hashlib.sha256(wire).hexdigest(),'canonical_sha256':digest(body),'request':body};st['entries'].append(e);tr._save(ledger,st)
 try:
  response=tr.live_transport({'request':body},title='screen-b-answer-locked-citation');e['response']=response;cost=Decimal(str(response['usage']['cost']));choices=response.get('choices',[])
  if not cost.is_finite() or cost<0 or cost>RES or response.get('provider')!='Wafer' or response.get('model')!=tr.MODEL or len(choices)!=1:raise ValueError('unverified response or cost')
  e.update(status='settled',cost=str(cost),committed_after=str(spent+cost));tr._save(ledger,st)
  choice=choices[0];e['finish_reason']=choice.get('finish_reason');e['raw_content']=choice.get('message',{}).get('content','');tr._save(ledger,st)
  if e['finish_reason']!='stop':raise ValueError('non-stop finish')
  proposal,verdicts=parse_citation_proposal(e['raw_content']);e['parsed_proposal']=proposal;e['verdicts']=[{'operation':k[0],'source_id':k[1],'verdict':v} for k,v in verdicts.items()];tr._save(ledger,st)
  packet=r['packet']; raw=samples[q]['raw'];out,receipt=apply_citation_proposal(reqs[q],raw,packet['question'],packet['unit'],proposal,make_parsed_verifier(verdicts),meta);e['receipt']=receipt;e['post_lock_response']=out
  old=json.loads(raw);new=json.loads(out);a=parse_native_answer(raw,packet['question'],packet['unit'],deterministic_v2=True);b=parse_native_answer(out,packet['question'],packet['unit'],deterministic_v2=True)
  fields=('answer_value','answer','explanation');raw_match=all(old.get(k)==new.get(k) for k in fields);parsed_match=all(a.get(k)==b.get(k) for k in fields);abstention_match=(a['answer_value']=='is_blank')==(b['answer_value']=='is_blank');e['answer_lock']={'raw_fields_unchanged':raw_match,'parsed_fields_unchanged':parsed_match,'abstention_unchanged':abstention_match};tr._save(ledger,st)
  if not (raw_match and parsed_match and abstention_match):raise ValueError('answer lock violation')
  print(q,'settled',cost,'committed',spent+cost,'receipt',receipt['status'],flush=True)
 except Exception as ex:
  if e['status']=='reserved':e['status']='uncertain'
  st.update(status='call_or_processing_failure',reason=type(ex).__name__+': '+str(ex));tr._save(ledger,st);print('STOP',q,st['reason'],flush=True);break
else:st['status']='completed';tr._save(ledger,st)
