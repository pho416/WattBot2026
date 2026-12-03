import sys,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research/qwen_three_arm_staged_20261129';O=Path(__file__).parent;sys.path.insert(0,str(P));import run_experiment as run
m,req=run.frozen();state=run.state();res=json.load(open(P/'OFFLINE_EVALUATION_RESULTS.json'));assert len(state['entries'])==45 and all(e['status']=='completed' for e in state['entries']);assert all(x['e5_decision']['complete'] for v in res['questions'].values() for x in v.values())
allrows=[];loss=[]
for q in m['cohort']:
 for a in 'ABC':
  z=res['questions'][q][a];events=[e for e in state['entries'] if e['question_id']==q and e['arm']==a];assert len(events)==len(z['observations'])==z['e5_decision']['used']
  chosen=z['e5']['selected']; ss=[]
  for e,scored in zip(events,z['observations']):
   assert e['replicate']==scored['replicate'] and e['answer_value']==scored['answer']; raw=e['response']['choices'][0]['message']['content']; item={'ordinal':e['ordinal'],'question_id':q,'arm':a,'replicate':e['replicate'],'value':scored['answer'],'refs':scored['refs'],'score':scored['official'],'correct':scored['correct'],'citation_f1':scored['f1'],'raw_response':raw,'selected':scored['replicate']==chosen['replicate']};ss.append(item);allrows.append(item)
  better=[x for x in ss if x['score']>chosen['official']+1e-9]
  if better:loss.append({'question_id':q,'arm':a,'consumed':len(events),'selected':next(x for x in ss if x['selected']),'better_candidates':better,'selection_loss':z['e5']['selection_loss']})
assert len(allrows)==45 and {(x['question_id'],x['arm']) for x in loss}=={('q009','B'),('q009','C'),('q176','B')}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out={'source_artifact_sha256':{x.name:sha(x) for x in [P/'EXECUTION_LEDGER.json',P/'OFFLINE_EVALUATION_RESULTS.json',P/'FROZEN_REQUESTS.jsonl.gz']},'scope':'45 saved completed responses, consumed prefixes only; scores diagnostic, not runtime selection','selection_loss_cases':loss,'all_observations':allrows,'paid_calls':0,'additional_inference':0}
(O/'FACTORIAL_CANDIDATE_INVENTORY.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print('verified',len(allrows),'loss cases',len(loss))
