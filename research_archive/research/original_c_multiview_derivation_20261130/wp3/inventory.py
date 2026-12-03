"""Build candidate-group inventory without importing gold or scorer."""
import collections,gzip,hashlib,json,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[4];O=Path(__file__).parent;sys.path[:0]=[str(R),str(O)];from policy import DEC,evidence,groups,replay
from repro.stage15.stage15_runner import parse_native_answer
p=R/'outputs/research';assert hashlib.sha256((O/'FROZEN_EQUIVALENCE.md').read_bytes()).hexdigest()=='866672a1b951895fba37c1eba511543da821801f6e4dc777d4effa81de7d05bf'
pools=[]; old=json.load(open(p/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'));assert len(old['questions'])==59
for q in old['questions']:
 assert q['question_id']!='q057' and len(q['samples'])==5;pools.append({'pool':'cp59/'+q['question_id'],'question_id':q['question_id'],'samples':[{'parsed':s['parsed'],'parse_ok':s['parse_ok']} for s in q['samples']],'source':'STABILITY_59_F1_RESULTS.json'})
factor={(r['question_id'],r['arm']):r for r in map(json.loads,gzip.open(p/'qwen_three_arm_staged_20261129/FROZEN_REQUESTS.jsonl.gz','rt'))}; led=json.load(open(p/'qwen_three_arm_staged_20261129/EXECUTION_LEDGER.json'));scored=json.load(open(p/'qwen_three_arm_staged_20261129/OFFLINE_EVALUATION_RESULTS.json'))
for q in ['q009','q025','q052','q176']:
 for arm in ['A','C']:
  r=factor[q,arm];m=r['request']['messages'][1]['content'];question=m.split('Question: ',1)[1].split('\n\nContext:',1)[0];unit=json.loads(m.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']; es=[e for e in led['entries'] if e['question_id']==q and e['arm']==arm]; os=scored['questions'][q][arm]['observations'];assert len(es)==len(os) and all(e['status']=='completed' and e['canonical_sha256']==r['canonical_sha256'] and e['wire_sha256']==r['wire_sha256'] for e in es);ss=[]
  for e,v in zip(es,os):
   p0=parse_native_answer(e['response']['choices'][0]['message']['content'],question,unit,deterministic_v2=True);assert p0['answer_value']==v['answer'];p0['ref_id']=v['refs'];ss.append({'parsed':p0,'parse_ok':v['parse_ok']})
  pools.append({'pool':'factorial/'+q+'/'+arm,'question_id':q,'samples':ss,'source':'qwen_three_arm_staged_20261129/EXECUTION_LEDGER.json','canonical_sha256':r['canonical_sha256']})
q='q009'; L=json.load(open(p/'qwen_c_targeted_regression_20261130/EXECUTION_LEDGER.json'));rr=json.load(open(p/'qwen_c_targeted_regression_20261130/DIAGNOSTIC_RESULTS.json'))['responses'];ss=[]
for e,v in zip(L['entries'],rr):
 c=json.loads(e['response']['choices'][0]['message']['content']);ss.append({'parsed':{'answer_value':v['answer'],'answer':c['answer'],'answer_unit':'household-years','explanation':c['explanation'],'ref_id':v['citations']},'parse_ok':True})
pools.append({'pool':'q009-C-plus-denominator','question_id':'q009','samples':ss,'source':'qwen_c_targeted_regression_20261130/EXECUTION_LEDGER.json','canonical_sha256':L['entries'][0]['canonical_sha256']})
# Matched salience q004 controls use their own separately collected request streams.
z=json.load(open(p/'level1_evidence_ranking_20261128/MATCHED_RESULTS_SCORED.json'))['questions']['q004']['arms'];
for arm in ['A','B']:
 ss=[]
 for r in z[arm]:ss.append({'parsed':{'answer_value':str(r['answer_value']),'answer':r['answer'],'answer_unit':'multiplier','explanation':r['explanation'],'ref_id':r['refs']},'parse_ok':r['parse_ok']})
 pools.append({'pool':'salience/q004/'+arm,'question_id':'q004','samples':ss,'source':'level1_evidence_ranking_20261128/MATCHED_RESULTS_SCORED.json'})
results=[];stats=collections.Counter()
for p0 in pools:
 ss=p0['samples'];a=replay(ss,False);b=replay(ss,True);stats['pools']+=1;stats['samples']+=len(ss);stats['visible_explanation']+=sum(bool(s['parsed'].get('explanation')) and s['parsed']['explanation'] not in ['No explanation provided.','is_blank'] for s in ss);stats['numeric_samples']+=sum(bool(DEC.fullmatch(str(s['parsed']['answer_value']))) for s in ss);stats['provenance_ready_numeric_samples']+=sum(evidence(s) is not None for s in ss)
 vals=[str(s['parsed']['answer_value']) for s in ss if DEC.fullmatch(str(s['parsed']['answer_value']))]
 if len(set(vals))>1:stats['numeric_fragmented_pools']+=1
 allg=groups(ss,True);exg=groups(ss,False);merge=[g for g in allg if len({ss[i]['parsed']['answer_value'] for i in g})>1]
 if merge:stats['pools_with_e0_merges']+=1;stats['e0_merge_clusters']+=len(merge)
 if (a['complete'],a['used'],a['selected_index'])!=(b['complete'],b['used'],b['selected_index']):stats['replay_changed']+=1
 details=[]
 for s in ss:
  p=s['parsed'];details.append({'answer_value':p['answer_value'],'answer_unit':p.get('answer_unit'),'answer':p.get('answer'),'explanation':p.get('explanation'),'citation':p.get('ref_id'),'parse_ok':s['parse_ok'],'numeric_decimal':bool(DEC.fullmatch(str(p['answer_value']))),'e0_evidence_complete':evidence(s) is not None,'explicit_formula_visible':bool(re.search(r'(?i)\bdivid(?:e|ed|ing)\b|\bmultipli(?:ed|cation|es)\b|[÷×=]',p.get('explanation') or ''))})
 results.append({**{k:v for k,v in p0.items() if k!='samples'},'candidate_derivation_fields':details,'exact_groups_all_available':exg,'equivalence_groups_all_available':allg,'additional_merges':merge,'exact_replay':a,'da_replay':b,'ambiguity':'For differing values, no authenticated shared scope, common operands and explicit rounding automatically inferred.'})
out={'predicate_sha256':hashlib.sha256((O/'FROZEN_EQUIVALENCE.md').read_bytes()).hexdigest(),'policy_source_sha256':hashlib.sha256((O/'policy.py').read_bytes()).hexdigest(),'counts':stats,'pools':results,'paid_calls':0,'inference_calls':0}
(O/'EQUIVALENCE_INVENTORY.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print(json.dumps(stats,indent=2))
