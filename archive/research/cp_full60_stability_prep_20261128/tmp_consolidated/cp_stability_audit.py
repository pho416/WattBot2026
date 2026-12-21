import json,gzip,glob,csv,importlib.util,re,collections,hashlib,ast
from pathlib import Path
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import METADATA_CSV,load_metadata_index,validate_and_ground_citations
from wattbot.common import digest
P=Path('outputs/research'); out=P/'cp_native_stability_20261128';old=P/'post_oracle_cp_60q_prep_20261127';m=json.loads((old/'CP_60Q_MANIFEST.json').read_text());h=json.loads((old/'CP_60Q_WAFER_COMPAT_RESULTS.json').read_text());
a={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open(old/'CP_60Q_REQUESTS.jsonl.gz','rt'))};b={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(old/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};lookup={};requests={};pairs={x['question_id']:x for x in h['pairs']}
for row in m['matched_rows']:
 q=row['question_id'];os=row['cp_sha256'];ps=pairs[q]['cp']['effective_sha256'];oldbody=a[os];newbody=b[ps];assert digest(oldbody)==os and digest(newbody)==ps
 assert {k:v for k,v in oldbody.items() if k!='provider'}=={k:v for k,v in newbody.items() if k!='provider'}
 for sha,kind,body in [(os,'original_unpinned',oldbody),(ps,'pinned',newbody)]:
  if sha in lookup:assert lookup[sha]['question_id']==q
  lookup[sha]={'question_id':q,'kind':kind};requests[sha]=body
spec=importlib.util.spec_from_file_location('official','data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV); ids={x['question_id'] for x in m['matched_rows']};gold={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig')) if r['id'] in ids};records=[];seen=set()
for path in glob.glob(str(P/'**/*[rR][eE][sS][pP][oO][nN][sS][eE]*.jsonl'),recursive=True):
 for i,line in enumerate(open(path),1):
  try:r=json.loads(line);sha=r.get('request_sha256') or r.get('effective_sha256')
  except Exception:continue
  if sha not in lookup or not isinstance(r.get('raw_content'),str):continue
  if path.endswith('M1_SCN_SCREENING_RESPONSES.jsonl') and r.get('arm')!='A':continue
  q=lookup[sha]['question_id'];g=gold[q];body=requests[sha];raw=r['raw_content'];fingerprint=hashlib.sha256(json.dumps([sha,raw,r.get('usage'),r.get('actual_cost_usd')],sort_keys=True).encode()).hexdigest()
  if fingerprint in seen:continue
  seen.add(fingerprint)
  try:p=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True);parse_ok=True
  except ModelResponseError:p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''};parse_ok=False
  refs=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=refs,metadata_index=meta)
  bits=sc.row_bits(g,{**p,'answer_unit':g['answer_unit']});pr,rec,f=sc.ref_prf(g['ref_id'],p['ref_id']);val=p['answer_value'];cit=p['ref_id'];
  if isinstance(cit,str) and cit.startswith('['):
   try:cit=ast.literal_eval(cit)
   except (ValueError,SyntaxError):pass
  cit=sorted(cit) if isinstance(cit,list) else cit
  records.append({'question_id':q,'request_sha256':sha,'request_kind':lookup[sha]['kind'],'source':path,'line':i,'provider':r.get('provider'),'response_id':r.get('response_id'),'response_fingerprint':fingerprint,'answer_value':val,'answer_correct':bool(bits['val']),'citations':cit,'citation_f1':f,'citation_precision':pr,'citation_recall':rec,'official_score':round(.75*float(bits['val'])+.2*float(bits['ref'])+.05*float(bits['na']),6),'abstained':val=='is_blank','parse_ok':parse_ok,'usage':r.get('usage'),'actual_cost_usd':r.get('actual_cost_usd')})
groups=collections.defaultdict(list)
for r in records:groups[r['request_sha256']].append(r)
repeats=[]
for sha,rs in groups.items():
 if len(rs)<2:continue
 canon=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=False)
 correct={r['answer_correct'] for r in rs};
 repeats.append({'question_id':rs[0]['question_id'],'request_sha256':sha,'kind':rs[0]['request_kind'],'n':len(rs),'answer_agreement':len({canon(x['answer_value']) for x in rs})==1,'citation_agreement':len({canon(x['citations']) for x in rs})==1,'abstention_agreement':len({x['abstained'] for x in rs})==1,'score_agreement':len({x['official_score'] for x in rs})==1,'classification':'intermittently_correct' if len(correct)>1 else 'consistently_correct_observed' if True in correct else 'consistently_wrong_observed','observations':rs})
model_visible=[]
for q in sorted(ids):
 rs=[r for r in records if r['question_id']==q];
 if len({r['request_kind'] for r in rs})>1:model_visible.append({'question_id':q,'n':len(rs),'observations':rs})
result={'methods':{'exact':'same canonical full request hash; distinct saved response records; duplicate exact content/usage/cost fingerprints collapsed','model_visible':'full request bodies equal after removal of provider field; routing and backend equivalence not established','limitations':'no backend revision or seed guarantees, unbalanced exposed cohort, response records may lack generation IDs, no independence or distribution guarantees; correctness refers to official scorer'},'question_count':len(ids),'record_count':len(records),'exact_repeat_groups':repeats,'model_visible_groups':model_visible}
(out/'HISTORICAL_STABILITY_OBSERVATIONS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print('records',len(records),'exact groups',len(repeats),'exact qs',len({x['question_id'] for x in repeats}),'model visible groups',len(model_visible))
for x in sorted(repeats,key=lambda x:x['question_id']):print(x['question_id'],x['kind'],x['n'],x['classification'],'answer',x['answer_agreement'],'citation',x['citation_agreement'],'abstention',x['abstention_agreement'],'score',x['score_agreement'],[(r['answer_value'],r['citations'],r['official_score']) for r in x['observations']])
