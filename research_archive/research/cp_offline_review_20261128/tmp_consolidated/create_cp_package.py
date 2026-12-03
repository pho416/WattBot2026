import json,gzip,re,collections,shutil,hashlib,zipfile
from pathlib import Path
from wattbot.common import digest
ROOT=Path.cwd();O=ROOT/'outputs/research/cp_offline_review_20261128';D=O/'review_package';P=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127';D.mkdir(parents=True,exist_ok=True)
def save(name,obj): (D/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def lines(name,records):
 with (D/name).open('w',encoding='utf8') as f:
  for r in records:f.write(json.dumps(r,ensure_ascii=False)+'\n')
for src,name in [('Score.py','Score.py'),('repro/stage17/submit_pipeline.py','citation_grounding_and_export.py'),('repro/stage15/stage15_runner.py','native_answer_parser_and_D1.py'),('repro/stage18d/citation_mapping.py','citation_claim_mapper_observational.py')]:shutil.copyfile(ROOT/src,D/name)
res=json.load(open(P/'CP_60Q_WAFER_COMPAT_RESULTS.json'));pairs=res['pairs'];gold=json.load(open(O/'gold_exposed_60.json'));assert len(gold)==len(pairs)==60
records=[]
for r in pairs:
 for arm in ('baseline','cp'):
  x=r[arm];records.append({'question_id':r['question_id'],'arm':arm,**x})
assert len(records)==120;lines('matched_predictions_120.jsonl',records)
a=json.load(open('/tmp/cp_vn_report_data.json'));obs=a['observations'];assert len(obs)==43
lines('native_exact_responses_43.jsonl',[{'question_id':q,'observation':o,'raw_content':raw,'source':src} for q,o,raw,src in obs])
save('gold_exposed_60.json',gold)
m=json.load(open(P/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json'));mcp={r['question_id']:r['effective_sha256'] for r in m['rows'] if r['arm']=='cp'};cross=sorted(q for q,g in gold.items() if g['CrossPaper']=='1'); assert len(cross)==9
want={mcp[q] for q in cross+['q052','q183']};req={}
with gzip.open(P/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  r=json.loads(line)
  if r['effective_sha256'] in want:
   assert digest(r['request'])==r['effective_sha256'];req[r['effective_sha256']]=r['request']
assert len(req)==len(want)
example=req[mcp['q052']];text=example['messages'][1]['content'];prefix=text.split('Additional info (JSON):')[0];contract=text[text.rfind('Return STRICT JSON'):].split('[ref_id=',1)[0].strip();(D/'M1_PROMPT_SCHEMA.md').write_text('# Frozen CP M1 prompt/schema (template)\n\nThe system message is exact; dynamic question, source evidence and supplemental blocks are represented as placeholders. Placement moves supplemental source blocks before the final answer cue. The source SHA for this example is `'+mcp['q052']+'`.\n\n## System\n\n```text\n'+example['messages'][0]['content']+'\n```\n\n## User frame\n\n```text\n'+prefix+'Additional info (JSON): {"answer_unit": <unit>}\n\nQuestion: <question>\n\nContext:\n<original evidence with ref_id tags>\n\n'+contract+'\n\n<supplemental source-tagged blocks if present>\n\nJSON Answer:\n```\n\n## Non-message settings\n\n```json\n'+json.dumps({k:v for k,v in example.items() if k!='messages'},indent=2)+'\n```\n',encoding='utf8')
prior={x['question_id']:x for x in json.load(open(ROOT/'outputs/research/post_cp_attribution_20261128/CITATION_PASSAGE_CANDIDATES.json'))}; rows={r['question_id']:r for r in pairs}; token=re.compile(r'[A-Za-z][A-Za-z0-9-]{3,}|\d+(?:\.\d+)?')
stop={'what','which','that','with','from','this','their','does','data','into','than','have','were','used','energy','water','reported','average','model','estimated','consumption','estimate'}
outputs=[]
for q in cross:
 g=gold[q];user=req[mcp[q]]['messages'][1]['content'];tags=list(re.finditer(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]',user)); cp=rows[q]['cp'];baseline=rows[q]['baseline']; refs=set(re.findall(r'[A-Za-z0-9_.-]+',g['ref_id']+' '+cp['ref_id']+' '+baseline['ref_id']))-{'is_blank'};terms={t.lower() for t in token.findall(g['question']+' '+g['supporting_materials']) if t.lower() not in stop};passages={}
 for doc in sorted(refs):
  candidates=[]
  for i,m0 in enumerate(tags):
   if m0.group(1).lower()!=doc.lower():continue
   end=tags[i+1].start() if i+1<len(tags) else len(user);chunk=user[m0.end():end];words={t.lower() for t in token.findall(chunk)};score=len(words&terms);isnum=bool(re.search(r'\d+(?:\.\d+)?',chunk));candidates.append((score+int(isnum),m0.start(),end))
  candidates.sort(reverse=True);selected=[]; chosen_offsets=set()
  # First surface each numeric form from the human gold-support text if it is
  # present under this source ID; this is review-only, not candidate generation.
  numbers=list(dict.fromkeys(re.findall(r"(?<![A-Za-z0-9])\d[\d,]*(?:\.\d+)?",g['supporting_materials'])))
  for number in numbers[:12]:
   digits=number.replace(',',''); pat=re.compile(r"(?<![\d.])"+r",?".join(re.escape(c) for c in digits)+r"(?![\d.])")
   found=[]
   for score,start,end in candidates:
    for match in pat.finditer(user,start,end):
     a=max(start,match.start()-220);b=min(end,match.end()+280);found.append((score,a,b))
   if found:
    score,a,b=max(found)
    if a not in chosen_offsets:
     chosen_offsets.add(a);selected.append({'offset':a,'length':b-a,'review_score':score,'matched_gold_support_token':number,'exact_request_excerpt':user[a:b]})
  if not selected:
   for score,start,end in candidates[:2]:
    selected.append({'offset':start,'length':min(end-start,1000),'review_score':score,'matched_gold_support_token':None,'exact_request_excerpt':user[start:min(end,start+1000)]})
  passages[doc]={'visible':bool(candidates),'excerpt_count':len(selected),'excerpts':selected}
 outputs.append({'question_id':q,'question':g['question'],'gold_answer_value':g['answer_value'],'gold_answer_unit':g['answer_unit'],'gold_refs':g['ref_id'],'gold_supporting_materials':g['supporting_materials'],'gold_explanation':g['explanation'],'cp_request_sha256':mcp[q],'cp_prediction_refs':cp['ref_id'],'baseline_prediction_refs':baseline['ref_id'],'existing_attribution_audit':prior.get(q,{}).get('arms',{}).get('cp'),'review_excerpt_selection':'gold- and question-assisted lexical review; not runtime; excerpts may be incomplete or contain distractors','source_passage_excerpts':passages})
save('crosspaper_9_operand_review.json',outputs)
save('gold_precision_q052_q183.json',[{'question_id':q,**{k:gold[q][k] for k in ('question','answer','answer_value','answer_unit','ref_id','supporting_materials','explanation')}} for q in ['q052','q183']])
shutil.copyfile(O/'OFFLINE_REPLAY_MANIFEST.json',D/'OFFLINE_REPLAY_MANIFEST.json');shutil.copyfile(O/'OFFLINE_REPLAY_RESULTS.json',D/'OFFLINE_REPLAY_RESULTS.json')
files={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(D.iterdir()) if p.is_file() and p.name!='MANIFEST.json'}
save('MANIFEST.json',{'scope':'exposed development records only; no reserved question text','matched_arms':120,'native_exact_responses':43,'crosspaper':9,'files':files,'historical_score_caution':'CP matched summary 0.9234 uses Jaccard; official Score.py F1 recomputation 0.9277777778','no_paid_calls':True})
zip_path=O/'CP_REVIEW_PACKAGE.zip'
with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for f in sorted(D.iterdir()):
  if f.is_file():z.write(f,arcname='cp_review_package/'+f.name)
print('package files',len(files)+1,'zip_bytes',zip_path.stat().st_size,'crosspaper',cross)
