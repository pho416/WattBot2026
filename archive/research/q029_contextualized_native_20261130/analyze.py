import json,re,sys,statistics
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(O)]
import run
import Score as sc
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
rows,sched=run.verify();state=run.state();gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'))['q029'];meta=load_metadata_index();out=[]
for e in state['entries']:
 if e['status']!='completed':continue
 raw=((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content') or '';body=rows[e['arm']]['request'];vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']))
 try:parsed=parse_native_answer(raw,gold['question'],gold['answer_unit'],deterministic_v2=True);ok=True
 except (ModelResponseError,ValueError,KeyError):parsed={'answer':'is_blank','answer_value':'is_blank','answer_unit':gold['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
 parsed,_=validate_and_ground_citations(parsed,visible_refs=vis,metadata_index=meta);bits=sc.row_bits(gold,parsed);p,r,f=sc.ref_prf(gold['ref_id'],parsed['ref_id']);out.append({'ordinal':e['ordinal'],'arm':e['arm'],'replicate':e['replicate'],'answer':parsed['answer_value'],'explanation':parsed['explanation'],'refs':parsed['ref_id'],'correct':bool(bits['val']),'answerability':bool(bits['na']),'citation_precision':p,'citation_recall':r,'citation_f1':f,'official':.75*bits['val']+.2*f+.05*bits['na'],'false_abstention':sc.is_blank(parsed['answer_value']) and not sc.is_blank(gold['answer_value']),'parse_ok':ok,'cost_usd':e['cost']})
by={a:[x for x in out if x['arm']==a] for a in ('L','LW','LD','LDW')};effects={}
if all(len(by[a])>=1 for a in by):
 for field in ('correct','official','citation_f1'):
  x={a:next(r[field] for r in by[a] if r['replicate']==1) for a in by};effects[field]={'LD_minus_L':x['LD']-x['L'],'LDW_minus_LW':x['LDW']-x['LW'],'LW_minus_L':x['LW']-x['L'],'LDW_minus_LD':x['LDW']-x['LD'],'interaction':x['LDW']-x['LD']-x['LW']+x['L']}
d={'experiment_complete':len(out)==8,'status':'complete' if len(out)==8 else 'incomplete_budget_stop','completed':len(out),'intended':8,'rows':out,'per_arm':{a:{'n':len(v),'answers':[x['answer'] for x in v],'mean_official':statistics.mean(x['official'] for x in v) if v else None} for a,v in by.items()},'first_round_effects_only_exploratory':effects,'note':'Round 2 incomplete; first-round effects use one sample per arm and do not satisfy frozen two-per-arm design.'}
(O/'PARTIAL_NATIVE_RESULTS.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
