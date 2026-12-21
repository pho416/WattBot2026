import json,re,gzip
from pathlib import Path
from decimal import Decimal
import Score as sc
from repro.stage15.stage15_runner import ModelResponseError,parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
P=Path('outputs/research/local_context_ablation_20261128');L=json.loads((P/'POSITION_ONLY_EXECUTION_LEDGER.json').read_text()); gold=json.load(open('outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));stable={x['question_id']:x for x in json.load(open('outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions']}; rows={x['question_id']:x for x in map(json.loads,gzip.open(P/'POSITION_ONLY_CANDIDATES.jsonl.gz','rt'))};meta=load_metadata_index();result={};total=Decimal(0)
for e in L['entries']:
 if e['status']!='completed':continue
 q=e['question_id'];g=gold[q];res=e['response'];raw=res['choices'][0]['message'].get('content') or '';finish=res['choices'][0].get('finish_reason');visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',rows[q]['request']['messages'][1]['content']));ok=True
 try:parsed=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True)
 except (ModelResponseError,ValueError,KeyError):parsed={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
 grounded,audit=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=meta);sub={'answer_value':grounded['answer_value'],'answer_unit':g['answer_unit'],'ref_id':grounded['ref_id']};bits=sc.row_bits(g,sub);pr,rc,f1=sc.ref_prf(g['ref_id'],grounded['ref_id']);score=.75*float(bits['val'])+.2*float(f1)+.05*float(bits['na']); usage=res['usage'];total+=Decimal(e['cost']);result.setdefault(q,[]).append({'replicate':e['replicate'],'raw_answer':raw,'parsed':grounded,'correct':bool(bits['val']),'citation_precision':pr,'citation_recall':rc,'citation_f1':f1,'official_score':score,'answerability_correct':bool(bits['na']),'parse_ok':ok,'finish':finish,'cost':e['cost'],'usage':usage,'response_id':res.get('id')})
out={'total_completed':sum(len(x) for x in result.values()),'cost_usd':str(total),'prior_including_q057_usd':L['prior'],'committed_usd':str(Decimal(L['prior'])+total),'cap_usd':L['cap'],'questions':{}}
for q in ('q052','q029','q183','q004'):
 old=stable[q]['samples'];new=result.get(q,[]);out['questions'][q]={'baseline':[{'value':x['parsed']['answer_value'],'ref_id':x['parsed']['ref_id'],'correct':x['correct'],'f1':x['f1'],'score':x['official_score'],'provider_id_present':bool(x['response_id'])} for x in old], 'position':new}
(P/'POSITION_ONLY_RESULTS.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps({q:{'baseline':[(x['value'],x['correct']) for x in v['baseline']],'position':[(x['parsed']['answer_value'],x['correct'],x['official_score']) for x in v['position']]} for q,v in out['questions'].items()},indent=2));print('cost',total,'committed',out['committed_usd'])
