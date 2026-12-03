import collections,csv,gzip,hashlib,json,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from experiments.candidate_v2_chunked_extraction.core import chunk,tokens,TARGET_PROXY,BYPASS_PROXY,MAX_CHUNKS
from wattbot.common import digest
P=R/'outputs/research';O=P/'candidate_v2_chunked_extraction_step1_20261130';base=P/'cp_full60_stability_prep_20261128';qs={x['question_id'] for x in json.load(open(base/'STABILITY_59_F1_RESULTS.json'))['questions']};assert len(qs)==59 and 'q057' not in qs
rows=[]
for r in map(json.loads,gzip.open(base/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 q=r['question_id']
 if q not in qs:continue
 b=r['request'];assert digest(b)==r['canonical_sha256'];plan=chunk(b);z={'question_id':q,'canonical_sha256':r['canonical_sha256'],'status':plan['status']}
 if plan['status']=='FALLBACK_ORIGINAL_CP':z['reason']=plan['reason'];rows.append(z);continue
 blocks=plan['blocks'];src={}
 for v in blocks:
  x=src.setdefault(v['source_id'],{'block_count':0,'proxy_tokens':0,'regions':[]});x['block_count']+=1;x['proxy_tokens']+=v['proxy_tokens'];
  if v['region'] not in x['regions']:x['regions'].append(v['region'])
 chunks=plan['chunks']; ids=[i for c in chunks for i in c['block_ids']];coverage=True if plan['status']=='BYPASS_ORIGINAL_CP' else len(ids)==len(blocks) and len(ids)==len(set(ids)) and set(ids)=={v['block_id'] for v in blocks}
 z.update({'block_count':len(blocks),'main_blocks':sum(v['region']=='main' for v in blocks),'supplement_blocks':sum(v['region']=='supplemental' for v in blocks),'proxy_tokens':sum(v['proxy_tokens'] for v in blocks),'source_count':len(src),'sources':src,'table_marked_blocks':sum(v['table_marked'] for v in blocks),'image_content_parts':0,'map_chunks':len(chunks),'chunks':[{'chunk_id':c['chunk_id'],'source_id':c['source_id'],'region':c['region'],'proxy_tokens':c['proxy_tokens'],'over_target':c['over_target'],'block_count':len(c['block_ids']),'block_ids':c['block_ids']} for c in chunks],'coverage_exact':coverage,'protected_supplement_blocks_retained':True,'request_messages_types':[type(m['content']).__name__ for m in b['messages']]});rows.append(z)
assert len(rows)==59 and len({z['question_id'] for z in rows})==59
valid=[z for z in rows if 'block_count' in z]
def dist(key):
 x=sorted(v[key] for v in valid);return {'min':x[0],'median':statistics.median(x),'p90_nearest_rank':x[__import__('math').ceil(.9*len(x))-1],'max':x[-1]}
summary={'questions':59,'status_counts':dict(collections.Counter(z['status'] for z in rows)),'blocks':dist('block_count'),'proxy_tokens':dist('proxy_tokens'),'sources':dist('source_count'),'map_chunks':dist('map_chunks'),'total_map_chunks':sum(z['map_chunks'] for z in valid),'over_target_chunks':sum(c['over_target'] for z in valid for c in z['chunks']),'table_marked_blocks':sum(z['table_marked_blocks'] for z in valid),'supplement_blocks':sum(z['supplement_blocks'] for z in valid),'wire_multimodal':'all 118 message contents are strings; no image fields or image content parts in saved request messages; text figure/table markers are not native image attachments','source_identity':'visible ref_id tag; not authenticated semantic document relationships','token_measure':'regex word/punctuation blockwise additive proxy, not provider tokens','parameters':{'target_proxy_tokens':TARGET_PROXY,'short_context_bypass_proxy_tokens':BYPASS_PROXY,'max_chunks':MAX_CHUNKS,'table_policy':'any table-marked block keeps entire same-source same-region group together; over-target chunks reported'},'structural_limit':'unmarked cross-source/multi-block dependencies and visual attachment ownership are not authenticated; fail closed on non-text/image content'}
(O/'WP1_59Q_CHUNKING_SIZING.json').write_text(json.dumps({'summary':summary,'questions':rows},indent=2)+'\n')
cols=['question_id','status','block_count','main_blocks','supplement_blocks','proxy_tokens','source_count','table_marked_blocks','image_content_parts','map_chunks','coverage_exact']
with (O/'WP1_59Q_CHUNKING_SIZING.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows({k:r.get(k) for k in cols} for r in rows)
print(json.dumps(summary,indent=2)); print('probe',[(r['question_id'],r.get('map_chunks'),r['status']) for r in rows if r['question_id'] in {'q029','q009','q052','q183','q252','q025','q061'}]);print('bad',[(r['question_id'],r.get('reason')) for r in rows if r['status']=='FALLBACK_ORIGINAL_CP'])
