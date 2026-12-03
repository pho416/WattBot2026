import ast,collections,json,sys
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R));P=R/'outputs/research';O=Path(__file__).resolve().parent
import Score as sc
I=json.loads((P/'layer2_baseline59_inventory_20261201/inventory.json').read_text());allrows={r['qid']:r for r in I['questions']};assert len(allrows)==59
screen=json.loads((P/'screen_b_citation_lock_20261201/SCREEN_B_13Q_RESULTS.json').read_text());saved={r['question_id']:r for r in screen['rows']};l=json.loads((O/'EXECUTION_LEDGER.json').read_text());Q=['q056','q134','q149','q221']; old=I['already_tested_baseline_e5'];assert len(old)==10 and len(set(old)|set(Q))==14

def removals_only(base,rec):
 refs=list(base['grounded_citations'])
 for op in rec.get('operations',[]):
  if op['operation']=='REMOVE' and op['source_id'] in refs:refs.remove(op['source_id'])
 if not refs:refs=list(base['grounded_citations'])
 gold=base['gold_citations'] if base['gold_citations'] else 'is_blank';f=sc.ref_prf(gold,refs)[2];return refs,base['score']['total']+.2*(f-base['score']['f1'])
rows=[]
for q in sorted(set(old)|set(Q)):
 b=allrows[q];assert b['triggered']; e=next((e for e in l['entries'] if e['question_id']==q),None)
 if q in old:
  r=saved[q];assert r['status']=='completed';rec=r['receipt'];before=r['before'];after=r['after'];proposed=r.get('parsed_proposal') or {'operations':[]};status='saved_Screen_B';usage=None;raw=r.get('raw_model_output');cost=None
 else:
  if not e or 'after' not in e:
   rows.append({'question_id':q,'status':'not_completed','bucket':b['bucket'],'baseline_score':b['score']['total'],'before_citations':b['grounded_citations'],'error':l.get('reason')});continue
  rec=e['receipt'];before=e['before'];after=e['after'];proposed=e['parsed_proposal'];status=rec['status'];usage=e['response']['usage'];raw=e['raw_verifier_response'];cost=e['cost']
 assert abs(before['official_score']-b['score']['total'])<1e-9
 p=proposed['operations'];rs,cf=removals_only(b,rec); actual=after['official_score'];base_score=before['official_score'];rem=cf-base_score;add=actual-cf
 refs_after=after['citations'] if 'citations' in after else after['grounded']['ref_id'];base_refs=set(b['grounded_citations']);gold=set(b['gold_citations']);normalized_after=ast.literal_eval(refs_after) if isinstance(refs_after,str) and refs_after.startswith('[') else refs_after;aset=set(normalized_after) if isinstance(normalized_after,list) else set();row={'question_id':q,'status':status,'bucket':b['bucket'],'before_citations':b['grounded_citations'],'after_citations':refs_after,'gold_citations':b['gold_citations'],'proposed_operations':p,'applied_operations':rec.get('operations',[]),'rejected_operations':rec.get('rejected_operations',[]),'baseline_score':base_score,'live_score':actual,'remove_only_score':cf,'remove_only_citations':rs,'delta_total':actual-base_score,'remove_effect':rem,'add_effect_after_removals':add,'false_pruned_gold':sorted((base_refs & gold)-aset),'false_added_non_gold':sorted(aset-gold-base_refs),'raw_verifier_response':raw,'receipt':rec,'usage':usage,'cost':cost};rows.append(row)
