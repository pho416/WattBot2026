import sys,json,gzip,hashlib,time
from pathlib import Path
root=Path.cwd();sys.path.insert(0,str(root/'references/upstream/kohakurag/src'))
from repro.stage16.builder_restore import verify_persistent_jina_assets,install_live_builder_restoration
from repro.post_oracle.level1_experimental_ordering import inventory
from repro.post_oracle.constrained_evidence_ordering import jina_text_matching_scores
verify_persistent_jina_assets(root);install_live_builder_restoration(root)
import repro.stage8f.native_ab_runner as runner
import numpy as np
model=runner.authenticated_native_embedder(root);core=model._model;tok=core.roberta.tokenizer;prefix=core._task_instructions['text-matching'];limit=tok.init_kwargs.get('model_max_length',8192);P=Path('outputs/research/aegr_policy_audit_20261129');S=Path('outputs/research/cp_full60_stability_prep_20261128');wanted={('q029',60),('q029',98),('q029',3),('q052',5),('q004',1),('q009',28)};rows={x['question_id']:x['request'] for x in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in {q for q,_ in wanted}};out=P/'TARGET_JINA_VECTORS.jsonl'
if out.exists():raise RuntimeError('existing targeted results; refusing duplicate offline scoring')
for q,i in sorted(wanted):
 x=inventory(rows[q])[i];n=len(tok.encode(prefix+x['text'],add_special_tokens=True,truncation=False));rec={'qid':q,'index':i,'sha256':x['sha256'],'token_count':n,'status':'pending'};t=time.monotonic()
 try:
  if n>limit:rec['status']='over_model_limit'
  else:
   v=np.asarray(core.encode([x['text']],task='text-matching',batch_size=1,show_progress_bar=False,convert_to_numpy=True,truncation=False,max_length=limit),dtype=np.float32)[0];v=v/np.linalg.norm(v);rec.update(status='ok',vector=v.tolist())
 except Exception as e:rec.update(status='error',error=type(e).__name__)
 rec['seconds']=time.monotonic()-t
 with out.open('a') as f:f.write(json.dumps(rec)+'\n');f.flush()
 print(q,i,rec['status'],round(rec['seconds'],1),flush=True)
