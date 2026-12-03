import gzip,json,sys,collections,hashlib
from decimal import Decimal
from pathlib import Path
R=Path.cwd();sys.path.insert(0,str(R))
from experiments.candidate_v2_chunked_extraction.core import chunk,validate_map,assemble_filtered,assemble_augmented,make_map_request,tokens
from tokenizers import Tokenizer
O=R/'outputs/research/candidate_v2_reparse_audit_20261130'; S=R/'outputs/research/candidate_v2_chunked_extraction_step2_20261130'; D=R/'outputs/research/cp_full60_stability_prep_20261128'
ledger=json.loads((S/'EXECUTION_LEDGER.json').read_text()); Q=['q029','q252','q025','q052','q183','q009','q061']; assert list(ledger['questions'])==Q
reqs={}
with gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in Q):continue
  row=json.loads(line)
  if row['question_id'] in Q:reqs[row['question_id']]=row['request']
assert set(reqs)==set(Q)
entries={(e['question_id'],e['chunk_id']):e for e in ledger['entries'] if e['phase']=='MAP'}
assert len(entries)==41 and all(e['status']=='settled' for e in ledger['entries'])
assert Decimal(ledger['starting_committed_including_q057_once'])+sum(Decimal(e['cost']) for e in ledger['entries'])==Decimal('.528327436')
old=collections.Counter(); new=collections.Counter();drops=collections.Counter();fails=collections.Counter(); results=[];samples=[]; per={}; outputs={'V2-F':[],'V2-A':[]}
for q in Q:
 req=reqs[q];plan=chunk(req); saved=ledger['questions'][q]['map_results'];assert [c['chunk_id'] for c in plan['chunks']]==[x['chunk_id'] for x in saved]
 maps=[]
 for c,z in zip(plan['chunks'],saved):
  e=entries[q,c['chunk_id']]; assert e['request']==make_map_request(req,c) and e['response']['choices'][0]['message']['content']==z['raw_content']; assert z['finish_reason']=='stop'
  prior=z['result'];old[prior.get('reason','') if prior['map_status']=='PARSE_ERROR' else ('valid nonempty' if prior['cards'] else 'valid empty')]+=1
  if prior['map_status']=='PARSE_ERROR' and q!='q052':samples.append({'question_id':q,'chunk_id':c['chunk_id'],'old_error':prior.get('reason'),'raw_map_text':z['raw_content']})
  r=validate_map(z['raw_content'],c);maps.append(r);new['PARSE_ERROR' if r['map_status']=='PARSE_ERROR' else ('valid nonempty' if r['cards'] else 'valid empty')]+=1;drops.update(d['reason'] for d in r['dropped']);
  if r['map_status']=='PARSE_ERROR':fails[r['reason']]+=1
  results.append({'question_id':q,'chunk_id':c['chunk_id'],'old_result':prior,'result':r})
 f=assemble_filtered(req,plan,maps);a=assemble_augmented(req,plan,maps)
 for name,res,status in [('V2-F',f,'READY_FOR_REDUCE'),('V2-A',a,'READY_FOR_REDUCE_AUGMENTED')]:
  if res['status']==status:outputs[name].append({'question_id':q,'request':res['request']})
 cards=[card for x in maps for card in x['cards']]; reg='\nEvidence registry (unverified navigation aid; original evidence follows):\n'+json.dumps(f.get('cards',[]),ensure_ascii=False)+'\n'
 per[q]={'f':f,'a':a,'cards':cards,'failed':sum(r['map_status']=='PARSE_ERROR' for r in maps),'compression':100*(1-tokens(f['request']['messages'][1]['content'])/tokens(req['messages'][1]['content'])),'wire':len(json.dumps(a['request'],ensure_ascii=False).encode()),'registry':len(reg.encode()) if f['status']=='READY_FOR_REDUCE' else 0}
(O/'OLD_REJECTED_RAW_SAMPLES.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2)+'\n')
(O/'REPARSED_MAP_RESULTS.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
for name,filename in [('V2-F','REPARSED_V2F_REQUESTS.jsonl'),('V2-A','REPARSED_V2A_REQUESTS.jsonl')]:
 (O/filename).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in outputs[name]))
