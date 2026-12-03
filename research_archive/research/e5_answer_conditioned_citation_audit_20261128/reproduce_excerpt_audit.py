import hashlib,json,gzip,re,fitz,unicodedata
from pathlib import Path
from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks
def _norm_pdf(s):
 t=unicodedata.normalize("NFKC",s or "").replace("\u00ad","").replace("−","-").replace("–","-")
 t=re.sub(r"-\s*\n\s*","",t);t=re.sub(r"\s+"," ",t).strip().lower()
 return re.sub(r"(?<=\d)\s*,\s*(?=\d)",",",t)
O=Path('outputs/research/e5_answer_conditioned_citation_audit_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');f=O/'ANSWER_CONDITIONED_CITATION_AUDIT.json';d=json.loads(f.read_text());rows={x['question_id']:x for x in d['questions']};qids=set(rows);samples={x['question_id']:x['samples'] for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if x['question_id'] in qids};contexts={x['question_id']:x['request']['messages'][1]['content'] for x in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qids};manifest={x['doc_id']:x for x in json.load(open('data/processed/parse_manifest.json'))['documents']}; cache={}
def get_pdf(sid):
 if sid not in cache:
  path=Path('data/papers')/(sid+'.pdf');meta=manifest.get(sid,{})
  if not path.is_file() or not meta.get('source_sha256'):cache[sid]={'status':'source_asset_missing_or_unrecorded','text':''}
  elif hashlib.sha256(path.read_bytes()).hexdigest()!=meta['source_sha256']:cache[sid]={'status':'source_asset_digest_mismatch','text':''}
  else:
   try:
    with fitz.open(path) as doc:text='\n'.join(page.get_text() for page in doc)
    cache[sid]={'status':'source_asset_digest_verified','text':_norm_pdf(text)}
   except Exception:cache[sid]={'status':'source_text_extraction_failed','text':''}
 return cache[sid]
for q,r in rows.items():
 blocks=_split_ref_blocks(contexts[q]);all_s=samples[q];r['all_five_inventory']=[{'sample_index':i+1,'answer_value':s['parsed']['answer_value'],'refs':s['parsed']['ref_id'],'matches_selected_answer':s['parsed']['answer_value']==r['selected_answer'],'observed_before_adaptive_stop':i<r['adaptive_used'],'response_id_present':bool(s.get('response_id'))} for i,s in enumerate(all_s)]
 ids=sorted({i for x in r['full_five']['samples'] for i in x['refs'] if i!='is_blank'});source={}
 for sid in ids:
  b=blocks.get(sid);rec={'visible_source_tag':b is not None,'source_asset_status':'not_checked_not_visible','model_visible_excerpt_authenticated':'unknown','claim_support':'not_automatically_assessed'}
  if b is not None:
   pdf=get_pdf(sid);rec['source_asset_status']=pdf['status'];t=_norm_pdf(b);hit=None
   if pdf['text']:
    for i in range(0,max(0,len(t)-100),64):
     w=t[i:i+100]
     if len(w)==100 and w in pdf['text']:hit=w;break
   if hit:rec.update(model_visible_excerpt_authenticated='yes_unrelated_to_claim_until_reviewed',matched_window_sha256=hashlib.sha256(hit.encode()).hexdigest())
  source[sid]=rec
 r['citation_source_inventory']=source
s=d['summary'];s['samples_analyzed']=sum(len(r['all_five_inventory']) for r in rows.values());s['samples_with_different_answer_full']=s['samples_analyzed']-s['same_answer_full_samples'];s['samples_with_different_answer_adaptive']=s['native_samples_observed_by_adaptive_e5']-s['same_answer_adaptive_samples'];s['distinct_cited_sources']=len(cache);s['asset_digest_verified']=sum(v['status']=='source_asset_digest_verified' for v in cache.values());s['unverified_assets']={k:v['status'] for k,v in cache.items() if v['status']!='source_asset_digest_verified'}
f.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n');print(json.dumps(s,indent=2));print('q source authentication:')
for q in ('q025','q150','q171','q086','q156','q252','q190','q052','q183'):
 print(q,{k:(v['visible_source_tag'],v['source_asset_status'],v['model_visible_excerpt_authenticated']) for k,v in rows[q]['citation_source_inventory'].items()})
