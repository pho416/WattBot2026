"""Freeze source-grounded development-only intervention schedules. No inference."""
import collections,copy,gzip,hashlib,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129'),str(P/'hierarchical_group_promotion_20261130')]
from offline_policy import _parse_main
from builder import _check
from wattbot.common import digest
frozen={x['question_id']:x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in ('q029','q004','q025','q052','q009','q176')};assert len(frozen)==6
# Fixed direct/operand/qualifier occurrences are independently documented source-grounded development annotations, not runtime features.
roles={'q004':{'L':[1],'W':[39],'D':[2],'note':'1 direct reported over-40; 39 Strubell NAS basis; 2 longer source context and stated estimate/qualifiers'},'q025':{'L':[1],'W':[],'D':[],'note':'1 direct PPA-share claim includes its almost qualifier; no distinct necessary supporting or definition block established'},'q052':{'L':[10],'W':[],'D':[6],'note':'10 direct 2.9 mean; 6 same paper prose range and table mean/precision; no additional distinct necessary supporting operand'},'q009':{'L':[1],'W':[29],'D':[],'note':'1 direct GPT-3 training numerator, 29 residential denominator including annual/measurement context; no separate required definition established; no one block directly states requested quotient'}}
prior={x['arm']:x for p in [P/'evidence_aware_promotion_20261130/COUNTERFACTUAL_REQUESTS.jsonl.gz',P/'hierarchical_group_promotion_20261130/targeted_integration/LD_LDW_REQUESTS.jsonl.gz'] for x in map(json.loads,gzip.open(p,'rt')) if x['question_id']=='q029' and x['arm'] in ('L','LW','LD','LDW')};assert len(prior)==4
bodies={};cells=[];ineligible=[]
for q,rr in frozen.items():
 base=rr['request'];assert digest(base)==rr['canonical_sha256'];msg=base['messages'][1]['content'];a,b,c,p,blocks,gaps=_parse_main(msg)
 if q=='q176':
  assert 'limited availability of this data' in ' '.join(msg[b:].lower().split()) and not any('limited availability of this data' in ' '.join(x.lower().split()) for x in blocks)
  ineligible.append({'question_id':q,'reason':'direct source passage in protected post-instruction supplemental region; strict parser does not permit promotion, no source-grounded equivalent direct passage authenticated in main region','requested_arms':['L','LW','LD','LDW']});continue
 if q=='q029': variants={arm:prior[arm]['request'] for arm in ('L','LW','LD','LDW')};role={'L':[99],'W':[3],'D':[61],'note':'reuse exact prior q029 validated table/AWS/definition requests; source-level link not producer atomic group'}
 else:
  role=roles[q]; variants={}
  for arm in ('L','LW','LD','LDW'):
   ids=role['L']+(role['W'] if 'W' in arm else [])+(role['D'] if 'D' in arm else []);ids=list(dict.fromkeys(x-1 for x in ids));order=ids+[i for i in range(len(blocks)) if i not in ids];new=msg[:a]+p+''.join(blocks[i]+gaps[j] for j,i in enumerate(order))+msg[b:];_check(msg,new,order,set(ids),(a,b,c),blocks,gaps);body=copy.deepcopy(base);body['messages'][1]['content']=new;variants[arm]=body
 for arm,body in variants.items():
  m=body['messages'][1]['content'];aa,bb,cc,pp,bs,gs=_parse_main(m);assert (a,b,c,p,gaps)==(aa,bb,cc,pp,gs) and collections.Counter(blocks)==collections.Counter(bs) and msg[:a]==m[:aa] and msg[b:]==m[bb:] and body['messages'][0]==base['messages'][0] and {k:v for k,v in body.items() if k!='messages'}=={k:v for k,v in base.items() if k!='messages'}
  h=digest(body);wire=hashlib.sha256(json.dumps(body,ensure_ascii=False).encode()).hexdigest();assert len(json.dumps(body,ensure_ascii=False).encode())<256000;bodies.setdefault(h,{'question_id':q,'canonical_sha256':h,'wire_sha256':wire,'request':body});cells.append({'question_id':q,'arm':arm,'canonical_sha256':h,'wire_sha256':wire,'role_annotation':role})
