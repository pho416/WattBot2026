import json,gzip,re
from decimal import Decimal
from pathlib import Path
import Score as sc
from repro.stage15.stage15_runner import ModelResponseError,parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
P=Path('outputs/research/unified_evidence_organization_20261128');L=json.loads((P/'INTERLEAVED_POSITION_EXECUTION_LEDGER.json').read_text());gold=json.load(open('outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));req={(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(P/'INTERLEAVED_POSITION_REQUESTS.jsonl.gz','rt'))};meta=load_metadata_index();out={'prior_usd':L['prior'],'cap_usd':L['cap'],'samples':[]}
for e in L['entries']:
 if e['status']!='completed':continue
 q=e['question_id'];g=gold[q];res=e['response'];choice=(res.get('choices') or [{}])[0];raw=(choice.get('message') or {}).get('content') or '';b=req[q,e['arm']]['request'];vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',b['messages'][1]['content']));ok=True
 try:p=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True)
 except (ModelResponseError,ValueError,KeyError):p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
 p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta);bits=sc.row_bits(g,{'answer_value':p['answer_value'],'answer_unit':g['answer_unit'],'ref_id':p['ref_id']});pr,rc,f1=sc.ref_prf(g['ref_id'],p['ref_id']);out['samples'].append({'question_id':q,'arm':e['arm'],'replicate':e['replicate'],'response_id':res.get('id'),'answer_value':p['answer_value'],'answer':p.get('answer'),'explanation':p.get('explanation'),'refs':p['ref_id'],'correct':bool(bits['val']),'answerability_correct':bool(bits['na']),'citation_precision':pr,'citation_recall':rc,'citation_f1':f1,'score':.75*float(bits['val'])+.2*float(f1)+.05*float(bits['na']),'parse_ok':ok,'finish':choice.get('finish_reason'),'usage':res['usage'],'cost_usd':e['cost']})
out['paid_cost_usd']=str(sum((Decimal(e['cost']) for e in L['entries'] if e['status']=='completed'),Decimal(0)));out['committed_usd']=str(Decimal(L['prior'])+Decimal(out['paid_cost_usd']));out['unresolved']=[{k:v for k,v in e.items() if k!='response'} for e in L['entries'] if e['status']!='completed'];(P/'INTERLEAVED_POSITION_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
for q in ('q052','q029','q183','q004'):
 print(q)
 for arm in ('A','P'):
  ss=[x for x in out['samples'] if x['question_id']==q and x['arm']==arm];print(arm,[(x['answer_value'],x['correct'],x['citation_f1'],round(x['score'],4)) for x in ss])
print('cost',out['paid_cost_usd'],'committed',out['committed_usd'],'unresolved',len(out['unresolved']))
