import gzip,json,hashlib,re,math,copy
from pathlib import Path
from wattbot.common import digest
from transformers import AutoTokenizer
P=Path('outputs/research/context_position_ablation_20261128');prev=Path('outputs/research/context_interference_ablation_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');Q=['q009','q029','q052','q183','q004','q104','q108','q324','q326','q334','q444','q541','q555'];C={r['question_id']:r for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in Q}
a0={}
for p in ['outputs/research/stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz','outputs/research/stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
 for x in map(json.loads,gzip.open(p,'rt')):
  if x['question_id'] in Q and x['arm']=='B5':a0[x['question_id']]=x
sha=lambda s:hashlib.sha256(s.encode()).hexdigest();tag=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)\]');blocks={};inv={};requests=[]
for q in Q:
 b=C[q]['request'];u=b['messages'][1]['content'];ctx=u.index('\n\nContext:')+len('\n\nContext:');ret=u.rindex('\n\nReturn STRICT JSON');cue=u.rindex('JSON Answer:');regions=[(ctx,ret,'main'),(ret,cue,'supplemental_after_output_instructions')];ls=[]
 base=a0[q]['final_request']['messages'][1]['content']
 for start,end,region in regions:
  text=u[start:end]; tags=list(tag.finditer(text))
  if region=='main': assert tags and not text[:tags[0].start()].strip()
  for i,m in enumerate(tags):
   a=start+m.start();z=start+(tags[i+1].start() if i+1<len(tags) else len(text));txt=u[a:z]
   marker=re.search(r'Selective recovery \[([^\]]+)\]',txt);label=marker.group(1) if marker else None
   origin='child_descent' if label and 'child_descent' in label else ('selective_recovery_other' if label else ('visible_in_b5_base' if txt.strip() in base else 'unresolved'))
   types=[]
   if re.search(r'\btable\b|\|[^\n]*\||PDF-cell-extractor',txt,re.I):types.append('table_marker')
   if re.search(r'\b(versus|compared|ratio|difference|higher|lower|caus|because|relative)\b',txt,re.I):types.append('relation_marker')
   if re.search(r'\b(about|approximately|only|at least|at most|including|excluding|average|mean|median|range)\b',txt,re.I):types.append('qualifier_marker')
   if re.search(r'\d',txt):types.append('numeric_marker')
   ls.append({'ordinal':len(ls),'source_id':m.group(1),'start':a,'end':z,'text_sha256':sha(txt),'bytes':len(txt.encode()),'placement':region,'origin':origin,'recovery_marker':label,'features':types})
 assert len(ls)==len(tag.findall(u));blocks[q]=ls
 inv[q]={'canonical_request_sha256':digest(b),'wire_sha256':sha(json.dumps(b,ensure_ascii=False)),'block_count':len(ls),'blocks':ls,'c2_attribution':'unknown: not explicitly labelled in wire; B5 receipt does not identify all C2 blocks','b5_attribution':'base-membership only; presence in B5 body does not establish B5 expansion origin','complete_source_tag_coverage':True,'untagged_visual_or_structured_evidence_audited':False}
(P/'WIRE_BLOCK_INVENTORY.json').write_text(json.dumps(inv,indent=2)+'\n')
model='data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6';tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=True)
def count(b):return sum(len(tok.encode(m['content'],add_special_tokens=False,truncation=False)) for m in b['messages'])
results={}
for q in Q:
 b=C[q]['request'];u=b['messages'][1]['content'];ls=blocks[q]; n=len(ls);results[q]={}
 for frac in (75,50):
  k=math.ceil(n*frac/100)
  for mode in ('position','random'):
   if mode=='position':keep=set(range(k))
   else:keep=set(sorted(range(n),key=lambda i:sha('wattbot-random-block-v1|'+q+'|'+str(frac)+'|'+str(i)+'|'+ls[i]['text_sha256']))[:k])
   pieces=[];last=0
   for x in ls:
    pieces.append(u[last:x['start']]);pieces.append(u[x['start']:x['end']] if x['ordinal'] in keep else '');last=x['end']
   pieces.append(u[last:]);new=''.join(pieces);body=copy.deepcopy(b);body['messages'][1]['content']=new;old=[x for x in ls if x['ordinal'] not in keep];kept=[x for x in ls if x['ordinal'] in keep];assert len(kept)==k and len(tag.findall(new))==k and all(x['text_sha256']==sha(u[x['start']:x['end']]) for x in ls)
   key=f'{mode}_{frac}';r={'question_id':q,'arm':key,'retained':len(kept),'removed':len(old),'retained_ordinals':sorted(keep),'removed_ordinals':[x['ordinal'] for x in old],'retained_sources':sorted({x['source_id'] for x in kept}),'removed_source_ids_no_remaining_blocks':sorted({x['source_id'] for x in old}-{x['source_id'] for x in kept}),'recovery_retained':{t:sum(x['origin']==t for x in kept) for t in ('child_descent','selective_recovery_other','visible_in_b5_base','unresolved')},'recovery_removed':{t:sum(x['origin']==t for x in old) for t in ('child_descent','selective_recovery_other','visible_in_b5_base','unresolved')},'supplemental_blocks_retained':sum(x['placement']!='main' for x in kept),'supplemental_blocks_removed':sum(x['placement']!='main' for x in old),'feature_marker_retained':{t:sum(t in x['features'] for x in kept) for t in ('table_marker','numeric_marker','qualifier_marker','relation_marker')},'feature_marker_removed':{t:sum(t in x['features'] for x in old) for t in ('table_marker','numeric_marker','qualifier_marker','relation_marker')},'retained_bytes':sum(x['bytes'] for x in kept),'removed_bytes':sum(x['bytes'] for x in old),'input_proxy_tokens':count(body),'canonical_sha256':digest(body),'wire_sha256':sha(json.dumps(body,ensure_ascii=False)),'wire_bytes':len(json.dumps(body,ensure_ascii=False).encode()),'semantic_retention':'not verified; feature markers cannot establish operand, qualifier, relation or competing-interpretation preservation','request':body};results[q][key]={k:v for k,v in r.items() if k!='request'};requests.append(r)
(P/'ARM_INVENTORY.json').write_text(json.dumps(results,indent=2)+'\n')
with gzip.open(P/'FROZEN_CANDIDATE_REQUESTS.jsonl.gz','wt') as f:
 for x in requests:f.write(json.dumps(x,ensure_ascii=False)+'\n')
print('q',len(Q),'blocks',sum(len(x) for x in blocks.values()),'requests',len(requests),'tripled calls',len(requests)*3)
