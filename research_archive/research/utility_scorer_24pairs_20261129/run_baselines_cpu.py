import json,hashlib,sys
from pathlib import Path
import numpy as np
from repro.stage16.builder_restore import install_live_builder_restoration,verify_persistent_jina_assets
from repro.post_oracle.evidence_prioritization import _salience_score
root=Path.cwd();sys.path.insert(0,str(root/'references/upstream/kohakurag/src'));verify_persistent_jina_assets(root);install_live_builder_restoration(root)
import repro.stage8f.native_ab_runner as runner
O=Path('outputs/research/utility_scorer_24pairs_20261129');d=json.load(open(O/'FROZEN_24_PAIRS.json'));m=runner.authenticated_native_embedder(root);core=m._model;texts=[]
for x in d['pairs']:
 for v in [x['question'],x['positive']['text'],x['negative']['text']]:
  if v not in texts:texts.append(v)
v=np.asarray(core.encode(texts,task='text-matching',show_progress_bar=False,convert_to_numpy=True,truncation=False),dtype=float);v/=np.linalg.norm(v,axis=1)[:,None];vec=dict(zip(texts,v));out=[]
for x in d['pairs']:
 for side in ('positive','negative'):
  text=x[side]['text'];out.append({'id':x['id'],'side':side,'A':_salience_score(text,x['question'],'is_blank'),'B':float(vec[text]@vec[x['question']]),'question_sha256':hashlib.sha256(x['question'].encode()).hexdigest(),'evidence_sha256':hashlib.sha256(text.encode()).hexdigest()})
(O/'BASELINE_SCORES.json').write_text(json.dumps(out,indent=2)+'\n');print('done',len(out),'unique',len(texts))
