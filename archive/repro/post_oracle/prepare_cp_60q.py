"""Offline 60q CP integrity and exact-SHA matched evaluation preparation."""
import collections,csv,gzip,hashlib,json,re,sys
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.evidence.post_packer.prompt_placement import relocate_post_cue_evidence, CUE
from wattbot.evidence.post_packer.table_descent import _apply_rv2_over_base, _has_req, _gold_refs
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd
R=ROOT/'outputs/research';OUT=R/'post_oracle_cp_60q_prep_20261127';PRE=R/'post_oracle_placement_20261127';TBL=R/'post_oracle_rv2_s_20261127/rv2_tbl_60q_prep'
def gz(p):
 with gzip.open(p,'rt',encoding='utf8') as f:return [json.loads(l) for l in f]
def main():
 OUT.mkdir(parents=True,exist_ok=True);freeze=json.loads((PRE/'provisional_backbone_freeze.json').read_text());paired={r['question_id']:r for r in csv.DictReader((TBL/'RV2_TBL_60Q_PAIRED.csv').open())};train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
 hold=json.loads((R/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json').read_text());assert not set(freeze['question_request_sha256']) & set(hold['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
 a0={}
 for p in [R/'stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz',R/'stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
  for r in gz(p):
   if r['arm']=='B5':a0[r['question_id']]=r
 pb={r['question_id']:r['final_request'] for r in gz(R/'post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz') if r['arm']=='P'};vis={r['question_id']:r for r in json.loads((R/'post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json').read_text())};saved={(r['question_id'],r['arm']):r for r in gz(PRE/'candidate_requests.jsonl.gz')}
 stores=collections.defaultdict(list)
 for p in R.rglob('*.jsonl'):
  try:
   with p.open(encoding='utf8') as f:
    for l in f:
     if '"request_sha256"' in l and '"raw_content"' in l:
      a=json.loads(l);stores[(a['request_sha256'],a.get('question_id'))].append((str(p.relative_to(ROOT)),a))
  except (ValueError,UnicodeError,OSError):pass
 pricing=_load_model_pricing('deepseek/deepseek-v4.1-flash-1017');rows=[];requests={};failures=[];visual=[]
 block=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\].*?\[/ref_id=\1\]',re.S);refr=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)')
 for i,q in enumerate(sorted(freeze['question_request_sha256'])):
  g=train[q];base,_=_apply_rv2_over_base(pb.get(q,a0[q]['final_request']),qid=q,question=g['question'],answer_unit=g.get('answer_unit') or 'is_blank',visible_node_ids=a0[q].get('node_ids') or [],v1_rec=vis.get(q),enable_tbl=True,enable_chd=False)
  s=saved[q,'child_plus_placement'];cp=s['request'];p=saved[q,'placement']['request'];bh=digest(base);ch=digest(cp)
  assert bh==freeze['question_request_sha256'][q]==s['backbone_sha256'] and ch==s['request_sha256'] and digest(relocate_post_cue_evidence(base))==digest(p)
  bm=base['messages'][1]['content'];cm=cp['messages'][1]['content']; head,tail=bm.split(CUE); counts=collections.Counter(x.group(0) for x in block.finditer(tail));lost=[b for b,n in counts.items() for _ in range(max(0,n-cm[len(head):].count(b)))];basefields={k:v for k,v in base.items() if k!='messages'};cpfields={k:v for k,v in cp.items() if k!='messages'}
  integrity={'base_prefix_preserved':cm.startswith(head),'postcue_source_blocks_preserved':not lost,'message_roles_and_non_user_messages_preserved':base['messages'][:1]==cp['messages'][:1] and base['messages'][2:]==cp['messages'][2:] and {k:v for k,v in base['messages'][1].items() if k!='content'}=={k:v for k,v in cp['messages'][1].items() if k!='content'},'request_fields_preserved':basefields==cpfields,'cue_once_at_end':cm.count(CUE)==1 and not cm.split(CUE)[1].strip(),'within_256000_bytes':len(json.dumps(cp,ensure_ascii=False).encode())<=256000,'baseline_visible_refs_preserved':set(refr.findall(bm))<=set(refr.findall(cm)),'lost_baseline_blocks':len(lost)}
  if not all(v for k,v in integrity.items() if k!='lost_baseline_blocks'):failures.append({'question_id':q,'integrity':integrity})
  isvisual='source_type=raster_figure' in bm or 'V1 Comparative Visual Extraction' in bm
  if isvisual and paired[q]['tbl_val']=='True':visual.append({'question_id':q,'baseline_score':paired[q]['tbl_score'],'raster_blocks_preserved':all(cm[len(head):].count(b)>=n for b,n in counts.items() if 'source_type=raster_figure' in b),'all_baseline_blocks_preserved':not lost,'changed':ch!=bh})
  bref=set(refr.findall(bm));cref=set(refr.findall(cm));gold=_gold_refs(g['ref_id']);base_store='outputs/research/'+paired[q]['tbl_store'];bresp=next((rec for path,rec in stores[(bh,q)] if path==base_store),None);assert bresp
  matches=stores.get((ch,q),[])
  # If bodies are identical, use the identical recorded backbone response. Otherwise prefer factorial-screen response.
  chosen=(base_store,bresp) if ch==bh else next(((path,rec) for path,rec in matches if path.endswith('/factorial_fresh_responses.jsonl')),matches[0] if matches else None)
  wb=len(json.dumps(cp,ensure_ascii=False).encode());res=conservative_reservation_usd(wb,8192,pricing);est=(Decimal(int(wb/3.8))*pricing['prompt_per_token']+Decimal(450)*pricing['completion_per_token']).quantize(Decimal('0.000000001'))
  def is_screen(path):return bool(path and ('screen' in path.lower() or 'factorial_fresh_responses' in path))
  rec={'question_id':q,'baseline_sha256':bh,'cp_sha256':ch,'baseline_wire_sha256':hashlib.sha256(json.dumps(base,ensure_ascii=False).encode()).hexdigest(),'cp_wire_sha256':hashlib.sha256(json.dumps(cp,ensure_ascii=False).encode()).hexdigest(),'changed':bh!=ch,'baseline_response_store':base_store,'cp_response_store':chosen[0] if chosen else None,'cp_all_matching_response_stores':[x[0] for x in matches],'baseline_screening_reuse':is_screen(base_store),'cp_screening_reuse':is_screen(chosen[0]) if chosen else False,'baseline_answer_correct':paired[q]['tbl_val']=='True','baseline_score':paired[q]['tbl_score'],'visual_evidence_present':isvisual,'integrity':integrity,'baseline_gold_docs_present':[x for x in gold if x in bref],'cp_gold_docs_present':[x for x in gold if x in cref],'wire_bytes':wb,'reservation_usd':str(res),'estimated_actual_usd':str(est)}
  rows.append(rec);requests[ch]=cp;requests[bh]=base
  if (i+1)%10==0:print(f'60q {i+1}/60',flush=True)
 fresh=[];seen=set()
 for row in rows:
  if row['cp_response_store'] is None and row['cp_sha256'] not in seen:seen.add(row['cp_sha256']);fresh.append(row)
 tot=sum((Decimal(r['reservation_usd']) for r in fresh),Decimal(0));actual=sum((Decimal(r['estimated_actual_usd']) for r in fresh),Decimal(0));run=Decimal(0);peak=Decimal(0)
 for row in fresh:peak=max(peak,run+Decimal(row['reservation_usd']));run+=Decimal(row['estimated_actual_usd'])
 exclusions=[r['question_id'] for r in rows if r['baseline_screening_reuse'] or r['cp_screening_reuse']];maxwire=max(r['wire_bytes'] for r in rows)
 result={'status':'PREPARED_NOT_AUTHORIZED','paid_calls':0,'comparison':'frozen PRV + R_v2_tbl (0.8934) versus child descent plus pre-cue placement','zero_touch_overlap':0,'n':len(rows),'changed_count':sum(r['changed'] for r in rows),'integrity_failures':failures,'successful_visual_controls':visual,'q004':'mandatory historical regression unwaived','matched_rows':rows,'sensitivity_excluding_reused_screening_responses':{'excluded_question_ids':exclusions,'n_excluded':len(exclusions),'n_retained':len(rows)-len(exclusions),'definition':'exclude paired questions if either selected baseline or CP response is a screening response; prediction unavailable until remaining requests run','include_all_60_as_primary':True},'fresh_requests':[{'question_id':r['question_id'],'request_sha256':r['cp_sha256'],'wire_sha256':r['cp_wire_sha256'],'wire_bytes':r['wire_bytes'],'reservation_usd':r['reservation_usd'],'estimated_actual_usd':r['estimated_actual_usd']} for r in fresh],'budget':{'fresh_unique_requests':len(fresh),'estimated_actual_usd':str(actual),'estimated_sequential_peak_usd':str(peak),'total_reservations_usd':str(tot),'max_wire_bytes':maxwire,'estimate':'local snapshot prices; wire_bytes / 3.8 input tokens and 450 output tokens each; not a bound','reservation':'wire_bytes / 2.8 + 2048 input tokens and 8192 output tokens; tokenizer assumption not proved conservative','sequential_peak':'max prior estimated settled plus next reservation in manifest order','worst_case_cumulative':'sum of reservations, conditional on reservation assumptions','no_retries':True,'no_provider_cache_discount':True,'pricing':{k:str(v) for k,v in pricing.items() if k in ('prompt_per_token','completion_per_token','context_length','max_completion_tokens')},'budget_authorization':'required before any dispatch'},'holds':['S','B operand organization','numerical canonicalization'],'promotion':False,'stage19':False}
 # Attach the 77q integrity gate if available; never label a node-loss run dispatch-ready.
 gate_path=OUT/'cp_77q_integrity.json'
 if gate_path.exists():
  gate=json.loads(gate_path.read_text());result['offline_gate_77q']={'status':'FAIL_BASELINE_RECOVERY_NODE_LOSS' if gate['node_losses'] else 'PASS','baseline_node_loss_qids':gate['node_losses'],'judged_gold_group_loss_qids':gate['gold_group_losses'],'baseline_recovered_text_loss_qids':gate.get('baseline_recovered_text_loss_qids',[]),'q469_group_hits':'2/2 preserved' if gate['q469']['arms']['CP']['gold_group_hits']==2 else 'check','q516':'protected span preserved in synthetic prompt' if gate['q516']['CP_preserved'] else 'FAIL','note':'77q is a retrieval/serialized-proxy replay, not full native request execution; investigate any losses before dispatch.'}
  if gate['node_losses'] or gate['gold_group_losses']:result['status']='BLOCKED_77Q_NON_EVICTION_GATE_NOT_AUTHORIZED'
 spent=Decimal(0);envelope_total=Decimal(0);envelope_peak=Decimal(0)
 for r in result['fresh_requests']:
  bound=(Decimal(r['wire_bytes']+2048)*pricing['prompt_per_token']+Decimal(8192)*pricing['completion_per_token']).quantize(Decimal('0.000000001'));r['byte_envelope_reservation_usd']=str(bound);envelope_total+=bound;envelope_peak=max(envelope_peak,spent+bound);spent+=Decimal(r['estimated_actual_usd'])
 result['budget']['byte_envelope_total_reservations_usd']=str(envelope_total);result['budget']['byte_envelope_estimated_sequential_peak_usd']=str(envelope_peak);result['budget']['byte_envelope_method']='one input token per serialized wire byte plus 2048 framing tokens and 8192 output tokens at local snapshot prices; conditional bound, unverified provider tokenization and fee policy'
 if result['status'].startswith('BLOCKED'):result['budget']['eligibility']='BLOCKED: baseline recovery nodes lost in 77q proxy; no dispatch until gate resolved'
 (OUT/'CP_60Q_MANIFEST.json').write_text(json.dumps(result,indent=2,ensure_ascii=False));
 with gzip.open(OUT/'CP_60Q_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
  for sha,obj in requests.items():f.write(json.dumps({'canonical_sha256':sha,'request':obj},ensure_ascii=False)+'\n')
 print(json.dumps({'changed':result['changed_count'],'integrity_failures':failures,'visual':visual,'budget':result['budget'],'sensitivity':result['sensitivity_excluding_reused_screening_responses']},indent=2),flush=True)
if __name__=='__main__':main()
