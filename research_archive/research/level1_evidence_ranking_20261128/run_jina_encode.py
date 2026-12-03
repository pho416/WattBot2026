import gzip,json,re,hashlib,time,sqlite3,os,sys,struct
from pathlib import Path
from repro.stage16.builder_restore import verify_persistent_jina_assets,install_live_builder_restoration
from repro.post_oracle.level1_experimental_ordering import inventory
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'references/upstream/kohakurag/src'));O=ROOT/'outputs/research/level1_evidence_ranking_20261128';S=ROOT/'outputs/research/cp_full60_stability_prep_20261128';start=time.monotonic();snap,_=verify_persistent_jina_assets(ROOT);install_live_builder_restoration(ROOT)
import repro.stage8f.native_ab_runner as runner
import numpy as np
m=runner.authenticated_native_embedder(ROOT);core=m._model;tokenizer=core.roberta.tokenizer;prefix=core._task_instructions['text-matching'];limit=tokenizer.init_kwargs.get('model_max_length',8192);print('loaded model',round(time.monotonic()-start,2),'limit',limit,flush=True)
qs={x['question_id'] for x in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};rows=[r for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs];text_by_hash={};key=lambda t:hashlib.sha256(t.encode()).hexdigest()
for r in rows:
 s=r['request']['messages'][1]['content'];q=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);text_by_hash[key(q)]=q
 for x in inventory(r['request']):text_by_hash[x['sha256']]=x['text']
config={'snapshot':snap.name,'weights_sha256':'17ca06efd886a065d0081912b04c9e27ef5086a9dd09659cce32aa9c84587f23','adapter':'text-matching','task_prefix':prefix,'tokenizer_class':type(tokenizer).__name__,'tokenizer_init_sha256':hashlib.sha256(json.dumps(tokenizer.init_kwargs,sort_keys=True,default=str).encode()).hexdigest(),'tokenizer_max_length':limit,'encoding':'model.encode normalized float32; exact final text; no truncation','precision':'float32','backend':'cpu','model_revision':'bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3'};ns=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest();con=sqlite3.connect(O/'JINA_EXACT_CONTENT_CACHE.sqlite');con.execute('create table if not exists vectors(namespace text, content_sha256 text, token_count integer, status text, vector blob, primary key(namespace,content_sha256))');existing={r[0] for r in con.execute('select content_sha256 from vectors where namespace=?',(ns,))};pending=[];over=0
for h,text in text_by_hash.items():
 if h in existing:continue
 ids=tokenizer.encode(prefix+text,add_special_tokens=True,truncation=False);n=len(ids)
 if n>limit:con.execute('insert into vectors values(?,?,?,?,?)',(ns,h,n,'over_model_limit',None));over+=1
 else:pending.append((n,h,text))
con.commit();pending.sort(key=lambda x:x[0]);print('inputs',len(text_by_hash),'already cached',len(existing),'over limit',over,'pending',len(pending),'distribution',[(x,sum(z[0]>x for z in pending)) for x in (256,512,1024,2048,4096)],flush=True)
i=0;last=time.monotonic();errors=0
while i<len(pending):
 n=pending[i][0];batch=16 if n<=128 else 8 if n<=384 else 4 if n<=768 else 2 if n<=1536 else 1
 chunk=pending[i:i+batch];values=[x[2] for x in chunk]
 try:
  vec=np.asarray(core.encode(values,task='text-matching',show_progress_bar=False,convert_to_numpy=True,batch_size=len(values),truncation=False,max_length=limit),dtype=np.float32)
  if vec.ndim!=2 or len(vec)!=len(chunk) or not np.isfinite(vec).all():raise ValueError('invalid embeddings')
  norms=np.linalg.norm(vec,axis=1)
  if np.any(norms==0):raise ValueError('zero embedding')
  vec=vec/norms[:,None]
  for (n,h,_),v in zip(chunk,vec):con.execute('insert into vectors values(?,?,?,?,?)',(ns,h,n,'ok',v.astype('<f4').tobytes()))
 except Exception as e:
  errors+=len(chunk)
  for n,h,_ in chunk:con.execute('insert into vectors values(?,?,?,?,?)',(ns,h,n,'error:'+type(e).__name__,None))
 con.commit();i+=len(chunk)
 if time.monotonic()-last>10:
  print('progress',i,'/',len(pending),'errors',errors,'elapsed',round(time.monotonic()-start,1),'tokensize',n,flush=True);last=time.monotonic()
(O/'JINA_CACHE_IDENTITY.json').write_text(json.dumps({'namespace':ns,'configuration':config,'distinct_inputs':len(text_by_hash),'initial_cached':len(existing),'over_limit_new':over,'errors_new':errors,'wall_seconds':time.monotonic()-start},indent=2)+'\n');print('FINISHED',i,'errors',errors,'elapsed',round(time.monotonic()-start,1),flush=True)
