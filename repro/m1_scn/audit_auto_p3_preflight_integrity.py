"""Read-only Automatic P3 pre-dispatch audit. Does not contact a provider."""
from __future__ import annotations
import gzip,hashlib,json,re,sys
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from repro.m1_scn.build_auto_p3_options import _group_calcs_by_operand_signature
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128'

def audit():
 options=json.loads((P/'AUTO_P3_OPTION_SETS.json').read_text())['option_sets'];proto=json.loads((P/'AUTO_P3_9Q_PILOT_PROTOCOL.json').read_text());rs=[json.loads(l) for l in gzip.open(P/'AUTO_P3_4Q_REQUESTS.jsonl.gz','rt')];stab={r['question_id']:r for r in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions']}
 assert len(rs)==8
 mismatch=[];blank=[]
 for r in rs:
  b=r['request'];w=json.dumps(b,ensure_ascii=False).encode();
  if digest(b)!=r['canonical_sha256'] or hashlib.sha256(w).hexdigest()!=r['wire_sha256']:mismatch.append([r['question_id'],r['ordering']])
  if re.search(r'Answer_unit:\s*\n',b['messages'][1]['content'][:500]):blank.append([r['question_id'],r['ordering']])
 invalid=[];merged=[]
 for q,s in options.items():
  for o in s['options']:
   m=o.get('candidate_mapping_offline_only',{});verification=o.get('provenance_verification',{});operands=o.get('operands',[])
   if m.get('action')=='apply_b2_candidate' and any(x.get('passage_verified') is False for x in operands):invalid.append({'qid':q,'option_id':o['option_id'],'verified':verification.get('verified_operands'),'total':verification.get('total_operands')})
   if o['origin']=='native_e5_and_b2_candidate' and m.get('action')=='apply_b2_candidate':
    baseline=stab[q]['ensemble']['answer'];mapped=m.get('mapped_answer_value')
    try:
     normalized=json.loads(baseline) if isinstance(baseline,str) else baseline
    except (TypeError,ValueError):normalized=baseline
    if normalized!=mapped:merged.append({'qid':q,'option_id':o['option_id'],'e5_answer':baseline,'mapped_b2_answer':mapped,'note':'different values; semantic/numerical equivalence not proven'})
 # Pair differs in value and expression yet has same original grouping signature.
 c1={'id':'a','input_operands':[{'source_id':'doc','scope':'same','unit':'kWh','qualifier':'same','value':1}], 'mathematical_expression':'1/2','assumptions':['A']}
 c2={'id':'b','input_operands':[{'source_id':'doc','scope':'same','unit':'kWh','qualifier':'same','value':2}], 'mathematical_expression':'2/3','assumptions':['B']}
 grouping_collides=len(_group_calcs_by_operand_signature([c1,c2]))==1
 seq=proto['prepared_auto_p3_4q_requests']['requests'];prior=Decimal('0.110991636');running=Decimal(0);peak=prior
 for r in seq:
  peak=max(peak,prior+running+Decimal(r['conservative_reservation_usd']));running+=Decimal(r['estimated_cost_plus_10pct_usd'])
 return {'status':'BLOCKED_NO_PAID_CALLS','request_hash_mismatches':mismatch,'answer_unit_blank':blank,'replacement_options_with_unauthenticated_operand':invalid,'e5_merged_with_different_candidate':merged,'synthetic_value_expression_assumption_collision':grouping_collides,'budget':{'prior_including_q057':str(prior),'eight_expected_plus_10pct':str(running),'estimated_sequential_peak':str(peak),'cap':'0.185','sum_all_conditional_reservations':str(sum(Decimal(r['conservative_reservation_usd']) for r in seq))},'semantic_support_verified':False,'paid_calls':0}
if __name__=='__main__':
 out=audit(); path=P/'AUTO_P3_PREDISPATCH_SAFETY_AUDIT.json';path.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
