"""Builds + strictly validates original C for every question whose scores are complete, finds exact historical replays,
and writes the updated 26-question screening plan. Offline; no paid calls. Safe to re-run."""
import subprocess,sys,json,re,decimal
from pathlib import Path
O=Path(__file__).resolve().parent; WB=O.parents[2]
subprocess.run([str(WB/'.venv/bin/python'),str(O/'inventory_completed.py')],check=True,cwd=WB,stdout=subprocess.DEVNULL)
src=(O.parent/'original_c_multiview_derivation_20261130/wp1/replay_inventory.py').read_text()
src=src.replace('parents[4]','parents[3]').replace('ORIGINAL_C_59_INVENTORY.json','ORIGINAL_C_59_INVENTORY_COMPLETED.json').replace('EXACT_HISTORICAL_REPLAY_INVENTORY.json','EXACT_HISTORICAL_REPLAY_INVENTORY_COMPLETED.json')
(O/'replay_inventory_completed.py').write_text(src)
subprocess.run([str(WB/'.venv/bin/python'),str(O/'replay_inventory_completed.py')],check=True,cwd=WB,stdout=subprocess.DEVNULL)
inv=json.load(open(O/'ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
rep=json.load(open(O/'EXACT_HISTORICAL_REPLAY_INVENTORY_COMPLETED.json'))
cohort=json.load(open(O.parent/'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'))['selected_ids']
D=decimal.Decimal; prior=D('0.345948620'); res=D('0.041844736'); mean=D('0.0009600747179487179')
rows=[]
for k,q in enumerate(sorted(cohort)):
    r=inv[q]; st=r['status']; valid=st in('valid_changed','valid_unchanged')
    rows.append({'question_id':q,'status':st,'valid_C':valid,'fail_closed':st=='invalid_fail_closed','failure':r.get('failure'),'missing_scores':r.get('n_qwen_scores_missing'),
      'C_canonical_sha256':r.get('C_canonical_sha256'),'C_wire_sha256':r.get('C_wire_sha256'),'actual_promoted':r.get('actual_promoted'),
      'max_forward_blocks':r.get('max_forward_blocks'),'exact_historical_C_stream':r.get('available_C_stream') is not None,
      'exact_request_matches_in_archives':len(rep['request_matches'].get(q,[])),'S1_order':'AC' if k%2==0 else 'CA','S1_chronological_index':k+1,
      'guard':[g for g,qs in (('q004_q025_explicit',('q004','q025')),('NA',('q061','q112'))) if q in qs]})
nv=sum(x['valid_C'] for x in rows); calls=2*nv
def c(n): return {'calls':n,'expected_actual_usd':str(n*mean),'first_call_min_cumulative_cap':str(prior+res),'expected_last_reservation_peak':str(prior+(n-1)*mean+res),'worst_case_all_at_reservation_cap':str(prior+n*res)}
plan={'cohort':'frozen 26 (unchanged)','valid_original_C':nv,'fail_closed':[x['question_id'] for x in rows if x['fail_closed']],
 'unresolved':[x['question_id'] for x in rows if not x['valid_C'] and not x['fail_closed']],'S1_new_paid_calls_required':calls,'S1_cost':c(calls) if calls else None,
 'reservation_per_call':str(res),'committed_usd_including_q057_once':str(prior),'dispatched':False,'per_question':rows,
 'S1_design':'one fresh interleaved A/C pair per valid question, AC/CA rotated by sorted index; historical responses stay labelled historical; exploratory, not matched multi-sample confirmation'}
(O/'SCREENING_PLAN_UPDATED.json').write_text(json.dumps(plan,indent=1))
md=f"# Updated 26-question original-C screening plan (not dispatched)\n\nValid original C: **{nv}/26**; fail-closed: {plan['fail_closed']}; unresolved: {plan['unresolved']}.\nS1 needs **{calls}** new paid calls; expected actual ${calls*mean:.6f} (historical mean); first call needs cumulative cap ${prior+res}; worst-case-at-reservation ceiling ${prior+calls*res}.\nGuards: q004/q025 {[ (x['question_id'],x['status']) for x in rows if x['question_id'] in ('q004','q025')]}; NA {[ (x['question_id'],x['status']) for x in rows if x['question_id'] in ('q061','q112')]}.\n"
(O/'SCREENING_PLAN_UPDATED.md').write_text(md); print(md)
