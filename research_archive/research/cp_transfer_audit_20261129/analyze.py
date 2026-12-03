import json,collections,statistics as st,math
D=json.load(open('FROZEN_CP_COHORT.json'))
B={r['id']:r for r in json.load(open('BASELINE_SCORES.json'))}
Q=[json.loads(l) for l in open('QWEN_SCORES.jsonl')]
print('status',collections.Counter(q['status'] for q in Q),'n',len(Q))
S={}
for q in Q:
    if q['status']=='ok' and q['repeat']==0: S[(q['id'],q['arm'])]=q['score']
rep=[q for q in Q if q['repeat']==1]
for q in rep:
    k=(q['id'],q['arm']);print('repeat diff',q['id'],q['arm'],abs(q['score']-S.get(k,float('nan'))))
score={a:{} for a in 'ABCD'}
for p in D['pairs']:
    pid=p['pair_id']
    score['A'][pid]=B[pid]['A'];score['B'][pid]=B[pid]['B']
    score['C'][pid]=S.get((pid,'C'));score['D'][pid]=S.get((pid,'D'))
for a in 'ABCD':
    miss=[pid for pid,v in score[a].items() if v is None];print(a,'missing',len(miss))
byq=collections.defaultdict(list)
for p in D['pairs']:byq[p['question_id']].append(p)
print()
for a in 'ABCD':
    wins=ties=losses=0;n=0
    for qn,ps in byq.items():
        pos=[p for p in ps if p['role'] in('S','O')];neg=[p for p in ps if p['role']=='H']
        for x in pos:
            for y in neg:
                sx,sy=score[a][x['pair_id']],score[a][y['pair_id']]
                if sx is None or sy is None:continue
                n+=1;d=sx-sy
                if d>1e-6:wins+=1
                elif abs(d)<=1e-6:ties+=1
                else:losses+=1
    print(a,'S/O-vs-H pairwise: n',n,'W',wins,'T',ties,'L',losses,'acc %.3f'%((wins+0.5*ties)/n if n else float('nan')))
print()
print('top-1 role per question (by arm):')
for a in 'ABCD':
    top=collections.Counter()
    for qn,ps in byq.items():
        avail=[p for p in ps if score[a][p['pair_id']] is not None]
        if not avail:continue
        best=max(avail,key=lambda p:score[a][p['pair_id']])
        top[best['role']]+=1
    print(a,dict(top))
print()
print('C vs D agreement on S/O-vs-H pairs:')
agree=collections.Counter()
for qn,ps in byq.items():
    pos=[p for p in ps if p['role'] in('S','O')];neg=[p for p in ps if p['role']=='H']
    for x in pos:
        for y in neg:
            sxC,syC=score['C'][x['pair_id']],score['C'][y['pair_id']]
            sxD,syD=score['D'][x['pair_id']],score['D'][y['pair_id']]
            if None in (sxC,syC,sxD,syD):continue
            rC='W' if sxC-syC>1e-6 else('T' if abs(sxC-syC)<=1e-6 else 'L')
            rD='W' if sxD-syD>1e-6 else('T' if abs(sxD-syD)<=1e-6 else 'L')
            agree[(rC,rD)]+=1
print(dict(agree))
print()
print('C candidate ranks per question (desc), role labels:')
for qn,ps in byq.items():
    avail=[p for p in ps if score['C'][p['pair_id']] is not None]
    ordd=sorted(avail,key=lambda p:-score['C'][p['pair_id']])
    print(qn,[(p['role'],round(score['C'][p['pair_id']],2)) for p in ordd])
print()
print('D candidate ranks per question:')
for qn,ps in byq.items():
    avail=[p for p in ps if score['D'][p['pair_id']] is not None]
    ordd=sorted(avail,key=lambda p:-score['D'][p['pair_id']])
    print(qn,[(p['role'],round(score['D'][p['pair_id']],2)) for p in ordd])
print()
ok=[q for q in Q if q['status']=='ok']
print('latency mean %.2f max %.2f peak GiB %.2f tok max %d'%(st.mean(q['latency_seconds'] for q in ok),max(q['latency_seconds'] for q in ok),max(q['peak_rss_kib'] for q in ok)/1048576,max(q['input_tokens'] for q in ok)))
# length vs score
for a in 'CD':
    xs=[];ys=[]
    for p in D['pairs']:
        v=score[a][p['pair_id']]
        if v is not None:xs.append(p['chars']);ys.append(v)
    mx,my=st.mean(xs),st.mean(ys);r=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))
    print(a,'len-score pearson r=%.3f n=%d'%(r,len(xs)))
