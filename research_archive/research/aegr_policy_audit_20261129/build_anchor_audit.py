import json,gzip,re,hashlib,sqlite3,bisect,statistics,collections
from pathlib import Path
import numpy as np
from transformers import AutoTokenizer
from repro.post_oracle.level1_experimental_ordering import inventory
P=Path('outputs/research/aegr_policy_audit_20261129');L=Path('outputs/research/level1_evidence_ranking_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');Q={'q029','q004','q009','q052','q183','q025','q086','q138','q150','q156','q171','q190','q252','q104','q061'};base={x['question_id']:x['request'] for x in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in Q};sal={x['question_id']:x for x in json.load(open(L/'SALIENCE_OFFLINE_59.json'))['questions'] if x['question_id'] in Q};cand={x['question_id']:x['request'] for x in map(json.loads,gzip.open(L/'SALIENCE_59_REQUESTS.jsonl.gz','rt')) if x['question_id'] in Q};per={x['question_id']:x for x in map(json.loads,gzip.open('outputs/research/local_context_ablation_20261128/POSITION_ONLY_CANDIDATES.jsonl.gz','rt'))};fail={x['question_id']:x for x in json.load(open('outputs/research/adaptive_e5_failure_audit_20261128/E5_IMPERFECT_AUDIT.json'))['questions']};masks={'q029':{'3.1 US electricity':r'3\.142|3\.14\s*L/kWh|3\.1\s*L/kWh','AWS WUE':r'0\.18\s*(?:L/kWh|liters)','hydro-excluded 1.8':r'1\.8\s*L/kWh','US WUE 0.14':r'0\.14\s*L/kWh'},'q004':{'reported over40 / operands':r'over\s+40\s*[x×]|11,390|284\s*metric'},'q009':{'energy and households':r'1,287|377,685|35,000|10,000.?11,000'},'q052':{'range and mean':r'0\.06.?2\.9|2\.907|2\.9\s*kwh'},'q183':{'range and mean':r'0\.06.?2\.9|2\.907|2\.9\s*kwh'}};tok=AutoTokenizer.from_pretrained('data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6',local_files_only=True,trust_remote_code=True);con=sqlite3.connect('file:'+str(L/'JINA_EXACT_CONTENT_CACHE.sqlite')+'?mode=ro',uri=True);cache={h:(status,v) for h,status,v in con.execute('select content_sha256,status,vector from vectors')};extra={}
if (P/'TARGET_JINA_VECTORS.jsonl').exists():
 for line in (P/'TARGET_JINA_VECTORS.jsonl').read_text().splitlines():
  x=json.loads(line)
  if x['status']=='ok':extra[x['sha256']]=np.array(x['vector'],dtype=np.float32)
def vec(h):
 if h in extra:return extra[h]
 x=cache.get(h);return np.frombuffer(x[1],dtype='<f4') if x and x[0]=='ok' else None
def pos(body):
 text=body['messages'][1]['content'];items=inventory(body);offset=[x[0] for x in tok(text,add_special_tokens=False,return_offsets_mapping=True,truncation=False)['offset_mapping']];cue=bisect.bisect_left(offset,text.index('JSON Answer:'));return items,[bisect.bisect_left(offset,x['start']) for x in items],cue
out={}
for q,b in base.items():
 items,idx,cue=pos(b);bitems,bidx,bcue=pos(cand[q]);mov={m['from']:m['to'] for m in sal[q]['report']['movements']};permut=per.get(q);pmap={int(v):int(k) for k,v in permut['destination_to_original_ordinal'].items()} if permut else {};pitems,pidx,pcue=pos(permut['request']) if permut else (None,None,None);question=re.search(r'\nQuestion: (.*?)\n\nContext:',b['messages'][1]['content'],re.S).group(1);qh=hashlib.sha256(question.encode()).hexdigest();qv=vec(qh);js=[float(np.dot(qv,z)) if qv is not None and (z:=vec(x['sha256'])) is not None else None for x in items];ss=sal[q]['scores'];jsorted=sorted((v for v in js if v is not None),reverse=True);ssorted=sorted(ss,reverse=True);records=[];seen=collections.Counter()
 for i,x in enumerate(items):
  categories=[name for name,pattern in masks.get(q,{}).items() if re.search(pattern,x['text'],re.I)]
  if q not in masks and q in fail and x['ref_id'] in set(fail[q]['refs']+fail[q]['gold_refs']):
   seen[x['ref_id']]+=1
   if seen[x['ref_id']]<=2:categories=['scorer/predicted reference; passage support requires separate review']
  if q in ('q104','q061') and i<4:categories=['successful control early evidence']
  if not categories:continue
  j=js[i];jrank=(1+sum(t>j for t in jsorted)) if j is not None else None;d=mov.get(i,i);p=pmap.get(i);excerpt=' '.join(x['text'].split())[:230];records.append({'index0':i,'ref':x['ref_id'],'block_sha256':x['sha256'],'categories':categories,'excerpt':excerpt,'protected':x['protected_reason'],'acquisition':'literal recovery marker' if 'Selective recovery [' in x['text'] else ('literal raster marker' if 'source_type=raster_figure' in x['text'] else ('pinned table marker' if 'Pinned-PDF table grid' in x['text'] else 'upstream origin not authenticated at final block')),'group_membership':'one emitted tagged block; cross-block dependency unknown','salience_score':ss[i],'salience_unconstrained_rank':1+sum(t>ss[i] for t in ssorted),'jina_score':j,'jina_rank_among_scored_only':jrank,'jina_rank_denominator':len(jsorted),'original':{'block':i+1,'token_proxy':idx[i],'normalized':idx[i]/cue,'to_cue_tokens':cue-idx[i]},'salience':{'block':d+1,'token_proxy':bidx[d],'normalized':bidx[d]/bcue,'to_cue_tokens':bcue-bidx[d]},'position_permutation':({'block':p+1,'token_proxy':pidx[p],'normalized':pidx[p]/pcue,'to_cue_tokens':pcue-pidx[p]} if p is not None else None)})
 out[q]={'blocks':len(items),'jina_scored':len(jsorted),'question_proxy_tokens_to_cue':cue,'records':records}
(P/'ORDERING_ANCHOR_AUDIT.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n');print('audited q',len(out),'rows',sum(len(x['records']) for x in out.values()),'Jina populated',sum(x['jina_score'] is not None for q in out.values() for x in q['records']))
