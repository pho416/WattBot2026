"""Scores saved screening responses; no provider call."""
import gzip,json,re,statistics as st
from decimal import Decimal
from pathlib import Path
import Score as sc
from repro.stage15.stage15_runner import ModelResponseError,parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
P=Path('outputs/research/cp_transfer_audit_20261129');state=json.load(open(P/'QWEN_V2_SCREEN_EXECUTION_LEDGER.json'))
gold=json.load(open('outputs/research/cp_offline_review_20261128/gold_exposed_60.json'))
req={(x['question_id'],x['arm']):x['request'] for x in map(json.loads,gzip.open(P/'QWEN_V2_SCREEN_REQUESTS.jsonl.gz','rt'))};meta=load_metadata_index();rows=[]
for e in state['entries']:
 q=e['question_id'];g=gold[q];res=e['response'];ch=(res.get('choices') or [{}])[0];content=(ch.get('message') or {}).get('content') or ''
 visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',req[q,e['arm']]['messages'][1]['content']));ok=True
 try:parsed=parse_native_answer(content,g['question'],g['answer_unit'],deterministic_v2=True)
 except (ModelResponseError,ValueError,KeyError):ok=False;parsed={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'}
 parsed,cit=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=meta);bits=sc.row_bits(g,{'answer_value':parsed['answer_value'],'answer_unit':g['answer_unit'],'ref_id':parsed['ref_id']});pr,rc,f1=sc.ref_prf(g['ref_id'],parsed['ref_id']);v=parsed['answer_value']
 gold_na=str(g['answer_value']).lower().strip()=='is_blank';ab=str(v).lower().strip()=='is_blank';u=res.get('usage') or {}
 rows.append({'question_id':q,'arm':e['arm'],'replicate':e['replicate'],'ordinal':e['ordinal'],'answer_value':v,'correct':bool(bits['val']),'refs':parsed['ref_id'],'gold_answer':g['answer_value'],'gold_refs':g['ref_id'],'citation_precision':pr,'citation_recall':rc,'citation_f1':f1,'official_score':.75*float(bits['val'])+.2*float(f1)+.05*float(bits['na']),'false_abstention':ab and not gold_na,'parse_ok':ok,'finish':ch.get('finish_reason'),'prompt_tokens':u.get('prompt_tokens'),'completion_tokens':u.get('completion_tokens'),'cost_usd':e['cost'],'latency_seconds':e.get('latency_seconds'),'response_id':res.get('id'),'explanation':parsed.get('explanation')})
m=lambda a:sum(a)/len(a)
out={'rows':rows,'physical_calls':len(rows),'unresolved':[e for e in state['entries'] if e['status']!='completed'],'actual_cost_usd':str(sum((Decimal(e['cost']) for e in state['entries']),Decimal(0)))}
out['committed_usd']=str(Decimal(state['prior'])+Decimal(out['actual_cost_usd']));out['remaining_to_cap_usd']=str(Decimal(state['cap'])-Decimal(out['committed_usd']));out['summary']={}
for q in ('q029','q004'):
 s={}
 for a in 'AP':
  r=[x for x in rows if x['question_id']==q and x['arm']==a];s[a]={'n':len(r),'accuracy':m([x['correct'] for x in r]),'cit_p':m([x['citation_precision'] for x in r]),'cit_r':m([x['citation_recall'] for x in r]),'cit_f1':m([x['citation_f1'] for x in r]),'official':m([x['official_score'] for x in r]),'false_abstentions':sum(x['false_abstention'] for x in r),'values':[x['answer_value'] for x in sorted(r,key=lambda z:z['replicate'])],'distinct_values':len({x['answer_value'] for x in r}),'mean_latency':m([x['latency_seconds'] or 0 for x in r]),'prompt_tokens':[x['prompt_tokens'] for x in r],'completion_tokens':[x['completion_tokens'] for x in r],'cost':str(sum(Decimal(x['cost_usd']) for x in r))}
 pairs=[]
 for k in (1,2,3):
  a=[x for x in rows if x['question_id']==q and x['arm']=='A' and x['replicate']==k][0];p=[x for x in rows if x['question_id']==q and x['arm']=='P' and x['replicate']==k][0]
  pairs.append({'rep':k,'flip':'positive' if p['correct'] and not a['correct'] else 'negative' if a['correct'] and not p['correct'] else 'tie','official_delta':p['official_score']-a['official_score'],'cit_f1_delta':p['citation_f1']-a['citation_f1']})
 s['pairs']=pairs;out['summary'][q]=s
json.dump(out,open(P/'QWEN_V2_SCREEN_RESULTS.json','w'),indent=1,default=str)
for x in sorted(rows,key=lambda z:z['ordinal']):print(x['ordinal'],x['question_id'],x['arm'],x['replicate'],x['answer_value'],x['correct'],x['refs'],round(x['citation_f1'],2),round(x['official_score'],3),x['false_abstention'],x['completion_tokens'],x['cost_usd'])
print(json.dumps({k:out[k] for k in ['physical_calls','unresolved','actual_cost_usd','committed_usd','remaining_to_cap_usd']}));print(json.dumps(out['summary'],indent=1,default=str))
