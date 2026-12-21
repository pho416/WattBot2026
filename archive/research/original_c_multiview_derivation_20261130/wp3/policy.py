"""Frozen offline exact-decimal-only equivalence; never uses gold."""
import collections,re
from decimal import Decimal, InvalidOperation
DEC=re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)\Z')
def evidence(s):
 p=s['parsed'];v=p.get('answer_value');u=p.get('answer_unit');expl=p.get('explanation');ans=p.get('answer');refs=p.get('ref_id')
 if not s.get('parse_ok',True) or not isinstance(v,str) or not DEC.fullmatch(v) or not isinstance(u,str) or u.strip().lower() in ('','is_blank','none','unitless','boolean','bool') or not isinstance(expl,str) or not re.search(r'\d',expl) or expl in ('No explanation provided.','is_blank') or not isinstance(ans,str) or v not in ans or not isinstance(refs,str) or refs.strip().lower() in ('','is_blank','[]','none'):return None
 try:d=Decimal(v)
 except InvalidOperation:return None
 if not d.is_finite():return None
 return (d,u,expl,ans.replace(v,'<number>'),refs)
def equivalent(a,b):
 av=a['parsed']['answer_value'];bv=b['parsed']['answer_value']
 if av==bv:return True
 ae=evidence(a);be=evidence(b)
 return ae is not None and ae==be
def groups(prefix,allow=True):
 exact=collections.OrderedDict()
 for i,s in enumerate(prefix):exact.setdefault(s['parsed']['answer_value'],[]).append(i)
 out=[]
 for inds in exact.values():
  if allow:
   for g in out:
    if all(equivalent(prefix[i],prefix[j]) for i in inds for j in g):g.extend(inds);g.sort();break
   else:out.append(inds[:])
  else:out.append(inds[:])
 return out
def replay(samples,allow=True):
 for k in range(1,min(5,len(samples))+1):
  gs=groups(samples[:k],allow)
  winning=[g for g in gs if len(g)>=3]
  if winning:
   # Two disjoint 3-vote groups cannot exist with <=5 observations.
   return {'complete':True,'used':k,'selected_index':min(winning[0]),'decision':'three-vote','groups':gs}
 if len(samples)>=5:return {'complete':True,'used':5,'selected_index':0,'decision':'first-fallback','groups':groups(samples[:5],allow)}
 return {'complete':False,'used':len(samples),'selected_index':None,'decision':'unavailable-suffix','groups':groups(samples,allow)}
