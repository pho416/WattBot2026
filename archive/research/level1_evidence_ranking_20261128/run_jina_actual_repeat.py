import gzip,json,sys,time
from pathlib import Path
from repro.stage16.builder_restore import verify_persistent_jina_assets,install_live_builder_restoration
from repro.post_oracle.level1_experimental_ordering import inventory
from repro.post_oracle.constrained_evidence_ordering import jina_text_matching_scores
root=Path.cwd();sys.path.insert(0,str(root/'references/upstream/kohakurag/src'));verify_persistent_jina_assets(root);install_live_builder_restoration(root)
import repro.stage8f.native_ab_runner as runner
m=runner.authenticated_native_embedder(root);r=next(x for x in map(json.loads,gzip.open('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id']=='q029');blocks=inventory(r['request']);items=[x for x in blocks if len(x['text'])<600][:3];q='Using the reported per-kWh water consumed generating U.S. electricity and the water-use effectiveness Amazon reports for AWS data centers, how many times more water does the electricity consume off-site than the data center uses on-site?';a=jina_text_matching_scores(m,q,[x['text'] for x in items]);b=jina_text_matching_scores(m,q,[x['text'] for x in items]);d={'qid':'q029','block_sha256':[x['sha256'] for x in items],'first':a,'second':b,'exact_equal':a==b,'scope':'three existing final wire blocks, two in-process CPU runs; not proof of cross-hardware determinism'};open('outputs/research/level1_evidence_ranking_20261128/JINA_ACTUAL_REPEAT.json','w').write(json.dumps(d,indent=2)+'\n');print(json.dumps(d),flush=True)
