import collections,gzip,json,sys
from pathlib import Path
O=Path(__file__).parent;R=O.parents[3];sys.path[:0]=[str(R),str(R/'outputs/research/hierarchical_group_promotion_20261130')];from builder import _parse_main

def test_new_arms_integrity_and_positions():
 p=R/'outputs/research/evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz';base=next(x['request'] for x in map(json.loads,gzip.open(p,'rt')) if (x['question_id'],x['arm'])==('q029','A'));orig=base['messages'][1]['content'];a,b,c,pre,bs,gs=_parse_main(orig)
 rows=list(map(json.loads,gzip.open(O/'LD_LDW_REQUESTS.jsonl.gz','rt')));assert [x['arm'] for x in rows]==['LD','LDW']
 for x in rows:
  new=x['request']['messages'][1]['content'];aa,bb,cc,pp,ns,ng=_parse_main(new);assert (a,b,c,pre,gs)==(aa,bb,cc,pp,ng);assert orig[:a]==new[:a] and orig[b:]==new[bb:] and collections.Counter(bs)==collections.Counter(ns)
  ids=[98,60] if x['arm']=='LD' else [98,2,60];assert ns[:len(ids)]==[bs[i] for i in ids] and ns[len(ids):]==[z for i,z in enumerate(bs) if i not in ids]
def test_authentication_tiers_and_no_new_scores():
 d=json.load(open(O/'LOCALIZATION_AND_INTEGRITY.json'));assert d['q029_source_link']['dependencies_unverified'];assert d['q004_native_row']['new_fine_score'] is None and not d['q004_native_row']['historical_probe_exact_wire_span'];assert [x['unique_literal_parent_1based'] for x in d['q025_fine_units']]==[[2],[],[16],[]]
