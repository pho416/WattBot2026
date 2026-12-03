import gzip,hashlib,json,re,unicodedata,fitz
from pathlib import Path
from repro.m1_scn.evaluate_phase_b2 import _split_ref_blocks
O=Path('outputs/research/e5_answer_conditioned_citation_audit_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');f=O/'ANSWER_CONDITIONED_CITATION_AUDIT.json';data=json.loads(f.read_text());qs={x['question_id'] for x in data['questions']};gold=json.load(open('outputs/research/cp_offline_review_20261128/review_package/gold_exposed_60.json'));ctx={x['question_id']:x['request']['messages'][1]['content'] for x in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs};manifest={x['doc_id']:x for x in json.load(open('data/processed/parse_manifest.json'))['documents']};cache={}
def words(t):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',str(t or '')).lower()))
def pdf(sid):
 if sid not in cache:
  p=Path('data/papers')/(sid+'.pdf');ok=p.is_file() and sid in manifest and hashlib.sha256(p.read_bytes()).hexdigest()==manifest[sid]['source_sha256'];text=''
  if ok:
   try:
    with fitz.open(p) as doc:text=words('\n'.join(x.get_text() for x in doc))
   except Exception:ok=False
  cache[sid]=(ok,text)
 return cache[sid]
for x in data['questions']:
 q=x['question_id'];bl=_split_ref_blocks(ctx[q]);gt=words(gold[q].get('supporting_materials','')).split();allids=set(x['citation_source_inventory'])|set(x['gold_refs']);out={}
 for sid in sorted(allids-{'is_blank'}):
  if sid not in bl:out[sid]={'source_tag_visible':False,'matching_gold_support_phrase':'not_visible'};continue
  ok,source=pdf(sid);ct=words(bl[sid]);match=None
  if sid in x['gold_refs'] and ok:
   for start in range(max(0,len(gt)-11)):
    phrase=' '.join(gt[start:start+12])
    if len(phrase)>=40 and phrase in ct and phrase in source:match=phrase;break
  out[sid]={'source_tag_visible':True,'source_asset_sha_verified':ok,'matching_gold_support_phrase':'yes_12_word_window' if match else 'not_established','matched_phrase':match,'caveat':'Gold-assisted lexical overlap is an audit clue, not proof of semantic support or a gold-independent feature.'}
 x['gold_support_overlap_audit']=out
summary=data['summary'];summary['questions_with_gold_support_window_in_context_and_pdf']=sum(any(v.get('matching_gold_support_phrase')=='yes_12_word_window' for v in x['gold_support_overlap_audit'].values()) for x in data['questions']);f.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n');print('questions with 12-word support phrase:',summary['questions_with_gold_support_window_in_context_and_pdf'],'of 59');print('other questions not established; this is not proof absent')
