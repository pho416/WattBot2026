"""Offline planning only; no transport imports and no inference."""
import collections,gzip,hashlib,json,sys
from pathlib import Path
from decimal import Decimal as D
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
from repro.m1_scn.replay_adaptive_e5 import _replay_policy
main=P/'hierarchical_group_promotion_20261130';reqs=list(map(json.loads,gzip.open(main/'ABC_REQUESTS.jsonl.gz','rt')));lines=json.load(open(main/'LINEAGE_AND_INTEGRITY.json'));assert len(reqs)==15;assert len({x['canonical_sha256'] for x in reqs})==15
for r in reqs:
 body=r['request'];wire=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==r['canonical_sha256'];_parse_main(body['messages'][1]['content']);assert len(wire)<256000
eligible=[x for x in lines if x.get('arms')];ineligible=[x for x in lines if not x.get('arms')];assert len(eligible)==7 and len(ineligible)==1 and ineligible[0]['question_id']=='q176'
lookup={x['canonical_sha256']:x for x in reqs};logical=[]
for x in eligible:
 for arm in 'ABC':
  p=x['arms'][arm];assert not p.get('fail_closed');h=p['canonical_sha256'];assert h in lookup;wire=json.dumps(lookup[h]['request'],ensure_ascii=False).encode();assert hashlib.sha256(wire).hexdigest()==p['wire_sha256'];logical.append({'question_id':x['question_id'],'seed_set':x['seed_set'],'arm':arm,'canonical_sha256':h,'wire_sha256':p['wire_sha256']})
assert len(logical)==21
qset=['q029','q004','q025','q052','q009'];stable=json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'));inv={x['question_id']:x for x in json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_EXACT_REUSE_INVENTORY.json'))['rows']};stable={x['question_id']:x for x in stable['questions'] if x['question_id'] in qset};reuse=[]
for q in qset:
 a=next(x for x in logical if x['question_id']==q and x['arm']=='A');assert inv[q]['request_sha256']==a['canonical_sha256'] and inv[q]['wire_sha256']==a['wire_sha256'];ss=stable[q]['samples'];assert len(ss)==5;rep=_replay_policy(ss,policy_name='exact_e5_early_stop_3votes');winner=next(i+1 for i,s in enumerate(ss) if s['parsed']['answer_value']==rep['answer'] and s['parsed']['ref_id']==rep['refs']);reuse.append({'question_id':q,'canonical_sha256':a['canonical_sha256'],'wire_sha256':a['wire_sha256'],'source':'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json','samples':[{'sample_index':i+1,'answer':s['parsed']['answer_value'],'refs':s['parsed']['ref_id'],'score':s['official_score'],'correct':s['correct'],'response_id':s['response_id'],'origin':s['origin']} for i,s in enumerate(ss)],'native_first_3':True,'e5_consumed':rep['samples_used'],'e5_selected_index':winner,'e5_score':rep['official_score'],'reuse_caveat':'historical non-interleaved; missing provider identity does not establish independence'})
uniqueB=[]
for q in qset:
 for x in logical:
  if x['question_id']==q and x['arm'] in ('B','C') and x['canonical_sha256'] not in [y['canonical_sha256'] for y in uniqueB] and x['canonical_sha256'] not in [y['canonical_sha256'] for y in reuse]:uniqueB.append(x)
assert len(uniqueB)==10
schedule=[]
for rep in (1,2,3):
 qs=qset if rep%2 else list(reversed(qset))
 for q in qs:
  pair=[x for x in uniqueB if x['question_id']==q];assert len(pair)==2
  pair=pair if rep%2 else list(reversed(pair))
  for x in pair:schedule.append(dict(x,replicate=rep,ordinal=len(schedule)))
assert len(schedule)==30 and all(sum(x['canonical_sha256']==y['canonical_sha256'] for x in schedule)==3 for y in uniqueB)
prior=D('.308194752');cap=D('.350');reserve=D('.041844736');mean=D('.001060792');plan={'cohort':qset,'ineligible':ineligible,'design':'5 questions, 7 fixed seed sets, 21 logical A/B/C instances, 15 distinct bodies; historical baseline reused','historical_reference':'CP stability pool exact ordered responses, not matched fresh control','logical_arm_instances':logical,'unique_request_counts':{'all':15,'existing_baseline':5,'new_distinct':10},'reuse':reuse,'fresh_intervention_rounds':schedule,'calls':{'intervention_samples':30,'per_unique_body':3,'existing_baseline_samples_total':25,'existing_baseline_native_first3':15,'optional_q029_previous_trial_completion':2},'budget':{'prior_committed_including_q057':str(prior),'q057_included_once':'.008842312','hard_cap':str(cap),'remaining':str(cap-prior),'reservation_per_call':str(reserve),'increment_to_allow_one_reservation':str(max(D(0),prior+reserve-cap)),'expected_incremental_30':str(mean*30),'expected_peak_before_30th_reservation':str(prior+29*mean+reserve),'expected_cap_increase_for_30th_reservation':str(max(D(0),prior+29*mean+reserve-cap)),'worst_case_30_if_every_call_hits_ceiling':str(prior+30*reserve),'worst_case_cap_increase_for_30':str(prior+30*reserve-cap),'forecast_not_completion_guarantee':True,'no_cap_increase_authorized':True},'stage2_e5':'3 native outputs retained in order; E5 complete only at three identical parsed values, otherwise unfinished until separately authorized continuation (up to two extra per distinct stream); not in 30 calls','q029_partial':'prior targeted 6 calls preserved separately, last two L/LW calls were not dispatched and are not included in 30-call main plan'}
(O/'BROAD_EVALUATION_PLAN.json').write_text(json.dumps(plan,indent=2)+'\n');print('logical',len(logical),'unique',len(reqs),'new calls',len(schedule),'missing baseline IDs',sum(s['response_id'] is None for x in reuse for s in x['samples']));print('budget',plan['budget'])
