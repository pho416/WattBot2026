"""Resumable scoring of missing ORIGINAL C inputs. Never rescored if an authenticated score exists (historical or new).
usage: score_missing.py WORKER NWORKERS THREADS"""
import sys,json,hashlib,math,os,platform
sys.path[:0]=['.','outputs/research/qwen_original_runtime_restoration_20261130']
import torch,transformers,torchvision
from pathlib import Path
from ctx import frozen,_parse_main
from qscore import Scorer,CKPT,INSTR
w,nw,th=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]); torch.set_num_threads(th)
R=Path('outputs/research'); O=R/'qwen_original_runtime_restoration_20261130'; T=R/'cp_transfer_audit_20261129'
H=lambda s:hashlib.sha256(s.encode()).hexdigest()
inv=json.load(open(R/'original_c_multiview_derivation_20261130/wp1/ORIGINAL_C_59_INVENTORY.json'))['questions']
screen=json.load(open(R/'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'))['selected_ids']
todo=[q for q,r in inv.items() if r['status']=='unresolved_missing_scores']
todo=sorted(todo,key=lambda q:(q not in screen,inv[q]['n_qwen_scores_missing'],q))      # screening cohort first, small contexts first
mine=[q for i,q in enumerate(todo) if i%nw==w]
RUNTIME_ID=f"py{platform.python_version()}/torch{torch.__version__}/torchvision{torchvision.__version__}/transformers{transformers.__version__}/cpu-fp32-sdpa"
done=set()
for f in ['WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl']:
    for l in open(T/f):
        z=json.loads(l)
        if z.get('status')=='ok': done.add((z['qid'],z['ordinal']))
for p in O.glob('NEW_SCORES_w*.jsonl'):
    for l in open(p):
        z=json.loads(l)
        if z['status']=='ok': done.add((z['qid'],z['ordinal']))
fr=frozen(); S=Scorer(); out=O/f'NEW_SCORES_w{w}.jsonl'
for q in mine:
    msg=fr[q]['request']['messages'][1]['content']; qs=msg.split('Question: ')[1].split('\n\nContext:')[0]
    a,b,c,pre,bl,gp=_parse_main(msg)
    for i in range(len(bl)):
        if (q,i) in done: continue
        doc=bl[i]+gp[i]; r={'qid':q,'ordinal':i,'arm':'C','question_sha256':H(qs),'evidence_sha256':H(doc),'instruction_sha256':H(INSTR),
           'checkpoint':'Qwen3-VL-Reranker-2B@4bd860ac4f15ad1897a214615cccc700f8f71818','runtime_id':RUNTIME_ID,'cache_provenance':'new_original_scoring_restored_runtime_20261130','truncated':False}
        try: r.update(S.score(qs,doc),status='ok')
        except Exception as e: r.update(status='error',error=type(e).__name__)
        with out.open('a') as f: f.write(json.dumps(r)+'\n'); f.flush(); os.fsync(f.fileno())
        print(q,i,len(bl),round(r.get('latency_seconds',0),1),flush=True)
print('WORKER DONE',w)
