import collections,gzip,json,re,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(O)]
import run,Score as sc
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
plan,bodies=run.verify();ledger=run.state();gold=json.load(open(P/'cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index();events=collections.defaultdict(list)
for x in map(json.loads,gzip.open(O/'EXACT_REUSE.jsonl.gz','rt')):events[x['canonical_sha256']].append(x)
for e in ledger['entries']:
 if e['status']=='completed':events[e['canonical_sha256']].append({'source':'outputs/research/six_question_factorial_20261130/EXECUTION_LEDGER.json','response':e['response'],'response_id':e['response'].get('id'),'cost_usd':e['cost']})
def score(q,h,e):
 g=gold[q];body=bodies[h]['request'];raw=e.get('raw_content')
 if raw is None:raw=(((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content') or '')
 try:p=parse_native_answer(raw,g['question'],g['answer_unit'],deterministic_v2=True);ok=True
 except (ModelResponseError,ValueError,KeyError):p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
 vis=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',body['messages'][1]['content']));p,_=validate_and_ground_citations(p,visible_refs=vis,metadata_index=meta);bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);return {'answer':p['answer_value'],'refs':p['ref_id'],'explanation':p['explanation'],'correct':bool(bits['val']),'precision':pr,'recall':rc,'f1':f,'score':.75*bits['val']+.2*f+.05*bits['na'],'false_abstention':sc.is_blank(p['answer_value']) and not sc.is_blank(g['answer_value']),'parse_ok':ok,'provenance':e['source'],'response_id':e.get('response_id')}
streams={}
for h,body in bodies.items():
 ev=events[h][:2];rs=[score(body['question_id'],h,e) for e in ev];streams[h]={'n':len(rs),'responses':rs,'complete':len(rs)==2}
 if len(rs)==2:
  streams[h].update({'score':statistics.mean(x['score'] for x in rs),'accuracy':statistics.mean(x['correct'] for x in rs),'f1':statistics.mean(x['f1'] for x in rs),'precision':statistics.mean(x['precision'] for x in rs),'recall':statistics.mean(x['recall'] for x in rs),'consistency':max(collections.Counter(x['answer'] for x in rs).values())/2,'false_abstentions':sum(x['false_abstention'] for x in rs)})
# Exact historical A native first two, separately, from the preexisting authenticated stability store.
stable={x['question_id']:x['samples'] for x in json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'] if x['question_id'] in ('q029','q004','q025','q052','q009','q176')};base={}
for q,ss in stable.items():
 g=gold[q];rs=[]
 for s in ss[:2]:
  p=s['parsed'];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);rs.append({'answer':p['answer_value'],'refs':p['ref_id'],'correct':bool(bits['val']),'f1':f,'score':.75*bits['val']+.2*f+.05*bits['na']})
 base[q]={'answers':[x['answer'] for x in rs],'accuracy':statistics.mean(x['correct'] for x in rs),'score':statistics.mean(x['score'] for x in rs),'f1':statistics.mean(x['f1'] for x in rs),'consistency':max(collections.Counter(x['answer'] for x in rs).values())/2}
output={'new_calls':len(ledger['entries']),'cells':plan['cells'],'ineligible':plan['ineligible'],'streams':streams,'historical_A_first_two':base,'note':'Only exact body/configuration matches reused; reused and fresh streams are not necessarily contemporaneously matched; identical arms share samples.'}
(O/'RESULTS.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
for q in ('q029','q004','q025','q052','q009','q176'):
 print('\n',q,'baseline',base.get(q))
 for c in [x for x in plan['cells'] if x['question_id']==q]:
  z=streams[c['canonical_sha256']];print(c['arm'],z['n'],[x['answer'] for x in z['responses']],z.get('accuracy'),z.get('score'),z.get('f1'),[x['provenance'].split('/')[-2] for x in z['responses']])
