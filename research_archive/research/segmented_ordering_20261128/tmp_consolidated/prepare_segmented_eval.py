import gzip,json,re,copy,hashlib
from pathlib import Path
from transformers import AutoTokenizer
from wattbot.common import digest
from repro.post_oracle.evidence_prioritization_segmented import reorder_segmented
P=Path('outputs/research/segmented_ordering_20261128');S=Path('outputs/research/cp_full60_stability_prep_20261128');prior=json.load(open('outputs/research/context_interference_ablation_20261128/A_BASELINE_REUSE_INVENTORY.json'));qs=['q029','q052','q183','q004','q009','q025','q104','q150','q061','q112'];st={q['question_id']:q for q in json.load(open(S/'STABILITY_59_F1_RESULTS.json'))['questions']};rows=[x for x in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in st];out=[];audit={};sha=lambda s:hashlib.sha256(s.encode()).hexdigest();tok=AutoTokenizer.from_pretrained('data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6',local_files_only=True,trust_remote_code=True)
for row in rows:
 q=row['question_id'];base=row['request'];s=base['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',s,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',s).group(1))['answer_unit'];v,rc=reorder_segmented(base,question=question,answer_unit=unit);audit[q]={'baseline_sha':digest(base),'candidate_sha':digest(v),**rc}
 if q not in qs:continue
 for arm,b in [('A',base),('S',v)]:
  wire=json.dumps(b,ensure_ascii=False);out.append({'question_id':q,'arm':arm,'canonical_sha256':digest(b),'wire_sha256':sha(wire),'wire_bytes':len(wire.encode()),'proxy_input_tokens':sum(len(tok.encode(m['content'],add_special_tokens=False,truncation=False)) for m in b['messages']),'request':b})
assert len(out)==20 and len(audit)==59
(P/'EXPOSED_59_INTEGRITY.json').write_text(json.dumps(audit,indent=2)+'\n')
with gzip.open(P/'MATCHED_10Q_REQUESTS.jsonl.gz','wt') as f:
 for row in out:f.write(json.dumps(row,ensure_ascii=False)+'\n')
schedule=[];seed='wattbot-segmented-order-counterbalance-v1'
for rep in range(1,4):
 for q in sorted(qs,key=lambda x:sha(seed+'|q|'+str(rep)+'|'+x)):
  arms=sorted(['A','S'],key=lambda x:sha(seed+'|arm|'+str(rep)+'|'+q+'|'+x))
  for arm in arms:
   r=next(x for x in out if x['question_id']==q and x['arm']==arm);schedule.append({'question_id':q,'arm':arm,'replicate':rep,'canonical_sha256':r['canonical_sha256'],'wire_sha256':r['wire_sha256']})
(P/'FROZEN_60_CALL_SCHEDULE.json').write_text(json.dumps({'seed':seed,'n':len(schedule),'requests':schedule},indent=2)+'\n')
print('changed',sum(x['changed'] for x in audit.values()),'59','pilot',[(q,audit[q]['changed']) for q in qs]);print('requests',len(out),'calls',len(schedule))
