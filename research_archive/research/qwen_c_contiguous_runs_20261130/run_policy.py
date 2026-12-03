"""Frozen original-source contiguous-run ordering, isolated offline diagnostic."""
import re
from collections import Counter

def source(block):
 m=re.match(r'^\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]]*)?\]',block)
 if not m:raise ValueError('unrecognized source tag')
 return m.group(1)
def build_runs(blocks,atomic_groups=(),protected=()):
 # Protected main slots require a constrained partition/operator not provided
 # by the frozen baseline; fail closed rather than reorder across them.
 if protected:raise ValueError('protected main slots require explicit safe implementation')
 refs=[source(b) for b in blocks];runs=[]
 for i,r in enumerate(refs):
  if not runs or runs[-1]['source']!=r:runs.append({'source':r,'indices':[i]})
  else:runs[-1]['indices'].append(i)
 runidx={i:j for j,r in enumerate(runs) for i in r['indices']}
 for group in atomic_groups:
  if not group or any(i not in runidx for i in group) or len({runidx[i] for i in group})!=1:raise ValueError('atomic group crosses source-run boundary')
 return runs
def sort_runs(runs,c_order):
 n=sum(len(r['indices']) for r in runs);assert sorted(c_order)==list(range(n)); cpos={v:i for i,v in enumerate(c_order)}
 priority=lambda r:min(cpos[i] for i in r['indices'])
 order_runs=sorted(range(len(runs)),key=lambda i:(priority(runs[i]),runs[i]['indices'][0]))
 order=[v for j in order_runs for v in runs[j]['indices']];assert sorted(order)==list(range(n))
 return order,order_runs
