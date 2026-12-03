from pathlib import Path
import time,sys
from repro.stage16.builder_restore import install_live_builder_restoration,verify_persistent_jina_assets
from repro.post_oracle.constrained_evidence_ordering import jina_text_matching_scores
root=Path.cwd();sys.path.insert(0,str(root/'references/upstream/kohakurag/src'));snapshot,_=verify_persistent_jina_assets(root);install_live_builder_restoration(root)
import repro.stage8f.native_ab_runner as runner
start=time.monotonic();model=runner.authenticated_native_embedder(root);print('loaded',round(time.monotonic()-start,2),'max',getattr(model._model,'max_seq_length',None),'tokenizer',type(getattr(model._model,'tokenizer',None)).__name__,flush=True)
a=jina_text_matching_scores(model,'What is the annual water use?',['Annual water use was twelve liters.','The network has three layers.']);b=jina_text_matching_scores(model,'What is the annual water use?',['Annual water use was twelve liters.','The network has three layers.']);print('scores',a,'repeat',b,'exact_equal',a==b,'elapsed',round(time.monotonic()-start,2),flush=True)
