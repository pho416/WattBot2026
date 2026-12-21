"""Read-only A/C context + Qwen score loader."""
import sys,gzip,json,re,collections
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
QR=P/'qwen_original_runtime_restoration_20261130'
A={x['question_id']:x['request'] for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt'))}
C={x['question_id']:x['request'] for x in map(json.loads,gzip.open(QR/'VALID_C_REQUESTS_COMPLETED.jsonl.gz','rt'))}
INV=json.load(open(QR/'ORIGINAL_C_59_INVENTORY_COMPLETED.json'))['questions']
def scores():
    s=collections.defaultdict(dict)
    for f in [P/'cp_transfer_audit_20261129'/n for n in('WP2_FULL_CONTEXT_SCORES.jsonl','VAL6_SCORES_REUSED.jsonl','VAL6_SCORES_p1.jsonl','VAL6_SCORES_p2.jsonl')]+sorted(QR.glob('NEW_SCORES_w*.jsonl')):
        for l in open(f):
            z=json.loads(l)
            if z.get('status')=='ok': s[z['qid']][z['ordinal']]=z['score']
    return s
SC=scores()
def tok(x):return len(re.findall(r'\w+|[^\w\s]',x,re.UNICODE))
def blocks(req):return _parse_main(req['messages'][1]['content'])[4]
def kind(b):return 'table' if 'Pinned-PDF table grid' in b else 'visual' if 'V1 Comparative Visual' in b else 'prose'
def tag(b):return re.match(r'\[ref_id=([^\];]+)',b).group(1)
def c_order(q):
    """C position (0-based) of each A ordinal, FIFO for identical text."""
    ba,bc=blocks(A[q]),blocks(C[q]);qd=collections.defaultdict(collections.deque)
    for i,t in enumerate(ba):qd[t].append(i)
    order=[qd[t].popleft() for t in bc];return ba,order   # order[j]=A ordinal at C position j
def trace(q,pats):
    """For blocks matching any regex in pats {label:regex}: A rank/offset, C rank/offset, score, promoted."""
    ba,order=c_order(q);posC={a:j for j,a in enumerate(order)};lens=[tok(b) for b in ba]
    offA=[];t=0
    for L in lens:offA.append(t);t+=L
    offC={};t=0
    for a in order:offC[a]=t;t+=lens[a]
    prom=set(a for a in order[:INV[q]['actual_promoted']])
    out=[]
    for i,b in enumerate(ba):
        for lab,rx in pats.items():
            if re.search(rx,b):
                out.append({'label':lab,'A_ordinal':i+1,'C_position':posC[i]+1,'source':tag(b),'type':kind(b),'proxy_tokens':lens[i],'A_token_offset':offA[i],'C_token_offset':offC[i],'qwen_score':SC[q].get(i),'promoted':i in prom,'head':re.sub(r'\s+',' ',b)[:90]});break
    return out
