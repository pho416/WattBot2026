import json,collections,statistics as st,math
D=json.load(open('FROZEN_24_PAIRS.json'));B={(r['id'],r['side']):r for r in json.load(open('BASELINE_SCORES.json'))}
Q=[json.loads(l) for l in open('QWEN_SCORES.jsonl')]
print('status',collections.Counter(q['status'] for q in Q),'trunc',sum(q['truncated'] for q in Q))
S={};rep={}
for q in Q:
  if q['status']!='ok':continue
  (S if q['repeat']==0 else rep)[(q['id'],q['side'],q['arm'])]=q['score']
print('repeat max abs diff',max(abs(rep[k]-S[k]) for k in rep) if rep else None,len(rep))
def sc(i,s,a): return B[(i,s)][a] if a in'AB' else S.get((i,s,a))
res={a:{} for a in 'ABCD'};cat=collections.defaultdict(lambda:collections.defaultdict(list))
for p in D['pairs']:
  for a in 'ABCD':
    x,y=sc(p['id'],'positive',a),sc(p['id'],'negative',a)
    if x is None or y is None:continue
    d=x-y;r='W' if d>1e-6 else 'T' if abs(d)<=1e-6 else 'L';res[a][p['id']]=(r,d);cat[p['category']][a].append(r)
print('coverage',{a:len(res[a]) for a in res})
for a in 'ABCD':
  c=collections.Counter(r for r,_ in res[a].values());n=len(res[a]);print(a,dict(c),'strict acc %.3f'%(c['W']/n))
for k,v in cat.items():print(k,{a:f"{x.count('W')}/{len(x)}" for a,x in v.items()})
print('C vs D',dict(collections.Counter((res['C'][i][0],res['D'][i][0]) for i in res['C'])))
for a in 'ABCD':print(a,'nonwins',[(i,round(d,2)) for i,(r,d) in res[a].items() if r!='W'])
for a in 'CD':
  xs=[q['input_tokens'] for q in Q if q['status']=='ok' and q['arm']==a and q['repeat']==0];ys=[q['score'] for q in Q if q['status']=='ok' and q['arm']==a and q['repeat']==0]
  mx,my=st.mean(xs),st.mean(ys);print(a,'len-score r %.3f'%(sum((x-mx)*(y-my) for x,y in zip(xs,ys))/math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))))
L={p['id']:len(p['positive']['text'])>len(p['negative']['text']) for p in D['pairs']}
for a in 'ABCD':
  lp=[res[a][i][0]=='W' for i in res[a] if L[i]];sp=[res[a][i][0]=='W' for i in res[a] if not L[i]];print(a,'pos longer %d/%d  pos shorter %d/%d'%(sum(lp),len(lp),sum(sp),len(sp)))
ok=[q for q in Q if q['status']=='ok']
print('latency mean %.2f max %.2f'%(st.mean(q['latency_seconds'] for q in ok),max(q['latency_seconds'] for q in ok)),'peak GiB %.2f'%(max(q['peak_rss_kib'] for q in ok)/1048576),'tok max',max(q['input_tokens'] for q in ok))
print('mean D-C margin',st.mean(res['D'][i][1]-res['C'][i][1] for i in res['C']))