complete=all(r['status']!='not_completed' for r in rows);baseline=sum(r['score']['total'] for r in I['questions']);finished=[r for r in rows if r['status']!='not_completed'];delta=sum(r['delta_total'] for r in finished);delta_cf=sum(r['remove_effect'] for r in finished);wins=sum(r['delta_total']>1e-9 for r in finished);losses=sum(r['delta_total']< -1e-9 for r in finished);ties=59-wins-losses;cw=sum(r['remove_effect']>1e-9 for r in finished);cl=sum(r['remove_effect']< -1e-9 for r in finished);ct=59-cw-cl
spent=sum(Decimal(e['cost']) for e in l['entries'] if e['status']=='settled');shared=json.loads((P/'model_probe_shared_budget.json').read_text());committed=Decimal(shared['committed']);out={'status':l['status'],'reason':l.get('reason'),'complete_14_case':complete,'comparison_note':'saved Screen B used 8192 max_tokens; four new calls used 4096 as explicitly approved','baseline_mean':baseline/59,'live_mean':(baseline+delta)/59 if complete else None,'remove_only_mean':(baseline+delta_cf)/59 if complete else None,'known_raw_delta':delta,'known_remove_only_delta':delta_cf,'spend_usd':str(spent),'committed_usd':str(committed),'headroom_usd':str(Decimal('.750')-committed),'shared_budget_pending':shared.get('pending'),'rows':rows};(O/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
verdict='NO-GO: incomplete live comparison' if not complete else ('NO-GO: observed score regression in the new exact-match cases' if any(r['delta_total']< -1e-9 for r in rows if r['question_id'] in Q) else 'NO-GO for production promotion: four exact-match controls are too small to establish general semantic safety')
L=['# Baseline 59: four untested Layer 2 cases','',f'**{verdict}.** The saved Screen B requests used **8,192** max output tokens; the four new calls used the existing helper’s **4,096**, as explicitly approved after the mismatch was identified. The combined results are therefore a mixed-protocol observation, not exact runtime parity.','', '## Four new exact-match cases','','| QID | Status | Before citations | After citations | Proposed ADD / REMOVE | Applied ADD / REMOVE | Score delta | False prune / add | Prompt / completion | Cost |','|---|---|---|---|---|---|---:|---|---|---:|']
for r in rows:
 if r['question_id'] not in Q:continue
 if r['status']=='not_completed':L.append(f"| {r['question_id']} | not completed | `{r['before_citations']}` | — | — | — | — | — | — | — |");continue
 fmt=lambda ops:', '.join(o['operation']+':'+o['source_id'] for o in ops if o.get('operation') in ('ADD','REMOVE')) or '—';u=r['usage'];L.append(f"| {r['question_id']} | {r['status']} | `{r['before_citations']}` | `{r['after_citations']}` | {fmt(r['proposed_operations'])} | {fmt(r['applied_operations'])} | {r['delta_total']:+.6f} | `{r['false_pruned_gold']}` / `{r['false_added_non_gold']}` | {u['prompt_tokens']} / {u['completion_tokens']} | ${r['cost']} |")
L+=['','## Combined 14 triggered cases','','REMOVE effect is remove-only counterfactual minus baseline; ADD effect is observed live score minus that counterfactual. Interactions are assigned to ADD in this decomposition. The counterfactual applies the actually accepted REMOVE operations only, and if all originals would be removed, respects the lock’s nonempty constraint by falling back to the original citations.','', '| QID | Bucket | Baseline | Live | Remove-only | REMOVE points | ADD points | Status |','|---|---|---:|---:|---:|---:|---:|---|']
for r in rows:
 if r['status']=='not_completed':L.append(f"| {r['question_id']} | {r['bucket']} | {r['baseline_score']:.6f} | — | — | — | — | not completed |");continue
 L.append(f"| {r['question_id']} | {r['bucket']} | {r['baseline_score']:.6f} | {r['live_score']:.6f} | {r['remove_only_score']:.6f} | {r['remove_effect']:+.6f} | {r['add_effect_after_removals']:+.6f} | {r['status']} |")
L+=['','## 59-question scoreboard','']
if complete:
 L+=['| Policy | Mean score | Raw point delta | Wins / ties / losses |','|---|---:|---:|---|',f'| Baseline E5 | {baseline/59:.9f} | 0 | — |',f'| Baseline + observed Layer 2 | {(baseline+delta)/59:.9f} | {delta:+.9f} | {wins}/{ties}/{losses} |',f'| Baseline + REMOVE-only counterfactual | {(baseline+delta_cf)/59:.9f} | {delta_cf:+.9f} | {cw}/{ct}/{cl} |']
else:L += [f'Incomplete: baseline mean {baseline/59:.9f}; known completed-case observed delta {delta:+.9f}, remove-only delta {delta_cf:+.9f}. The full 59-case live/counterfactual scores cannot be asserted until all four complete.']
if complete:L += ['',f"REMOVE-only {'beats' if delta_cf>delta+1e-9 else 'trails' if delta_cf<delta-1e-9 else 'ties'} ADD+REMOVE on these 14 observations. This is an offline counterfactual rather than a live enforced REMOVE-only run; source attribution and model verdicts still need independent validation."]
L+=['',f"Live run status `{l['status']}`; settled spend **${spent}**; shared-ledger committed **${committed}**; remaining below $0.750 **${Decimal('.750')-committed}**; pending reservation `{shared.get('pending')}`. No other QIDs were called. The shared budget lock was held for the sequential run; the local guard checked incremental spend before each next call. Raw outputs, proposals, receipts, token usage and score calculations are in `results.json` and `EXECUTION_LEDGER.json`."]
(O/'REPORT.md').write_text('\n'.join(L)+'\n');print('complete',complete,'status',l['status'],'spent',spent,'committed',committed,'delta',delta,'cf',delta_cf)
