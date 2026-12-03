import ast,csv,gzip,importlib.util,json,re
from pathlib import Path
from decimal import Decimal
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import METADATA_CSV,load_metadata_index,validate_and_ground_citations
O=Path('outputs/research/cp_reader_reasoner_repair_audit_20261128');P=Path('outputs/research/cp_reader_reasoner_pilot_20261128');m=json.loads((O/'REPAIR_ABLATION_MANIFEST.json').read_text());ledger=json.loads((O/'REPAIR_EXECUTION_LEDGER.json').read_text());base=json.loads((P/'BASELINE_DISTRIBUTIONS.json').read_text());old=json.loads((P/'PILOT_RESULTS.json').read_text());req={x['question_id']:x for x in map(json.loads,gzip.open(O/m['requests_file'],'rt'))};response=[json.loads(x) for x in (O/'REPAIR_NEW_RESPONSES.jsonl').read_text().splitlines()] if (O/'REPAIR_NEW_RESPONSES.jsonl').exists() else [];gold={x['id']:x for x in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig')) if x['id'] in m['question_order']};spec=importlib.util.spec_from_file_location('official','data/raw/Score.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);meta=load_metadata_index(METADATA_CSV);results=[]
for q in m['question_order']:
 b=base[q]['samples'];baseline={'n':len(b),'correct_count':sum(x['answer_correct'] for x in b),'mean_score':sum(x['official_score'] for x in b)/len(b),'answers':[x['answer_value'] for x in b]};r=next((x for x in response if x['question_id']==q),None);x={'question_id':q,'baseline':baseline,'original_pilot':'blocked_reader','status':'not_completed'}
 if r:
  assert r['request_sha256']==req[q]['reasoner_sha256'];g=gold[q];obj=req[q]['request'];raw=r['raw_content']
  try:v=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True);ok=True
  except ModelResponseError:v={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':''};ok=False
  refs=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',obj['messages'][1]['content']));v,_=validate_and_ground_citations(v,visible_refs=refs,metadata_index=meta);bits=sc.row_bits(g,{**v,'answer_unit':g['answer_unit']});pr,rec,f=sc.ref_prf(g['ref_id'],v['ref_id']);cit=v['ref_id'];
  if isinstance(cit,str) and cit.startswith('['):
   try:cit=ast.literal_eval(cit)
   except (ValueError,SyntaxError):pass
  score=.75*float(bits['val'])+.2*float(bits['ref'])+.05*float(bits['na']);x.update(status='completed',answer_value=v['answer_value'],correct=bool(bits['val']),citations=cit,official_score=score,citation_precision=pr,citation_recall=rec,citation_f1=f,parse_ok=ok,score_delta_vs_native_mean=score-baseline['mean_score'],answer_previously_observed=v['answer_value'] in baseline['answers'],cost_usd=r['actual_cost_usd'])
 results.append(x)
out={'status':ledger['status'],'actual_cost_usd':str(sum((Decimal(x['actual_cost_usd']) for x in response),Decimal(0))),'completed':len(response),'rows':results,'note':'Exploratory six-case ablation, chosen because original Reader outputs failed. Original 12-case pilot and failed gates unchanged. Exact-body historical native samples weighted by question; no statistical claims.'}
(O/'REPAIR_ABLATION_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps(out,indent=2,ensure_ascii=False))
