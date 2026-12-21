import collections,gzip,json,sys
from pathlib import Path
P=Path(__file__).parent;R=P.parents[2];sys.path[:0]=[str(R),str(R/'outputs/research/qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest

def data():return {(x['question_id'],x['arm']):x for x in map(json.loads,gzip.open(P/'COUNTERFACTUAL_REQUESTS.jsonl.gz','rt'))}
def test_exact_counterfactual_identity():
 d=data();assert d['q025','A']['request']==d['q025','C-minus-Wu']['request'];assert d['q025','C']['request']!=d['q025','A']['request'];assert d['q025','C-minus-Wu']['active_original_positions']==[1,2]
def test_q029_destinations_and_remaining_order():
 d=data()
 for a,expected in [('L',[99]),('W',[3]),('LW',[99,3])]:
  x=d['q029',a];assert x['active_original_positions']==expected;order=x['order_1based'];assert order[:len(expected)]==expected and [i for i in order if i not in expected]==[i for i in range(1,101) if i not in expected]
def test_reparse_multiplicity_and_fixed_regions():
 d=data()
 for q,a in d:
  x=d[q,a];base=d[q,'A']['request'];msg=base['messages'][1]['content'];n=x['request']['messages'][1]['content'];u,v,w,p,bl,g=_parse_main(msg);u2,v2,w2,p2,b2,g2=_parse_main(n);assert (u,v,w,p,g)==(u2,v2,w2,p2,g2);assert collections.Counter(bl)==collections.Counter(b2) and msg[:u]==n[:u] and msg[v:]==n[v2:] and digest(x['request'])==x['canonical_sha256']
