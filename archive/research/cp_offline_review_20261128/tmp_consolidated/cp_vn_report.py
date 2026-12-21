import json,csv,io,re,collections,gzip,linecache,hashlib,sys
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT));import Score as sc
P=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';res=json.loads((P/'CP_60Q_WAFER_COMPAT_RESULTS.json').read_text());pairs=res['pairs'];ids={r['question_id'] for r in pairs}; assert len(ids)==60
# Scan only id bytes for non-target records; decode and parse records only for the 60 exposed IDs.
gold={};cur=None;parts=[]
def emit():
 if cur in ids:
  row=next(csv.reader(io.StringIO(b''.join(parts).decode('utf-8-sig'))));assert row[0]==cur;(gold.__setitem__(cur,dict(zip(header,row))))
with (ROOT/'data/raw/train_QA.csv').open('rb') as f:
 header=next(csv.reader([f.readline().decode('utf-8-sig')]))
 for line in f:
  m=re.match(rb'^(q\d+),',line)
  if m:
   emit();cur=m.group(1).decode('ascii');parts=[]
  if cur in ids:parts.append(line)
 emit()
assert set(gold)==ids,(len(gold),len(ids-set(gold)))
print('gold records',len(gold))
for arm in ('baseline','cp'):
 meanj=sum(row[arm]['score'] for row in pairs)/60
 meanf=sum(row[arm]['score']+.2*(row[arm]['citation_f1']-sc.ref_overlap_score(gold[row['question_id']]['ref_id'],row[arm]['ref_id'])) for row in pairs)/60
 print(arm,'historical jaccard',meanj,'official F1 approx',meanf)
records=json.load(open(ROOT/'outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_EXPERIMENT_RESULTS.json'))['questions'];new=[json.loads(x) for x in open(ROOT/'outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl')];obs=[]
for q,entry in records.items():
 for o in entry['observations']:
  if o['request_kind']!='pinned':continue
  if 'source' in o:
   rr=json.loads(linecache.getline(str(ROOT/o['source']),o['line'])); src=f"{o['source']}:{o['line']}"
  else:
   matches=[r for r in new if r['question_id']==q and r['replicate']==o['replicate'] and r['request_sha256']==o['request_sha256']];assert len(matches)==1;rr=matches[0];src=f"outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_NEW_RESPONSES.jsonl replicate={o['replicate']}"
  assert rr['request_sha256']==o['request_sha256'] and 'raw_content' in rr
  obs.append((q,o,rr['raw_content'],src))
assert len(obs)==43
print('raw observations',len(obs))
# Store only exposed extracted results in a temporary local work artifact.
with open('/tmp/cp_vn_report_data.json','w') as f:json.dump({'gold':gold,'observations':obs},f,ensure_ascii=False)
