import json,gzip,sqlite3,re,hashlib
from pathlib import Path
from repro.post_oracle.level1_experimental_ordering import inventory
P=Path('outputs/research/aegr_policy_audit_20261129');S=Path('outputs/research/cp_full60_stability_prep_20261128');cache=sqlite3.connect('file:outputs/research/level1_evidence_ranking_20261128/JINA_EXACT_CONTENT_CACHE.sqlite?mode=ro',uri=True);have={x[0] for x in cache.execute("select content_sha256 from vectors where status='ok'")};qids={'q029','q004','q009','q052','q183','q025','q086','q138','q150','q156','q171','q190','q252','q104','q061'};patterns={'q029':r'3\.142|3\.14\s*L/kWh|3\.1\s*L/kWh|0\.18\s*(?:L/kWh|liters)|1\.8\s*L/kWh|0\.14\s*L/kWh','q004':r'over\s+40\s*[x×]|11,390|284\s*metric','q009':r'1,287|377,685|35,000|10,000.?11,000','q052':r'0\.06.?2\.9|2\.907|2\.9\s*kwh','q183':r'0\.06.?2\.9|2\.907|2\.9\s*kwh'};manifest=[];qdocs={r['question_id']:r['request'] for r in map(json.loads,gzip.open(S/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qids}
for q,b in qdocs.items():
 if q not in patterns:continue
 for x in inventory(b):
  if re.search(patterns[q],x['text'],re.I) and x['sha256'] not in have:manifest.append({'qid':q,'index':x['index'],'ref':x['ref_id'],'sha256':x['sha256'],'chars':len(x['text']),'protected':x['protected_reason'],'matches':len(re.findall(patterns[q],x['text'],re.I))})
manifest.sort(key=lambda x:(x['chars'],x['qid'],x['index']));(P/'MISSING_ANCHOR_INVENTORY.json').write_text(json.dumps(manifest,indent=2)+'\n');print('missing anchor occurrences',len(manifest));print(json.dumps(manifest[:15],indent=2))
