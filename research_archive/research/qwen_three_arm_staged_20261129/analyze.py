"""Gold-assisted offline scoring after collection. No network or inference."""
import json,re,sys,collections
from pathlib import Path
P=Path(__file__).parent;R=P.parents[2];sys.path[:0]=[str(R),str(P)]
import Score as sc
import run_experiment as run
from repro.stage15.stage15_runner import parse_native_answer,ModelResponseError
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations

def main():
 m,reqs=run.frozen();st=run.state();entries=st['entries'];gold=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index();rows={};n1=sum(e['stage']==1 and e['status']=='completed' for e in entries);complete1=n1==len(m['stage1_schedule']) and all(e['status']=='completed' for e in entries)
 for e in entries:
  if e['status']!='completed':continue
  q=e['question_id'];arm=e['arm'];g=gold[q];body=reqs[q,arm]['request'];msg=body['messages'][1]['content'];content=(((e['response'].get('choices') or [{}])[0].get('message') or {}).get('content') or '');visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',msg))
  try:p=parse_native_answer(content,g['question'],g['answer_unit'],deterministic_v2=True);ok=True
  except (ModelResponseError,ValueError,KeyError):p={'answer':'is_blank','answer_value':'is_blank','answer_unit':g['answer_unit'],'ref_id':'is_blank','ref_url':'is_blank','supporting_materials':'is_blank','explanation':'parse failure'};ok=False
  p,_=validate_and_ground_citations(p,visible_refs=visible,metadata_index=meta);assert p['answer_value']==e['answer_value'];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);row={'replicate':e['replicate'],'answer':p['answer_value'],'refs':p['ref_id'],'correct':bool(bits['val']),'answerability':float(bits['na']),'false_abstention':sc.is_blank(p['answer_value']) and not sc.is_blank(g['answer_value']),'precision':pr,'recall':rc,'f1':f,'official':.75*bits['val']+.2*f+.05*bits['na'],'parse_ok':ok};rows.setdefault(q,{}).setdefault(arm,[]).append(row)
 output={'stage1_complete':complete1,'physical_calls':len(entries),'incomplete':'No acceptance gates assessed unless complete matched stage','questions':{},'comparisons':{}}
 def avg(xs,k):return sum(x[k] for x in xs)/len(xs)
 for q in m['cohort']:
  output['questions'][q]={}
  for arm in 'ABC':
   xs=rows.get(q,{}).get(arm,[]);d=run.decision([x['answer'] for x in xs]);native=xs[:3];z={'observations':xs,'e5_decision':d}
   if len(native)==3:
    z['native']={k:avg(native,k) for k in ['official','correct','precision','recall','f1','answerability','false_abstention']};z['native']['exact_consistency']=max(collections.Counter(x['answer'] for x in native).values())/3;z['native']['oracle']=max(x['official'] for x in native);z['native']['oracle_correct']=any(x['correct'] for x in native)
   if d['complete']:
    selected=xs[d['selected_index']];available=xs[:d['used']];z['e5']={'selected':selected,'oracle_prefix':max(x['official'] for x in available),'oracle_correct_prefix':any(x['correct'] for x in available),'selection_loss':max(x['official'] for x in available)-selected['official']}
   output['questions'][q][arm]=z
 for left,right in [('B','A'),('C','B'),('C','A')]:
  comp={};qs=output['questions'];pairs=[]
  if complete1:
   for q in m['cohort']:
    a=qs[q][left]['native'];b=qs[q][right]['native'];l=qs[q][left]['observations'][:3];r=qs[q][right]['observations'][:3];pairs.append({'question_id':q,'native_delta':a['official']-b['official'],'accuracy_delta':a['correct']-b['correct'],'f1_delta':a['f1']-b['f1'],'positive_flips':sum(x['correct'] and not y['correct'] for x,y in zip(l,r)),'negative_flips':sum(y['correct'] and not x['correct'] for x,y in zip(l,r)),'false_abstention_delta':sum(x['false_abstention'] for x in l)-sum(y['false_abstention'] for y in r),'candidate_oracle_delta':a['oracle']-b['oracle']})
   comp['per_question']=pairs;comp['mean_native_official_delta']=sum(x['native_delta'] for x in pairs)/len(pairs);comp['mean_citation_f1_delta']=sum(x['f1_delta'] for x in pairs)/len(pairs);comp['mean_native_accuracy_delta']=sum(x['accuracy_delta'] for x in pairs)/len(pairs);comp['false_abstention_delta']=sum(x['false_abstention_delta'] for x in pairs);comp['positive_flips']=sum(x['positive_flips'] for x in pairs);comp['negative_flips']=sum(x['negative_flips'] for x in pairs);comp['positive_net_flip_questions']=sum(x['positive_flips']>x['negative_flips'] for x in pairs);control=next(x for x in pairs if x['question_id']=='q025');comp['necessary_native_gates']={'score_positive':comp['mean_native_official_delta']>0,'net_positive_flips_two_questions':comp['positive_net_flip_questions']>=2,'control_score_and_flips':control['native_delta']>=-.05 and control['negative_flips']<2,'false_abstentions_not_increased':comp['false_abstention_delta']<=0,'citation_f1_drop_at_most_0_05':comp['mean_citation_f1_delta']>=-.05}
   if all('e5' in qs[q][a] for q in m['cohort'] for a in (left,right)):
    comp['mean_e5_official_delta']=sum(qs[q][left]['e5']['selected']['official']-qs[q][right]['e5']['selected']['official'] for q in m['cohort'])/len(m['cohort']);comp['aggregation_interaction']=comp['mean_e5_official_delta']-comp['mean_native_official_delta']
  output['comparisons'][left+'-minus-'+right]=comp
 (P/'OFFLINE_EVALUATION_RESULTS.json').write_text(json.dumps(output,indent=2)+'\n');print('stage1_complete',complete1,'completed_calls',n1)
if __name__=='__main__':main()
