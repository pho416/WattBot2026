"""Stops each scoring worker once ALL its assigned screening-cohort inputs are saved (never mid-screening)."""
import json,glob,os,signal,time,subprocess,re
R='../';inv=json.load(open(R+'original_c_multiview_derivation_20261130/wp1/ORIGINAL_C_59_INVENTORY.json'))['questions']
scr=json.load(open(R+'original_c_multiview_derivation_20261130/wp4/SCREEN_COHORT.json'))['selected_ids']
todo=sorted([q for q,r in inv.items() if r['status']=='unresolved_missing_scores'],key=lambda q:(q not in scr,inv[q]['n_qwen_scores_missing'],q))
need={w:[q for i,q in enumerate(todo) if i%2==w and q in scr] for w in (0,1)}
def pid(w):
    for l in subprocess.run(['ps','-eo','pid,args'],capture_output=True,text=True).stdout.splitlines():
        if f"sys.argv=['x','{w}','2','6']" in l: return int(l.split()[0])
alive={0:pid(0),1:pid(1)}; print('pids',alive,'assigned',{w:len(v) for w,v in need.items()},flush=True)
def have():
    s=set()
    for f in glob.glob('NEW_SCORES_w*.jsonl'):
        for l in open(f):
            z=json.loads(l)
            if z['status']=='ok': s.add((z['qid'],z['ordinal']))
    return s
while alive:
    h=have()
    for w,p in list(alive.items()):
        if all((q,i) in h for q in need[w] for i in range(inv[q]['n_original'])):
            try: os.kill(p,signal.SIGTERM)
            except ProcessLookupError: pass
            print(time.strftime('%X'),'worker',w,'screening done; stopped pid',p,flush=True); del alive[w]
    time.sleep(30)
