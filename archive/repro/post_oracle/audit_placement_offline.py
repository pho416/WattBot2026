"""Reconstruct frozen 60q backbone and prepare placement experiments; no dispatch."""
import csv, gzip, json, sys, re, hashlib
from pathlib import Path
from decimal import Decimal
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.evidence.post_packer.table_descent import _apply_rv2_over_base, _has_req
from wattbot.evidence.post_packer.prompt_placement import relocate_post_cue_evidence, CUE
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd
from wattbot.common import digest
R = ROOT / 'outputs/research'
OUT = R / 'post_oracle_placement_20261127'

def readgz(p):
    with gzip.open(p, 'rt', encoding='utf8') as f:
        return [json.loads(x) for x in f]

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    prep = R/'post_oracle_rv2_s_20261127/rv2_tbl_60q_prep'
    paired = {r['question_id']:r for r in csv.DictReader((prep/'RV2_TBL_60Q_PAIRED.csv').open())}
    reuse = {r['question_id']:r for r in csv.DictReader((prep/'RV2_TBL_60Q_REUSE_MAP.csv').open())}
    train = {r['id']:r for r in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
    a0 = {}
    for p in [R/'stage18_closure_20261127/built_requests_60q_A_vs_B5.jsonl.gz', R/'stage18_rafr_reconciliation_20261127/built_prod_rafr_triggered.jsonl.gz']:
        for r in readgz(p):
            if r['arm']=='B5': a0[r['question_id']]=r
    pb = {r['question_id']:r['final_request'] for r in readgz(R/'post_oracle_dev_20261127/built_targeted_PR_requests.jsonl.gz') if r['arm']=='P'}
    visual = {r['question_id']:r for r in json.loads((R/'post_oracle_dev_20261127/v1_visual_receipts/v1_eval_outputs.json').read_text())}
    prv = {r['question_id']:r['final_request'] for r in readgz(R/'post_oracle_prv_20261127/built_60q_PRV_requests.jsonl.gz')}
    assert len(prv)==60 and set(prv)==set(paired)
    pricing = _load_model_pricing('deepseek/deepseek-v4.1-flash-1017')
    records=[]; failures=[]
    for q in sorted(prv):
        g=train[q]; base=pb.get(q,a0[q]['final_request'])
        def build(chd):
            return _apply_rv2_over_base(base,qid=q,question=g['question'],answer_unit=g.get('answer_unit') or 'is_blank',visible_node_ids=a0[q].get('node_ids') or [],v1_rec=visual.get(q),enable_tbl=True,enable_chd=chd)
        backbone,_=build(False); chd,rc=build(True)
        assert digest(backbone).startswith(reuse[q]['tbl_sha']) and digest(prv[q]).startswith(reuse[q]['prv_sha']), q
        for arm,source in [('placement',backbone),('child_plus_placement',chd)]:
            try: candidate=relocate_post_cue_evidence(source)
            except ValueError as e:
                failures.append({'qid':q,'arm':arm,'error':str(e)}); continue
            sm=source['messages'][1]['content']; cm=candidate['messages'][1]['content']
            head,tail=sm.split(CUE)
            assert cm == (head+tail+'\n\n'+CUE if tail.strip() else sm)
            assert candidate['messages'][:1]==source['messages'][:1] and candidate['messages'][2:]==source['messages'][2:]
            assert {k:v for k,v in candidate.items() if k!='messages'}=={k:v for k,v in source.items() if k!='messages'}
            size=len(json.dumps(candidate,ensure_ascii=False).encode('utf8'))
            assert size<=256000
            records.append({'question_id':q,'arm':arm,'backbone_sha256':digest(backbone),'source_sha256':digest(source),'request_sha256':digest(candidate),'changed_vs_backbone':digest(candidate)!=digest(backbone),'source_changed_vs_backbone':digest(source)!=digest(backbone),'backbone_success':paired[q]['tbl_val']=='True','backbone_score':paired[q]['tbl_score'],'wire_bytes':size,'reservation_usd':str(conservative_reservation_usd(size,8192,pricing)),'q176_required_span':_has_req(q,cm) if q=='q176' else None,'selected_node_ids':rc.get('selected_node_ids',[]) if arm=='child_plus_placement' else [],'request':candidate})
    with gzip.open(OUT/'candidate_requests.jsonl.gz','wt',encoding='utf8') as f:
        for r in records: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    arms={}
    for arm in ['placement','child_plus_placement']:
        rs=[r for r in records if r['arm']==arm]
        changed=[r for r in rs if r['changed_vs_backbone']]
        arms[arm]={'built':len(rs),'changed':len(changed),'changed_successful_controls':[r['question_id'] for r in changed if r['backbone_success']],'changed_failures':[r['question_id'] for r in changed if not r['backbone_success']],'q176':[ {k:v for k,v in r.items() if k!='request'} for r in rs if r['question_id']=='q176']}
    # Oracle actual serialized positions, including inherited post-cue blocks.
    ora=readgz(R/'post_stage18_b5_rafr_20261127/built_oracle_diagnostic_requests.jsonl.gz')
    print('oracle sample keys', list(ora[0]))
    audit=[]
    for r in ora:
        req=r.get('final_request') or r.get('request')
        if not req: continue
        m=req['messages'][1]['content']; cue=m.find(CUE); question=m.rfind('\n\nQuestion:')
        audit.append({'question_id':r.get('question_id'),'arm':r.get('arm') or r.get('condition'),'question_marker':question,'cue':cue,'source_tags_before_question':len(re.findall(r'\[ref_id=',m[:question])) if question>=0 else None,'source_tags_after_cue':len(re.findall(r'\[ref_id=',m[cue+len(CUE):])) if cue>=0 else None})
    result={'status':'OFFLINE_ONLY_BUDGET_AUTHORIZATION_REQUIRED','paid_calls':0,'backbone_official':0.8934,'backbone_source_summary_sha256':hashlib.sha256((prep/'RV2_TBL_60Q_SUMMARY.json').read_bytes()).hexdigest(),'backbone_reconstruction':'60/60 matched recorded SHA prefixes','hold':['S','B','numerical canonicalization'],'q004':'not waived','arms':arms,'failures':failures,'oracle_serialized_audit':audit,'screening':'Pending cohort and exact response-cache audit; no dispatch authorized.'}
    (OUT/'audit.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(json.dumps({'arms':arms,'failures':failures,'oracle_records':len(audit)},indent=2))
if __name__=='__main__': main()
