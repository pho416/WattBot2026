import sys,json,hashlib,platform
sys.path[:0]=['.','outputs/research/hierarchical_localization_20261130','outputs/research/hierarchical_group_promotion_20261130','outputs/research/qwen_original_runtime_restoration_20261130']
import torch,transformers,torchvision
from ctx import frozen,_parse_main
from qscore import Scorer,CKPT
O='outputs/research/qwen_original_runtime_restoration_20261130/'
ref=json.load(open(O+'FROZEN_REFERENCE.json'))['reference']; fr=frozen(); S=Scorer(); out=[]
for r in ref:
    msg=fr[r['qid']]['request']['messages'][1]['content']; q=msg.split('Question: ')[1].split('\n\nContext:')[0]
    a,b,c,pre,bl,gp=_parse_main(msg); doc=bl[r['ordinal']]+gp[r['ordinal']]
    assert hashlib.sha256(doc.encode()).hexdigest()==r['evidence_sha256'],'evidence binding'
    s=S.score(q,doc); s.update(r); s['abs_diff']=abs(s['score']-r['historical_score']); s['tokens_equal']=s['input_tokens']==r['historical_input_tokens']; out.append(s)
    print(r['qid'],r['ordinal'],'hist %.6f now %.6f diff %.2e tok %s/%s'%(r['historical_score'],s['score'],s['abs_diff'],s['input_tokens'],r['historical_input_tokens']),flush=True)
d=[x['abs_diff'] for x in out]
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(CKPT.iterdir()) if p.is_file() and (p.stat().st_size<50_000_000 or p.suffix=='.safetensors')}
rt={'python':platform.python_version(),'torch':torch.__version__,'torchvision':torchvision.__version__,'transformers':transformers.__version__,'checkpoint_dir':str(CKPT.resolve()),'checkpoint_files_sha256':files}
json.dump({'runtime':rt,'results':out,'max_abs_diff':max(d),'mean_abs_diff':sum(d)/len(d)},open(O+'GATE_REFERENCE_RESULTS.json','w'),indent=1)
print('max',max(d),'mean',sum(d)/len(d),'token_mismatch',sum(not x['tokens_equal'] for x in out))
