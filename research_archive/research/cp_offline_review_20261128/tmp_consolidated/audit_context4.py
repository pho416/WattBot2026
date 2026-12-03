import json,gzip,re,collections
from pathlib import Path
p=Path('outputs/research/post_oracle_cp_60q_prep_20261127');m=json.load(open(p/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json'));qset=['q009','q029','q052','q183']; mapping={r['question_id']:r['effective_sha256'] for r in m['rows'] if r['arm']=='cp' and r['question_id'] in qset};req={}
with gzip.open(p/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  x=json.loads(line)
  if x['effective_sha256'] in mapping.values():req[x['effective_sha256']]=x['request']
assert len(req)==4
for q in qset:
 body=req[mapping[q]];t='\n'.join(x['content'] for x in body['messages'] if isinstance(x.get('content'),str));print(q,'chars',len(t),'wire',len(json.dumps(body,ensure_ascii=False).encode()))
 patterns={'10791':r'(?<!\d)10[\s,]?791(?!\d)','3.1':r'(?<!\d)3\.1(?!\d)','3.14':r'(?<!\d)3\.14(?!\d)'}
 for name,pattern in patterns.items():
  matches=list(re.finditer(pattern,t));print(name,len(matches))
  for z in matches[:3]:print(' ',re.sub(r'\s+',' ',t[max(0,z.start()-180):min(len(t),z.end()+180)]))
Path('/tmp/cp_context4.json').write_text(json.dumps({'sha':mapping,'requests':req},ensure_ascii=False))
