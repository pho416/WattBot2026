"""Read saved requests/responses only; no requests or inference created."""
import collections,gzip,hashlib,json,re,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
from wattbot.common import digest
b=json.load(open(P/'broad_group_evaluation_prep_20261130/BROAD_EVALUATION_RESULTS.json'));s=json.load(open(P/'six_question_factorial_20261130/RESULTS.json'));plan=json.load(open(P/'six_question_factorial_20261130/FROZEN_PLAN.json'))
files=[P/'hierarchical_group_promotion_20261130/ABC_REQUESTS.jsonl.gz',P/'six_question_factorial_20261130/FROZEN_REQUESTS.jsonl.gz'];records=[x for f in files for x in map(json.loads,gzip.open(f,'rt')) if x['question_id']=='q009'];d={x['canonical_sha256']:x for x in records};bhash=b['logical_hashes']['q009/S1']['B'];cells={x['arm']:x['canonical_sha256'] for x in s['cells'] if x['question_id']=='q009'};assert cells['L']==cells['LD'] and cells['LW']==cells['LDW'] and cells['L']!=bhash and cells['LW']!=bhash
base=d[cells['L']]['request']['messages'][1]['content'];aa,bb,cc,pre,blocks,gaps=_parse_main(base);n=len(blocks);tok=lambda z:len(re.findall(r'\w+|[^\w\s]',z,re.UNICODE));lens=[tok(x) for x in blocks];references=[1,2,26,29,32,33,43,65];arms={}
for name,h in [('B',bhash),('L',cells['L']),('LW',cells['LW']),('LD',cells['LD']),('LDW',cells['LDW'])]:
 row=d[h];body=row['request'];assert digest(body)==h;wire=hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest();m=body['messages'][1]['content'];a,c,e,p,bs,gs=_parse_main(m);assert collections.Counter(blocks)==collections.Counter(bs) and gaps==gs and base[:aa]==m[:a] and base[bb:]==m[c:]
 by=collections.defaultdict(collections.deque)
 for i,x in enumerate(blocks):by[x].append(i)
 order=[by[x].popleft() for x in bs];pos={v:i for i,v in enumerate(order)};starts={};acc=0
 for i in order:starts[i]=acc;acc+=lens[i]
 active={'B':[1,32],'L':[1],'LW':[1,29],'LD':[1],'LDW':[1,29]}[name]
 arms[name]={'canonical_sha256':h,'wire_sha256':wire,'active_promoted':active,'occurrences':[{'original_position':i+1,'new_position':pos[i]+1,'source':blocks[i].split(']')[0][8:],'block_sha256':hashlib.sha256(blocks[i].encode()).hexdigest(),'body':blocks[i] if i+1 in active else None,'active':i+1 in active,'start_proxy_tokens':starts[i]} for i in range(n)],'reference_positions':{str(i):{'position':pos[i-1]+1,'start_proxy_tokens':starts[i-1]} for i in references},'distance_tokens':{f'{i}-{j}':abs(starts[i-1]-starts[j-1]) for i,j in [(1,29),(32,29),(1,26),(1,43)]},'displaced_occurrences':sum(pos[i]!=i for i in range(n))}
# Relevant observations refer to original stored scoring artifacts, not reconstructed responses.
primary=[q+'/S1' for q in ['q029','q004','q025','q052','q009']]; table={}
for a in ['A','B']:
 vals=[b['unique_streams'][b['logical_hashes'][k][a]]['native'] for k in primary]; table[a]={'samples_per_question':3,'accuracy':statistics.mean(x['correct'] for x in vals),'score':statistics.mean(x['score'] for x in vals),'f1':statistics.mean(x['f1'] for x in vals),'consistency':statistics.mean(x['consistency'] for x in vals),'distinct_request_bodies':len({b['logical_hashes'][k][a] for k in primary})}
for a in ['L','LW','LD','LDW']:
 vals=[];hashes=[];same_a=0;same_b=0
 for q in ('q029','q004','q025','q052','q009'):
  cell=next(x for x in s['cells'] if x['question_id']==q and x['arm']==a);h=cell['canonical_sha256'];hashes.append(h);vals.append(s['streams'][h]);same_a+=h==b['logical_hashes'][q+'/S1']['A'];same_b+=h==b['logical_hashes'][q+'/S1']['B']
 table[a]={'samples_per_question':2,'accuracy':statistics.mean(x['accuracy'] for x in vals),'score':statistics.mean(x['score'] for x in vals),'f1':statistics.mean(x['f1'] for x in vals),'consistency':statistics.mean(x['consistency'] for x in vals),'distinct_request_bodies':len(set(hashes)),'same_as_A_question_bodies':same_a,'same_as_B_question_bodies':same_b}
q25={}
for setname in ('S1','S2'):
 q25[setname]={a:{'sha256':h,'samples':b['unique_streams'][h]['chronological_observations'][:3]} for a,h in b['logical_hashes']['q025/'+setname].items()}
out={'q009_arms':arms,'q009_original_five':b['unique_streams'][cells['L']]['chronological_observations'],'q009_B_three':b['unique_streams'][bhash]['chronological_observations'],'q009_LW_two':s['streams'][cells['LW']]['responses'],'q025':q25,'macro':table,'provenance':'existing saved exact effective request bodies and response streams; B/C observations not matched to historical A; no inference or new requests','paid_calls':0}
(O/'FOCUSED_ATTRIBUTION.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
for a,x in arms.items():print(a,x['canonical_sha256'][:12],x['reference_positions'],x['distance_tokens'],'displaced',x['displaced_occurrences'])
print('macro',json.dumps(table,indent=2))
