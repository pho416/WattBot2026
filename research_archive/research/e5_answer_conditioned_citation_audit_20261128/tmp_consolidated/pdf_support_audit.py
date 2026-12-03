import hashlib,json,re,unicodedata
from pathlib import Path
import pymupdf
R=Path('outputs/research/post_operand_precision_citation_20261128');R.mkdir(parents=True,exist_ok=True)
man={r['doc_id']:r for r in json.load(open('data/processed/parse_manifest.json'))['documents']}
# Retrospective source-check anchors only; never provided to M1.
checks=[('q025','luccioni2025a','accounted for almost 30%'),('q025','wu2021b','accounting for 30%'),('q057','tokens2watthours2026','prompt prefill'),('q057','caravaca2025','output tokens'),('q057','husom2024','longer response length'),('q086','guidiburden2024','0.04 to 325 MW'),('q086','gao2025','100 to 1000 megawatts'),('q138','guidi2026','two physically distinct pathways'),('q138','morrison2025','water consumed onsite and through power generation'),('q138','li2025b','scope-2 water usage'),('q150','jegham2025','391,509 MWh'),('q150','hybridcluster2024','1,287 megawatt-hours'),('q150','patterson2021','1287 MWh'),('q156','dodge2022','global PUE of 1.59'),('q156','patterson2021','PUE for the datacenter where GPT-3 ran was 1.10'),('q156','strubell2019','PUE coefficient of 1.58'),('q171','agl2025','100,000 gallons per day'),('q171','glc2025','averaged over a 30-day period'),('q190','zschache2025','measured by the CodeCarbon package'),('q190','morrison2025','measure cumulative energy consumption using CodeCarbon'),('q252','gao2025','lifetime of a graphics processing unit'),('q252','morrison2025','assume a 4 year lifespan')]
def norm(x):
 x=unicodedata.normalize('NFKC',x);x=re.sub(r'-\s*\n\s*','',x);return re.sub(r'\s+',' ',x).casefold()
cache={};out=[]
for q,doc,needle in checks:
 if doc not in cache:
  f=Path('data/papers')/(doc+'.pdf')
  if not f.is_file():cache[doc]=None
  else:
   sha=hashlib.sha256(f.read_bytes()).hexdigest();d=pymupdf.open(f);cache[doc]={'sha256':sha,'matches_parse_manifest':sha==(man.get(doc) or {}).get('source_sha256'),'pages':[norm(p.get_text()) for p in d]}
 d=cache[doc];found=[]
 if d:
  for i,text in enumerate(d['pages']):
   at=text.find(norm(needle))
   if at>=0:found.append({'physical_page':i+1,'normalized_text_offset':at,'normalized_excerpt':text[max(0,at-100):at+len(norm(needle))+160]})
 out.append({'question_id':q,'document_id':doc,'needle':needle,'pdf_sha256':d['sha256'] if d else None,'matches_parse_manifest':d['matches_parse_manifest'] if d else None,'matches':found})
(R/'PDF_CITATION_CHECKS.json').write_text(json.dumps(out,indent=2));
for r in out:print(r['question_id'],r['document_id'],'hash',r['matches_parse_manifest'],'pages',[m['physical_page'] for m in r['matches']])
