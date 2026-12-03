import ast,gzip,hashlib,json,re,sys
from decimal import Decimal
from pathlib import Path
sys.path.insert(0,'.')
from wattbot.common import digest
from repro.m1_scn.auto_p3_remediation import PROVIDER
P=Path('outputs/research/cp_full60_stability_prep_20261128');O=Path('outputs/research/llm_option_constructor_diagnostic_20261128');Q=('q009','q029','q004','q086')
prompt=(O/'CONSTRUCTOR_PROMPT.txt').read_text();assert hashlib.sha256(prompt.encode()).hexdigest()=='c7098d4086f07eace45b1178078421ddf355d46613bbb3ab42e77ad91e3b3187'
alias=json.loads((O/'PRIVATE_CANDIDATE_ALIAS_MAPPING.json').read_text())['cases'];st={x['question_id']:x for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if x['question_id'] in Q};b2={x['question_id']:json.loads(x['raw_content']) for x in map(json.loads,(P/'PHASE_B2_RESPONSES.jsonl').read_text().splitlines()) if x['question_id'] in Q};cp={x['question_id']:x for x in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in Q}
rows=[];audit={}
for q in Q:
 base=st[q]['ensemble']; refs=ast.literal_eval(base['refs']);chosen=next(x for x in st[q]['samples'] if str(x['parsed'].get('answer_value'))==base['answer'] and set(ast.literal_eval(x['parsed']['ref_id']))==set(refs)); raw=chosen['parsed']['explanation']; text=raw
 text=re.sub(r'^The answer_unit is .*?\.\s*','',text)
 text=re.sub(r'\s*\(1,290,000 kWh\)','',text)
 text=re.sub(r'dividing 1,290,000 kWh by','dividing training electricity by',text,flags=re.I)
 text=re.sub(r'\s+gives\s+(?:about\s+)?\d.*$', '.',text,flags=re.I)
 text=re.sub(r',\s*so the answer is expressed as .*$', '.',text,flags=re.I)
 text=text.strip();assert text and text!=raw
 candidates={c['id']:c for c in b2[q].get('candidate_calculations',[])+b2[q].get('qualitative_candidates',[])};paths=[]; native_alias=None
 for a in alias[q]:
  old=a['private_original_candidate_id'];id=a['neutral_candidate_id']
  if old=='E5':
   native_alias=id; d={'path_id':id,'reasoning':text,'evidence':[{'source_id':r} for r in refs],'assumptions':[],'calculation_structure':[]}
  else:
   c=candidates[old];ops=c.get('input_operands') or c.get('supporting_evidence') or []
   ev=[{k:v for k,v in x.items() if k in ('name','value','unit','scope','qualifier','source_id','excerpt') and v is not None} for x in ops]
   expressions=[]
   for x in c.get('derived_operands') or []:
    item={k:x[k] for k in ('name','expression','unit','assumptions') if x.get(k) is not None};expressions.append(item)
   if c.get('mathematical_expression'):
    e=re.sub(r'\s*=\s*[-+]?\d[\d,.]*\s*$','',str(c['mathematical_expression'])).strip();expressions.append({'expression':e})
   reasoning=c.get('interpretation_label') or c.get('reasoning_basis') or ''
   if c.get('scope_compatibility_notes'):reasoning+='\n'+c['scope_compatibility_notes']
   d={'path_id':id,'reasoning':reasoning,'evidence':ev,'assumptions':c.get('assumptions') or [],'calculation_structure':expressions}
  paths.append(d)
 user0=cp[q]['request']['messages'][1]['content'];a=user0.index('Additional info (JSON):');b=user0.rindex('\n\nReturn STRICT JSON');context=user0[a:b]
 msg=context+'\n\nCandidate paths (neutral IDs):\n'+json.dumps(paths,ensure_ascii=False,indent=2)+'\n\nReturn the requested constructor JSON:'
 body={'model':cp[q]['request']['model'],'messages':[{'role':'system','content':prompt},{'role':'user','content':msg}],'temperature':0.0,'max_tokens':16384,'reasoning':{'effort':'medium'},'provider':PROVIDER}
 wire=json.dumps(body,ensure_ascii=False).encode();assert len(wire)<=256000
 rows.append({'question_id':q,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'request':body})
 audit[q]={'candidate_count':len(paths),'native_path_alias_private':native_alias,'native_explanation_sha256':hashlib.sha256(raw.encode()).hexdigest(),'native_representation':text,'native_saved_source_refs':refs,'native_has_explicit_quoted_excerpts':False,'b2_paths':len(paths)-1,'candidate_schema_keys':list(paths[0]),'all_source_excerpts_preserved':all(all(op.get('excerpt') in msg for op in c.get('input_operands',[]) + c.get('supporting_evidence',[]) if op.get('excerpt')) for c in candidates.values()),'full_original_evidence_preserved':context in msg,'native_redaction_changed_text':raw!=text,'native_computed_answer_explicitly_redacted':True}
with gzip.open(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for r in rows:f.write(json.dumps(r,ensure_ascii=False)+'\n')
(O/'M1_CONSTRUCTOR_PATH_AUDIT.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False)+'\n')
print('requests',len(rows));print(json.dumps({q:{k:v for k,v in a.items() if k not in ('native_representation','native_path_alias_private','native_saved_source_refs')} for q,a in audit.items()},indent=2))