T=Tokenizer.from_file(str(R.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
L=['# Offline re-parse audit','', 'No provider calls or model inference were performed. The 41 saved outputs were matched to regenerated chunk IDs and their entire saved Map requests; all finish reasons were `stop`. Committed spend remains **$0.528327436**, with q057 included once. All outcomes below are offline checks, not Reduce results.','', '## Prior rejection causes','', '| Exact old reason | Chunks |','|---|---:|']
for k,v in old.items():
 if k not in ('valid nonempty','valid empty'):L.append('| `'+k+'` | '+str(v)+' |')
L+=['','Old totals: 2 valid nonempty, 12 valid empty, 27 rejected. Exact raw text and old reasons for all rejected chunks on q029, q252, q025, q183, q009 and q061 are in `OLD_REJECTED_RAW_SAMPLES.json`.','', '## New validation','',f"New totals: {new['valid nonempty']} valid nonempty, {new['valid empty']} valid empty, {new['PARSE_ERROR']} PARSE_ERROR; {sum(len(x['result']['cards']) for x in results)} valid cards; {sum(drops.values())} individual cards dropped.",'','Dropped-card reasons: '+(json.dumps(dict(drops),ensure_ascii=False) if drops else 'none')+'.','PARSE_ERROR chunk reasons: '+(json.dumps(dict(fails),ensure_ascii=False) if fails else 'none')+'.','', '## Reassembly','', 'Compression is based on the existing `tokens()` proxy for user-message content, relative to Original CP. Wire bytes use `json.dumps(..., ensure_ascii=False).encode()`, and registry bytes use the assembler’s actual encoding. Fallback wire size is the returned original request; a registry of 0 means none was constructed. Limits: 256000 wire bytes / 16000 registry bytes.','', '| QID | Old V2-F | New V2-F | New V2-A | Cards | Failed chunks | V2-F compression | V2-A wire / registry bytes |','|---|---|---|---|---:|---:|---:|---:|']
for q in Q:
 x=per[q]; f=x['f']; a=x['a']; fmt=lambda z:z['status']+(' ('+z.get('reason','')+')' if z['status']=='ORIGINAL_CP' else '')
 L.append(f"| {q} | {ledger['questions'][q]['assembly']['status']} | {fmt(f)} | {fmt(a)} | {len(x['cards'])} | {x['failed']} | {x['compression']:.2f}% | {x['wire']} / {x['registry']} |")
L+=['','## Recovered evidence cards','', 'Fields are shown verbatim after the specified normalization. A card’s presence does not establish entailment or completeness.']
for q in Q:
 L+=['',f'### {q}']
 for i,c in enumerate(per[q]['cards'],1):
  L.append(f"{i}. "+' ; '.join(f"**{k}:** {json.dumps(c[k],ensure_ascii=False)}" for k in ('source_id','value_or_claim','target_entity','metric_and_role','qualifiers_and_boundaries','timeframe')))
 if not per[q]['cards']:L.append('No valid cards.')
L+=['','## Reduce-only estimates (no dispatch)','', 'These are exact arithmetic for the prior sizing assumptions: local tokenizer message-content input tokens, 1024 output tokens per call, $0.036/million input and $0.50/million output. Output token counts, provider framing and actual billed cost are unknown; consequently actual expected spend cannot be known exactly. Only READY requests are listed, in JSONL order. Sequential reservation peak assumes each earlier call settles at its estimated cost; the last call reserves $0.041844736.','$0.580 cap headroom before any reservation: $0.051672564; after the first reservation: $0.009827828.']
for name in ('V2-F','V2-A'):
 rows=[]
 for x in outputs[name]:
  n=sum(len(T.encode(m['content'],add_special_tokens=False).ids) for m in x['request']['messages']); cost=Decimal(n)*Decimal('.000000036')+Decimal(1024)*Decimal('.0000005');rows.append((x['question_id'],n,cost))
 total=sum((r[2] for r in rows),Decimal(0)); peak=Decimal('.528327436')+sum((r[2] for r in rows[:-1]),Decimal(0))+ (Decimal('.041844736') if rows else Decimal(0));worst=Decimal('.528327436')+len(rows)*Decimal('.041844736')
 L+=['',f"**{name}**: {len(rows)} calls; "+', '.join(f'{q}: {n} input tokens / ${c}' for q,n,c in rows)+f'. Estimated total ${total}; estimated committed after completion ${Decimal(".528327436")+total}; sequential last-reservation peak ${peak}, cap margin ${Decimal(".580")-peak}. Worst-case guaranteed cap ${worst} if each call consumes the full reservation.']
(O/'REPARSE_AUDIT_REPORT.md').write_text('\n'.join(L)+'\n')
print('old',old,'new',new,'drops',drops,'fails',fails)
for q in Q:
 x=per[q];print(q,x['f']['status'],x['a']['status'],len(x['cards']),x['failed']);print([(c['source_id'],c['value_or_claim']) for c in x['cards']])
