import copy,gzip,hashlib,json,re
from pathlib import Path
from decimal import Decimal
from transformers import AutoTokenizer
from wattbot.common import digest
O=Path('outputs/research/context_interference_ablation_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');D=Path('outputs/research/capability_first_diagnostic_20261128');sel=json.loads((O/'CONTEXT_SELECTION_GOLD_FREE.json').read_text());questions=json.loads((O/'PREREGISTERED_CLARIFIED_QUESTIONS.json').read_text());controls=json.loads((O/'UNPAIRED_CONTROL_PREREGISTRATION.json').read_text());qs=list(sel);cp={r['question_id']:r for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs};st={r['question_id']:r for r in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if r['question_id'] in qs};assert len(qs)==13 and len(cp)==13
model='data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6';tok=AutoTokenizer.from_pretrained(model,local_files_only=True,trust_remote_code=True);rows=[];baselines={}
def count(body):return sum(len(tok.encode(z['content'],add_special_tokens=False,truncation=False)) for z in body['messages'])
def make(q,arm):
 base=cp[q]['request'];body=copy.deepcopy(base);s=body['messages'][1]['content'];original=questions[q]['original_question'];clarified=questions[q]['clarified_question'];needle='\nQuestion: '+original+'\n\nContext:';assert s.count(needle)==1
 if arm in ('D','E'):s=s.replace(needle,'\nQuestion: '+clarified+'\n\nContext:',1)
 if arm in ('C','E'):
  start=s.index('\n\nContext:')+len('\n\nContext:');ret=s.rindex('\n\nReturn STRICT JSON');cue=s.rindex('JSON Answer:');tail=s[ret:cue];m=re.search(r'\[ref_id=([A-Za-z0-9_.-]+)\]',tail);instructions=tail[:m.start()] if m else tail;assert 'Return STRICT JSON' in instructions
  s=s[:start]+'\n'+(O/(q+'_candidate_context.txt')).read_text()+'\n'+instructions.rstrip()+'\n\nJSON Answer:'
 body['messages'][1]['content']=s;return body
for q in qs:
 base=cp[q]['request'];wire=json.dumps(base,ensure_ascii=False).encode();assert digest(base)==cp[q]['canonical_sha256'];usage=[x.get('usage') or {} for x in st[q]['samples']];vals=[int(u['prompt_tokens']) for u in usage if u.get('prompt_tokens') is not None];outvals=[int(u['completion_tokens']) for u in usage if u.get('completion_tokens') is not None];baselines[q]={'canonical_sha256':cp[q]['canonical_sha256'],'wire_sha256':hashlib.sha256(wire).hexdigest(),'compatible_response_count':len(st[q]['samples']),'response_ids_present':sum(bool(s.get('response_id')) for s in st[q]['samples']),'mean_billed_input_tokens':sum(vals)/len(vals) if vals else None,'mean_billed_output_tokens_including_reasoning':sum(outvals)/len(outvals) if outvals else None,'input_proxy_tokens':count(base)}
 for arm in ('C','D','E'):
  body=make(q,arm);w=json.dumps(body,ensure_ascii=False).encode();rows.append({'arm':arm,'question_id':q,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(w).hexdigest(),'wire_bytes':len(w),'input_proxy_tokens':count(body),'context_sha256':sel[q]['full_context_sha256'] if arm=='D' else sel[q]['candidate_context_sha256'],'status':'candidate_blocked_context_non_eviction_unverified' if arm in ('C','E') else 'preregistered_not_authorized','request':body})
# Each control question is independently presented with exactly one source passage.
template=cp['q052']['request'];old=questions['q052']['original_question'];u=template['messages'][1]['content'];intro=u[:u.index('Additional info (JSON):')];ret=u.rindex('\n\nReturn STRICT JSON');cue=u.rindex('JSON Answer:');tail=u[ret:cue];m=re.search(r'\[ref_id=([A-Za-z0-9_.-]+)\]',tail);contract=(tail[:m.start()] if m else tail).rstrip();unpaired=[]
for item in controls['items']:
 b=copy.deepcopy(template);s=intro+'Additional info (JSON): '+json.dumps({'answer_unit':item['answer_unit']},ensure_ascii=False)+'\n\nQuestion: '+item['question']+'\n\nContext:\n[ref_id='+item['source_id']+']\n'+item['passage']+'\n'
 if item['quote_options']:s+='\nQuote options:\nA: '+item['quote_options']['A']+'\nB: '+item['quote_options']['B']+'\n'
 s+=contract+'\n\nJSON Answer:';b['messages'][1]['content']=s;w=json.dumps(b,ensure_ascii=False).encode();unpaired.append({'arm':'unpaired','control_id':item['control_id'],'canonical_sha256':digest(b),'wire_sha256':hashlib.sha256(w).hexdigest(),'wire_bytes':len(w),'input_proxy_tokens':count(b),'passage_sha256':item['passage_sha256'],'status':'preregistered_not_authorized','request':b})
assert len(rows)==39 and len(unpaired)==16
for x in rows+unpaired:
 if x['wire_bytes']>256000:x['status']='blocked_wire_guard_no_truncation'
a=O/'PLANNED_REQUEST_BODIES.jsonl.gz'
with gzip.open(a,'wt',encoding='utf8') as f:
 for r in rows+unpaired:f.write(json.dumps(r,ensure_ascii=False)+'\n')
(O/'A_BASELINE_REUSE_INVENTORY.json').write_text(json.dumps(baselines,indent=2)+'\n')
print('body archive sha256',hashlib.sha256(a.read_bytes()).hexdigest(),'planned bodies',len(rows+unpaired))
for arm in ('C','D','E','unpaired'):
 xs=[r for r in rows+unpaired if r['arm']==arm];n=[r['input_proxy_tokens'] for r in xs];print(arm,'n',len(n),'total_proxy',sum(n),'min',min(n),'max',max(n),'blocked_wire',sum(r['status'].startswith('blocked_wire') for r in xs))
print('baseline A full-context measured mean tokens',round(sum(x['mean_billed_input_tokens'] for x in baselines.values() if x['mean_billed_input_tokens'] is not None)))
