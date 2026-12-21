import json,csv,gzip,re,math,ast
from pathlib import Path
R=Path('outputs/research');p=R/'post_cp_attribution_20261128';p.mkdir(exist_ok=True);r=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json'));m=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json'));req={a['effective_sha256']:a['request'] for a in map(json.loads,gzip.open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};train={x['id']:x for x in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))};tags=re.compile(r'\[ref_id=([\w.-]+)(?:;[^\]]*)?\]');stop=set('what which where when whose with from this that were into about their have than they also into them data study year used does most what true false energy water consumption using average reported report model question according figure answer per kwh'.split());out=[]
for z in r['pairs']:
 if all(z[a]['answer_correct'] and z[a]['citation_f1']==1 for a in ['baseline','cp']):continue
 q=z['question_id'];g=train[q];ans={'question_id':q,'question':g['question'],'gold_value':g['answer_value'],'gold_reference_ids':ast.literal_eval(g['ref_id']),'gold_supporting_materials':g['supporting_materials'],'arms':{}}
 for arm in ['baseline','cp']:
  x=z[arm];text=req[x['effective_sha256']]['messages'][1]['content'];ms=list(tags.finditer(text));chunks=[]
  for i,mt in enumerate(ms):
   t=text[mt.end():ms[i+1].start() if i+1<len(ms) else len(text)];end=t.find('[/ref_id='+mt.group(1)+']');t=t[:end] if end>=0 else t;chunks.append({'ref':mt.group(1),'start':mt.end(),'text':t})
  qt=set(re.findall('[a-z]{3,}|\d+(?:\.\d+)?',g['question'].lower()))-stop
  answer=str(x['answer_value']).lower(); refs=ast.literal_eval(x['ref_id']) if isinstance(x['ref_id'],str) and x['ref_id'].startswith('[') else (x['ref_id'] if isinstance(x['ref_id'],list) else []); vals=set(re.findall(r'\d+(?:\.\d+)?',answer)); relevant={}
  for doc in sorted(set(refs) | set(ans['gold_reference_ids'])):
   scored=[]
   for c in chunks:
    if c['ref']!=doc:continue
    # Non-overlapping small local windows, preserving exact source chars and prompt offsets.
    for j in range(0,len(c['text']),450):
     s=c['text'][j:j+650];lo=s.lower();hits=[a for a in qt if a in lo];score=len(hits)+sum(2 for n in vals if n in lo)+sum(2 for y in ['2.907','2.9','3.14','0.18','1.8','1287','1,287','377,685'] if y in lo and y in (g['supporting_materials']+' '+g['answer_value']))
     if score:scored.append((score,c['start']+j,s))
   scored.sort(key=lambda x:(-x[0],x[1])); relevant[doc]={'visible_tag_count':sum(c['ref']==doc for c in chunks),'candidate_passages':[{'prompt_offset':i,'score':s,'exact_request_excerpt':t} for s,i,t in scored[:3]]}
  ans['arms'][arm]={'answer':x['answer_value'],'cited':x['ref_id'],'citation_f1':x['citation_f1'],'request_sha256':x['effective_sha256'],'passages':relevant}
 out.append(ans)
(p/'CITATION_PASSAGE_CANDIDATES.json').write_text(json.dumps(out,indent=2,ensure_ascii=False));
for o in out:
 print('\n',o['question_id'])
 for doc,info in o['arms']['baseline']['passages'].items():
  a=info['candidate_passages'];print(doc,'n',info['visible_tag_count'],'excerpt',repr(a[0]['exact_request_excerpt'][:300] if a else 'NO RELEVANT WINDOW'))
