"""Freeze the Phase-2 cohort from IDs only (no gold, no question text). Deterministic: exposure tier, then sha256 key."""
import json,re,hashlib,csv,collections
from pathlib import Path
R=Path('outputs/research'); O=R/'phase2_live_eval_20261201'
ids=[r['id'] for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))]   # id column only
hold=json.load(open(R/'stage18_preflight/stage18_0_20261127/STAGE18_HOLDOUT_ACCOUNTING.json'))
zt=set(hold['strictest_all_time_repository_audit_of_41_remaining']['strict_zero_touch_remaining_ids'])
touched26=set(hold['strictest_all_time_repository_audit_of_41_remaining']['pre_stage13_touched_ids'])
g1,g2,g3=[set(hold['gate_cohorts_and_overlaps'][k]) for k in ('gate1_ids','gate2_ids','gate3_ids')]
dev=set(r['qid'] for r in json.load(open(R/'canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json')))
seen=collections.Counter()
srcs=['backbone_api_budget','stage13_table_raster_research','stage14_raster_visual_understanding','stage15_native_reasoning','stage16_fusion_packing','native20_eval','native_a_vs_bd_c2_failure_eval']
for s in srcs:
    hit=set()
    for p in (R/s).rglob('*'):
        if p.is_file() and p.suffix in('.json','.jsonl','.csv') and p.stat().st_size<=30_000_000:
            try: hit.update(re.findall(r'\bq\d{3}\b',p.read_text(encoding='utf-8',errors='ignore')))
            except Exception: pass
    for q in hit: seen[q]+=1
# 41 never used by the Stage-17 definition: tier 1 (audit-touched only) vs tier 0 (strict zero-touch = forbidden)
elig=[q for q in ids if q not in dev and q not in zt]
def expo(q): return (0 if q in touched26 else 1, seen[q]+(q in g1)+(q in g2)+(q in g3))
key=lambda q:(expo(q), hashlib.sha256(f'phase2-cohort:{q}'.encode()).hexdigest())
chosen=sorted(sorted(elig,key=key)[:60])
assert not set(chosen)&zt and not set(chosen)&dev and len(chosen)==60
tier=lambda q:'audit_touched_only (never in Stage13+ development/inference)' if q in touched26 else f'previously_exposed (Stage13-16/native/gate sources={seen[q]}, gate1/2/3={int(q in g1)+int(q in g2)+int(q in g3)})'
man={'schema':'wattbot-phase2-cohort-v1','n':60,'selection':'deterministic: lowest exposure tier then sha256("phase2-cohort:"+id); IDs only, no gold/text/difficulty','eligible_pool':len(elig),'excluded':{'dev59':len(dev),'strict_zero_touch_15':len(zt)},
 'genuinely_unseen_eligible':0,'note':'all 245 ids: 15 strict zero-touch are the only never-touched ids and are forbidden; 26 audit-touched-only ids are the least-exposed eligible',
 'ids':chosen,'exposure':{q:tier(q) for q in chosen},'ids_sha256':hashlib.sha256(json.dumps(chosen).encode()).hexdigest()}
json.dump(man,open(O/'COHORT_FROZEN.json','w'),indent=1)
print(len(elig),'eligible; audit_touched in cohort:',sum(q in touched26 for q in chosen),'; exposure distribution of the rest:',collections.Counter(expo(q)[1] for q in chosen if q not in touched26))
print('overlap zt',len(set(chosen)&zt),'dev',len(set(chosen)&dev),'prior gate1/2/3:',sum(q in g1 for q in chosen),sum(q in g2 for q in chosen),sum(q in g3 for q in chosen))
