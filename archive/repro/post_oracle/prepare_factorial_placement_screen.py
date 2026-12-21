"""Offline factorial screening preparation. No API dispatch or evaluation."""
from __future__ import annotations
import csv,gzip,hashlib,json,sys
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.common import digest
from wattbot.evidence.post_packer.table_descent import _apply_rv2_over_base
from wattbot.evidence.post_packer.prompt_placement import relocate_post_cue_evidence, CUE
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd
R=ROOT/'outputs/research';OUT=R/'post_oracle_placement_20261127'; PREP=R/'post_oracle_rv2_s_20261127/rv2_tbl_60q_prep'
def gz(p):
    with gzip.open(p,'rt',encoding='utf8') as f:return [json.loads(l) for l in f]
def sha_wire(r):return hashlib.sha256(json.dumps(r,ensure_ascii=False).encode('utf8')).hexdigest()
def main():
    reuse={r['question_id']:r for r in csv.DictReader((PREP/'RV2_TBL_60Q_REUSE_MAP.csv').open())}
    freeze=json.loads((OUT/'provisional_backbone_freeze.json').read_text())
    paired={r['question_id']:r for r in csv.DictReader((PREP/'RV2_TBL_60Q_PAIRED.csv').open())}
    saved=gz(OUT/'candidate_requests.jsonl.gz'); old={(r['question_id'],r['arm']):r for r in saved}
    stores={}
    for p in R.rglob('*.jsonl'):
        try:
            with p.open(encoding='utf8') as f:
                for line in f:
                    if '"request_sha256"' in line and '"raw_content"' in line:
                        rec=json.loads(line);stores.setdefault(rec['request_sha256'],[]).append((str(p.relative_to(ROOT)),rec))
        except (OSError,ValueError,UnicodeError):continue
    identity=[]
    for q,sha in sorted(freeze['question_request_sha256'].items()):
        candidates=stores.get(sha,[]); expected='outputs/research/'+paired[q]['tbl_store']
        at_expected=[r for p,r in candidates if p==expected and r.get('question_id')==q]
        assert at_expected,(q,sha,expected)
        assert sha.startswith(reuse[q]['tbl_sha'])
        assert old[q,'placement']['backbone_sha256']==sha
        identity.append({'question_id':q,'full_backbone_sha256':sha,'response_store':expected,'full_response_sha256':at_expected[0]['request_sha256'],'recorded_prefix':reuse[q]['tbl_sha']})
    # Original O0 determines the O2 branch, not the transformed O2 prompt.
    oracle={(r['question_id'],r['condition']):r for r in gz(R/'post_stage18_b5_rafr_20261127/built_oracle_diagnostic_requests.jsonl.gz')}
    oracle_audit=[]
    for (q,cond),o2 in sorted(oracle.items()):
        if cond!='O2':continue
        o0=oracle[q,'O0_fresh'];b=o0['final_request'];t=o2['final_request'];bm=b['messages'][1]['content'];tm=t['messages'][1]['content'];first=bm.find('[ref_id=');last=bm.rfind('\n\nQuestion:')
        assert last < first and tm.endswith('\n\n'+bm) and digest(b)==o0['request_sha256'] and digest(t)==o2['request_sha256']
        prefix=tm[:-(len(bm)+2)]; assert prefix.startswith('[ref_id=')
        oracle_audit.append({'question_id':q,'O0_sha256':digest(b),'O2_sha256':digest(t),'original_first_ref_offset':first,'original_question_offset':last,'branch':'prepend verified block + complete original prompt','original_prompt_exact_suffix':True,'postcue_original_suffix_preserved':bool(bm.split(CUE)[-1].strip())})
    assert len(oracle_audit)==8
    a0={}
    for p in [R/'stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz',R/'stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
        for r in gz(p):
            if r['arm']=='B5':a0[r['question_id']]=r
    pb={r['question_id']:r['final_request'] for r in gz(R/'post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz') if r['arm']=='P'}
    vis={r['question_id']:r for r in json.loads((R/'post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json').read_text())}
    train={r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
    qids=['q004','q029','q176','q189','q252','q061','q190','q221','q471','q008','q097']
    textcontrols=['q061','q190','q221','q471']; visualcontrols=['q008','q097']
    pricing=_load_model_pricing('deepseek/deepseek-v4.1-flash-1017'); rows=[]; requests={}
    for q in qids:
        g=train[q]; common=dict(qid=q,question=g['question'],answer_unit=g.get('answer_unit') or 'is_blank',visible_node_ids=a0[q].get('node_ids') or [],v1_rec=vis.get(q),enable_tbl=True)
        base,_=_apply_rv2_over_base(pb.get(q,a0[q]['final_request']),enable_chd=False,**common)
        child,_=_apply_rv2_over_base(pb.get(q,a0[q]['final_request']),enable_chd=True,**common)
        placement=relocate_post_cue_evidence(base); combined=relocate_post_cue_evidence(child)
        assert digest(base)==freeze['question_request_sha256'][q]
        assert digest(child)==old[q,'child_plus_placement']['source_sha256']
        assert digest(placement)==old[q,'placement']['request_sha256'] and digest(combined)==old[q,'child_plus_placement']['request_sha256']
        baseline_record=next(rec for p,rec in stores[digest(base)] if p=='outputs/research/'+paired[q]['tbl_store'] and rec.get('question_id')==q)
        bt=baseline_record.get('prompt_tokens');ct=baseline_record.get('completion_tokens'); assert isinstance(bt,int) and isinstance(ct,int),(q,bt,ct)
        role='successful_visual_control' if q in visualcontrols else 'successful_text_control' if q in textcontrols else 'target_guard'
        if q in textcontrols+visualcontrols:
            assert paired[q]['tbl_val']=='True' and digest(base)!=digest(placement) and digest(base)!=digest(child) and digest(child)!=digest(combined) and digest(placement)!=digest(combined),q
            assert ('source_type=raster_figure' in base['messages'][1]['content']) == (q in visualcontrols),q
        arms={'B':base,'P':placement,'C':child,'CP':combined}
        for arm,req in arms.items():
            h=digest(req); wire=len(json.dumps(req,ensure_ascii=False).encode('utf8')); cap=conservative_reservation_usd(wire,8192,pricing)
            # Predict input token use from this question's observed baseline; assume same completion usage.
            estimated=(Decimal(bt)*Decimal(wire)/Decimal(len(json.dumps(base,ensure_ascii=False).encode('utf8')))*pricing['prompt_per_token']+Decimal(ct)*pricing['completion_per_token']).quantize(Decimal('0.000000001'))
            entries=stores.get(h,[]); entries=[(p,r) for p,r in entries if r.get('question_id')==q]
            r={'question_id':q,'role':role,'arm':arm,'canonical_sha256':h,'wire_sha256':sha_wire(req),'wire_bytes':wire,'response_store':entries[0][0] if entries else None,'reservation_usd':str(cap),'estimated_actual_usd':str(estimated),'estimate_basis':{'baseline_prompt_tokens':bt,'baseline_completion_tokens':ct},'changed_vs_B':h!=digest(base)}
            rows.append(r); requests.setdefault(h,{'request':req,'rows':[]});requests[h]['rows'].append([q,arm])
    fresh={h:r for h,r in requests.items() if not any(x['canonical_sha256']==h and x['response_store'] for x in rows)}
    # Order is deterministic; no retry, each request settles before the next.
    sequence=[]
    for h in fresh:
        row=next(r for r in rows if r['canonical_sha256']==h);sequence.append(row)
    running=Decimal(0);peak=Decimal(0)
    for row in sequence:
        peak=max(peak,running+Decimal(row['reservation_usd']));running+=Decimal(row['estimated_actual_usd'])
    total=sum((Decimal(r['reservation_usd']) for r in sequence),Decimal(0))
    manifest={'status':'PREPARED_NOT_AUTHORIZED','paid_calls':0,'zero_touch_exposure':False,'backbone':'PRV + R_v2_tbl; historical exact-SHA responses','design':{'B':'no child, original placement','P':'no child, corrected placement','C':'child descent, original placement','CP':'child descent, corrected placement','comparisons':{'placement_without_child':'P-B','placement_with_child':'CP-C','child_without_placement':'C-B','child_with_placement':'CP-P'},'interpretation':'all paired contrasts; interaction CP-C-P+B; identical bodies share one response and give no independent evidence','qids':qids,'text_controls':textcontrols,'visual_controls':visualcontrols,'control_requirements':'successful frozen answer and each factorial edge has genuinely different request SHA'},'full_backbone_identity_audit':identity,'oracle_o2_audit':oracle_audit,'requests':rows,'fresh_sequence':sequence,'budget':{'fresh_unique_requests':len(sequence),'total_conservative_reservations_usd':str(total),'estimated_actual_usd':str(running),'estimated_sequential_peak_usd':str(peak),'sequential_peak_definition':'maximum previous estimated settled costs plus current conservative reservation in listed dispatch order','worst_case_sequential_total_usd':str(total),'estimate_method':'no-cache local snapshot pricing; per-question historical backbone prompt tokens scaled by serialized byte ratio; completion tokens equal historical same-question response; not a bound','reservation_method':'existing wire_bytes/2.8 + 2048 input tokens, 8192 output tokens; not a provider guarantee','pricing_snapshot':{k:str(v) for k,v in pricing.items() if k in ('prompt_per_token','completion_per_token','context_length','max_completion_tokens')},'retries':0,'concurrency':1,'cache_assumption':'exact SHA reuse only; no provider prompt-cache discount','conditions':'verify provider pricing, context limit, eligibility, reservation assumptions; separate spend authorization required'},'q004':'mandatory; no waiver','holds':['S','B operand organization','numerical canonicalization'],'stage19':False}
    (OUT/'factorial_screening_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
    with gzip.open(OUT/'factorial_requests.jsonl.gz','wt',encoding='utf8') as f:
        for h,x in requests.items():f.write(json.dumps({'canonical_sha256':h,**x},ensure_ascii=False)+'\n')
    print(json.dumps({'identity_verified':len(identity),'oracle':len(oracle_audit),'budget':manifest['budget']},indent=2))
if __name__=='__main__':main()
