import hashlib,json,gzip,re,fitz,unicodedata
from pathlib import Path
from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks
def _norm_pdf(s):
 t=unicodedata.normalize("NFKC",s or "").replace("\u00ad","").replace("−","-").replace("–","-")
 t=re.sub(r"-\s*\n\s*","",t);t=re.sub(r"\s+"," ",t).strip().lower()
 return re.sub(r"(?<=\d)\s*,\s*(?=\d)",",",t)
p=Path('outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz');O=Path('outputs/research/e5_answer_conditioned_citation_audit_20261128');
def norm(x):return re.sub(r',\s+(?=\d)',',',_norm_pdf(x))
anchors={'q025':{'luccioni2025a':['corporations worldwide'],'wu2021b':['accounting for 30%']},'q150':{'jegham2025':['391,509'],'patterson2021':['1,287','1287'],'hybridcluster2024':['1,287'],'li2025b':['inference']},'q171':{'agl2025':['at minimum, every state'],'glc2025':['30 days','30-day']},'q086':{'guidiburden2024':['0.04 to 325'],'gao2025':['100 to 1000'],'wpf2026':['1,000 gwh'],'shehabi2024':['data centers']},'q156':{'patterson2021':['1.58','1.59','1.10'],'dodge2022':['1.59'],'strubell2019':['strubell']},'q252':{'gao2025':['one industry expert'],'morrison2025':['4-year','four-year','4 years','4 year']},'q190':{'zschache2025':['codecarbon'],'morrison2025':['codecarbon'],'luccioni2024':['codecarbon']},'q052':{'luccioni2024':['2.907','0.06-2.9']},'q183':{'luccioni2024':['2.907','0.06-2.9']}}
ctx={r['question_id']:r['request']['messages'][1]['content'] for r in map(json.loads,gzip.open(p,'rt')) if r['question_id'] in anchors};manifest={x['doc_id']:x for x in json.load(open('data/processed/parse_manifest.json'))['documents']};cache={};out={}
for q,sources in anchors.items():
 blocks=_split_ref_blocks(ctx[q]);out[q]={}
 for sid,terms in sources.items():
  if sid not in blocks:out[q][sid]={'tag_visible':False,'asset_digest_verified':None,'target_span_authenticated':False,'outcome':'not visible'};continue
  if sid not in cache:
   path=Path('data/papers')/(sid+'.pdf');good=path.exists() and sid in manifest and hashlib.sha256(path.read_bytes()).hexdigest()==manifest[sid]['source_sha256'];doc=''
   if good:
    with fitz.open(path) as f:doc=norm('\n'.join(page.get_text() for page in f))
   cache[sid]=(good,doc)
  good,pdf=cache[sid];t=norm(blocks[sid]);hits=[]
  for term in terms:
   term=norm(term)
   for m in list(re.finditer(re.escape(term),t))[:100]:
    for before in (0,10,20,30,40):
     start=max(0,m.start()-before);w=t[start:start+50]
     if len(w)==50 and term.lower() in w and w in pdf:hits.append({'term':term,'context_window':w,'context_window_sha256':hashlib.sha256(w.encode()).hexdigest()});break
    if hits:break
   if hits:break
  out[q][sid]={'tag_visible':True,'asset_digest_verified':good,'target_span_authenticated':bool(hits),'target_span':hits[0] if hits else None,'outcome':'50-character model-visible normalized span also found in hash-matched source PDF' if hits else 'not established; no matching target window, not proof of absence'}
(O/'TARGETED_PASSAGE_AUTHENTICATION.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
for q,sources in out.items():print(q,', '.join(s+':'+('match' if x['target_span_authenticated'] else 'not-established' if x['tag_visible'] else 'not-visible') for s,x in sources.items()))
