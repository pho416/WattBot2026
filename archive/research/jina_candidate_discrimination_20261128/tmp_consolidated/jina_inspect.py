from pathlib import Path
import time,sys
from repro.stage16.builder_restore import install_live_builder_restoration,verify_persistent_jina_assets
from repro.post_oracle.constrained_evidence_ordering import jina_text_matching_scores
root=Path.cwd();sys.path.insert(0,str(root/'references/upstream/kohakurag/src'));snapshot,_=verify_persistent_jina_assets(root);install_live_builder_restoration(root)
import repro.stage8f.native_ab_runner as runner
start=time.monotonic();model=runner.authenticated_native_embedder(root);print('loaded',round(time.monotonic()-start,2),'max',getattr(model._model,'max_seq_length',None),'tokenizer',type(getattr(model._model,'tokenizer',None)).__name__,flush=True)
print('type',type(model._model), 'attrs', [x for x in dir(model._model) if any(t in x.lower() for t in ['token','max_seq','config'])],flush=True);print('config max',getattr(getattr(model._model,'config',None),'max_position_embeddings',None),'wrapper attrs',[x for x in dir(model) if 'token' in x.lower()],flush=True)
