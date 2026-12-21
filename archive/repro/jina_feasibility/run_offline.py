"""Offline synthetic Jina v3 text-matching feasibility; no CP or API changes."""
from __future__ import annotations
import hashlib,json,math,os,re,sys,time
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from wattbot.retrieval.packing.builder_restore import install_live_builder_restoration, verify_persistent_jina_assets

PAIRFILE=Path(__file__).with_name('pairs.json')
OUT=ROOT/'outputs/research/jina_candidate_discrimination_20261128'
TOL=1e-6

def lexical(a,b):
 def toks(x):return Counter(re.findall(r'[a-z]+|\d+(?:\.\d+)?',x.lower()))
 x,y=toks(a),toks(b);dot=sum(x[k]*y[k] for k in x.keys() & y.keys());den=math.sqrt(sum(v*v for v in x.values())*sum(v*v for v in y.values()))
 return dot/den if den else 0.0

def compare(a,b):
 return 'tie' if abs(a-b)<=TOL else ('positive' if a>b else 'negative')

def main():
 import numpy as np
 data=json.loads(PAIRFILE.read_text()); cs=data['cases']; amb=data['ambiguous_diagnostics']; texts=[]
 for c in cs:texts.extend([c['anchor'],c['positive'],c['negative']])
 for c in amb:texts.extend([c['anchor'],c['candidate_a'],c['candidate_b']])
 snapshot,modules=verify_persistent_jina_assets(ROOT)
 install_live_builder_restoration(ROOT)
 import wattbot.native.ab_runner as nab
 sys.path.insert(0,str(ROOT/'references/upstream/kohakurag/src'))
 start=time.monotonic(); model=nab.authenticated_native_embedder(ROOT)
 print('model loaded, encoding',len(texts),'texts on CPU',flush=True)
 # Model's text-matching LoRA adapter, not the default retrieval embedding mode.
 vectors=np.asarray(model._model.encode(texts,task='text-matching',show_progress_bar=False,convert_to_numpy=True))
 norms=np.linalg.norm(vectors,axis=1)
 if vectors.shape != (len(texts),1024) or not np.isfinite(vectors).all() or np.any(norms==0):raise ValueError('invalid embeddings')
 vectors=vectors/norms[:,None]
 cos=lambda i,j:float(np.dot(vectors[i],vectors[j]))
 rows=[]
 for i,c in enumerate(cs):
  k=3*i; jp,jn=cos(k,k+1),cos(k,k+2); lp,ln=lexical(c['anchor'],c['positive']),lexical(c['anchor'],c['negative'])
  rows.append({'id':c['id'],'category':c['category'],'jina_positive':jp,'jina_negative':jn,'jina_margin':jp-jn,'jina_outcome':compare(jp,jn),'lexical_positive':lp,'lexical_negative':ln,'lexical_margin':lp-ln,'lexical_outcome':compare(lp,ln)})
 ambiguity=[]; base=3*len(cs)
 for i,c in enumerate(amb):
  k=base+3*i; a,b=cos(k,k+1),cos(k,k+2)
  ambiguity.append({'id':c['id'],'category':c['category'],'jina_a':a,'jina_b':b,'jina_a_minus_b':a-b,'lexical_a':lexical(c['anchor'],c['candidate_a']),'lexical_b':lexical(c['anchor'],c['candidate_b']),'interpretation':c['ambiguity']})
 def aggregate(rs,prefix):
  o=Counter(r[prefix+'_outcome'] for r in rs);m=[r[prefix+'_margin'] for r in rs];n=len(rs)
  return {'n':n,'correct':o['positive'],'incorrect':o['negative'],'ties':o['tie'],'strict_accuracy':o['positive']/n,'tie_half_accuracy':(o['positive']+0.5*o['tie'])/n,'mean_margin':sum(m)/n}
 result={'dataset_sha256':hashlib.sha256(PAIRFILE.read_bytes()).hexdigest(),'adapter':'text-matching','model_revision':snapshot.name,'weights_sha256':'17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23','device':'cpu','embedding_dimension':1024,'tie_tolerance':TOL,'baseline':'cosine of case-folded alphanumeric token counts; no learned components','elapsed_seconds':round(time.monotonic()-start,2),'overall':{x:aggregate(rows,x) for x in ['jina','lexical']},'categories':{cat:{x:aggregate([r for r in rows if r['category']==cat],x) for x in ['jina','lexical']} for cat in sorted({r['category'] for r in rows})},'pairs':rows,'ambiguous_unscored':ambiguity,'paid_calls':0}
 OUT.mkdir(parents=True,exist_ok=True);(OUT/'JINA_FEASIBILITY_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({'overall':result['overall'],'categories':result['categories'],'elapsed_seconds':result['elapsed_seconds']},indent=2),flush=True)
if __name__=='__main__':main()
