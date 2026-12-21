"""Prepare an exposed-cohort matched screen; never sends requests."""
import csv,gzip,json,sys
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT))
from wattbot.generation.native_answer import _load_model_pricing, conservative_reservation_usd
R=ROOT/'outputs/research'; OUT=R/'post_oracle_placement_20261127'
def main():
    audit=json.loads((OUT/'audit.json').read_text())
    if audit['failures'] or any(v['built']!=60 for v in audit['arms'].values()): raise ValueError('Offline assembly incomplete')
    candidates=[json.loads(x) for x in gzip.open(OUT/'candidate_requests.jsonl.gz','rt')]
    # Selection is exposed development data; controls must be correct AND have a changed body.
    qids=['q004','q029','q176','q189','q252','q061','q150','q190','q221','q471']
    by={(r['question_id'],r['arm']):r for r in candidates}
    seen={}
    for p in R.rglob('*.jsonl'):
        try:
            with p.open(encoding='utf8') as f:
                for line in f:
                    if '"request_sha256"' in line and '"raw_content"' in line:
                        x=json.loads(line);seen.setdefault(x['request_sha256'],str(p.relative_to(ROOT)))
        except (ValueError,UnicodeError,OSError): pass
    rows=[]; pending={}
    for q in qids:
        for arm in ['placement','child_plus_placement']:
            r=by[q,arm]
            if not r['changed_vs_backbone']: continue
            sha=r['request_sha256']; cached=seen.get(sha)
            row={k:r[k] for k in ['question_id','arm','backbone_sha256','source_sha256','request_sha256','source_changed_vs_backbone','backbone_success','wire_bytes','reservation_usd']}
            row['existing_response_store']=cached
            rows.append(row)
            if not cached: pending[sha]=row
    # Ensure the chosen controls are successful and changed for each arm.
    controls=['q061','q150','q190','q221','q471']
    assert all(any(r['question_id']==q and r['arm']==arm and r['backbone_success'] for r in rows) for q in controls for arm in ['placement','child_plus_placement'])
    total=sum(Decimal(x['reservation_usd']) for x in pending.values())
    result={'status':'PREPARED_NOT_AUTHORIZED','paid_calls':0,'cohort_basis':'exposed 60q development only; selected failures and changed successful controls','question_ids':qids,'successful_controls':controls,'baseline':'PRV + R_v2_tbl recorded exact-SHA responses; no repeat baseline calls','rows':rows,'unique_fresh_requests':len(pending),'conservative_sum_usd':str(total),'reservation_assumptions':'locked local provider configuration, serialized bytes plus 8192 token overhead; excludes retries and price changes','budget_gate':'No calls authorized. Verify current price, context limit, cache validity, and approve cap and retry policy before dispatch.','q004':'mandatory guard; no waiver','zero_touch_exposure':False}
    (OUT/'matched_screening_manifest.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'rows':len(rows),'fresh':len(pending),'reservation':str(total)},indent=2))
if __name__=='__main__':main()