# Exact completed response reuse: chronological IDs scoped to source streams; never conflate differently hashed bodies.
cache=collections.defaultdict(list)
for path in [P/'q029_contextualized_native_20261130/EXECUTION_LEDGER.json',P/'broad_group_evaluation_prep_20261130/BROAD_EXECUTION_LEDGER.json']:
 d=json.load(open(path))
 for e in d['entries']:
  if e['status']!='completed' or e['canonical_sha256'] not in bodies:continue
  h=e['canonical_sha256'];assert e['wire_sha256']==bodies[h]['wire_sha256'];cache[h].append({'source':str(path.relative_to(R)),'ordinal':e['ordinal'],'response_id':e['response'].get('id'),'response':e['response']})
# Reuse authenticated chronological native stability responses for matching original bodies.
inv={x['question_id']:x for x in json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_EXACT_REUSE_INVENTORY.json'))['rows']};stable=json.load(open(P/'cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions']
for x in stable:
 q=x['question_id']
 if q not in frozen or q=='q176':continue
 h=inv[q]['request_sha256']
 if h not in bodies:continue
 assert inv[q]['wire_sha256']==bodies[h]['wire_sha256']
 for i,s in enumerate(x['samples']):cache[h].append({'source':'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json','sample_index':i+1,'response_id':s['response_id'],'raw_content':s['raw'],'stored_parsed':s['parsed']})
# Reuse at most two saved records per body; avoid duplicate provider identity. Prefer existing interleaved observations, then stored stability order.
selected={}
for h,events in cache.items():
 seen=set();chosen=[]
 for e in events:
  key=e['response_id'] or (e['source'],e.get('sample_index'))
  if key in seen:continue
  seen.add(key);chosen.append(e)
  if len(chosen)==2:break
 selected[h]=chosen
# One missing sample per unique body per round; all first rounds before any second rounds.
unique_order=[]
for q in ('q029','q004','q025','q052','q009'):
 for arm in ('L','LW','LD','LDW'):
  cell=next(x for x in cells if x['question_id']==q and x['arm']==arm);h=cell['canonical_sha256']
  if h not in unique_order:unique_order.append(h)
schedule=[]
for replicate in (1,2):
 for h in unique_order:
  count=len(selected.get(h,[]))
  if count>=replicate:continue
  x=next(c for c in cells if c['canonical_sha256']==h);schedule.append({'ordinal':len(schedule),'replicate':replicate,'question_id':x['question_id'],'canonical_sha256':h,'wire_sha256':x['wire_sha256']})
with gzip.open(O/'FROZEN_REQUESTS.jsonl.gz','wt',encoding='utf8') as f:
 for h in unique_order:f.write(json.dumps(bodies[h],ensure_ascii=False)+'\n')
# Cached full responses kept in isolated file for evaluation; not new observations.
with gzip.open(O/'EXACT_REUSE.jsonl.gz','wt',encoding='utf8') as f:
 for h,ev in selected.items():
  for e in ev:f.write(json.dumps({'canonical_sha256':h,**e},ensure_ascii=False)+'\n')
plan={'scope':'source-grounded, exposed development diagnostics; no gold-free policy','cells':cells,'ineligible':ineligible,'unique_bodies':len(unique_order),'saved_samples_by_body':{h:len(selected.get(h,[])) for h in unique_order},'schedule':schedule,'prior_including_q057':'0.334843600','cap':'0.400000000','reservation':'0.041844736','first_round_priority':'all bodies with zero cached samples acquire first sample before any body receives its second','q029_exact_existing_six_preserved':True}
(O/'FROZEN_PLAN.json').write_text(json.dumps(plan,indent=2)+'\n');print('cells',len(cells),'unique',len(unique_order),'cached',sum(map(len,selected.values())),'calls',len(schedule),'ineligible',ineligible);print('schedule',[(x['replicate'],x['question_id'],x['canonical_sha256'][:8]) for x in schedule]);print('hashes',[(x.name,hashlib.sha256(x.read_bytes()).hexdigest()) for x in (O/'FROZEN_REQUESTS.jsonl.gz',O/'EXACT_REUSE.jsonl.gz',O/'FROZEN_PLAN.json')])
