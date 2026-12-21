import json,gzip,hashlib,re
from decimal import Decimal,InvalidOperation
from pathlib import Path
O=Path('outputs/research/capability_first_diagnostic_20261128');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();ledger=json.loads((O/'CAPABILITY_PILOT_EXECUTION_LEDGER.json').read_text());seal=json.loads((O/'CAPABILITY_PILOT_RESPONSE_FREEZE.json').read_text());assert sha(O/'CAPABILITY_PILOT_EXECUTION_LEDGER.json')==seal['ledger_sha256'];manifest=json.loads((O/'CAPABILITY_PILOT_MANIFEST.json').read_text());assert sha(O/'SCORING_RUBRIC.md')==manifest['scoring_rubric_sha256'] and sha(O/'SOURCE_GROUNDED_CONTRASTS.json')==manifest['contrast_sha256']
contrast=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());pairs={x['pair_id']:x for x in contrast['pairs']};rows=list(map(json.loads,gzip.open(O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz','rt')));bysha={e['sha']:e for e in ledger['entries']};out=[]
def numeric(text):
 text=str(text).strip().lower().replace(',','');text=re.sub(r'(?<=\d)\s*[–—-]\s*(?=\d)',' to ',text)
 return [Decimal(x) for x in re.findall(r'(?<![\w.])[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?![\w.])',text)]
def units(text):
 text=str(text).lower().replace('₂','2');patterns=[('tco2e',r'\bt\s*co\s*2\s*e\b'),('kgco2eq',r'\bkg\s*co\s*2\s*eq\b'),('l/kwh',r'\bl\s*/\s*kwh\b'),('mwh',r'\bmwh\b'),('kwh',r'\bkwh\b'),('ghz',r'\bghz\b'),('mhz',r'\bmhz\b'),('mw',r'\bmw\b'),('seconds',r'\b(?:s|seconds?|secs?)\b')]
 return next((u for u,p in patterns if re.search(p,text)),None)
def match(expected,got,kind):
 if not isinstance(got,str):return False
 g=got.strip().lower();e=str(expected).strip().lower()
 if kind=='choice':return g==e
 if kind=='boolean':return (g in ('yes','true') and e in ('yes','true')) or (g in ('no','false') and e in ('no','false'))
 try:a=numeric(e);b=numeric(g)
 except InvalidOperation:return False
 if not a or len(a)!=len(b):return False
 eu=units(e);gu=units(g)
 if eu and gu and eu!=gu:
  if {eu,gu}=={'mhz','ghz'} and len(a)==1:
   return a[0]*(Decimal(1000) if eu=='ghz' else 1)==b[0]*(Decimal(1000) if gu=='ghz' else 1)
  return False
 if eu and not gu:return False
 return a==b
for row in rows:
 e=bysha.get(row['canonical_sha256']);response=e['response'] if e and e['status']=='completed' else {};choice=(response.get('choices') or [{}])[0];status='valid';result=[]
 try:
  if choice.get('finish_reason')!='stop':raise ValueError('not_stop')
  obj=json.loads((choice.get('message') or {}).get('content'));assert set(obj)=={'answers'} and isinstance(obj['answers'],list)
  wanted={p['pair_id'] for p in contrast['pairs'] if p['capability']==row['capability']}; got={x.get('pair_id') for x in obj['answers']};assert len(obj['answers'])==8 and got==wanted
  for x in obj['answers']:
   assert isinstance(x,dict) and set(x)=={'pair_id','answer_a','answer_b'} and isinstance(x['answer_a'],str) and isinstance(x['answer_b'],str)
   p=pairs[x['pair_id']];aa=match(p['expected_answer_a'],x['answer_a'],p['answer_type']);bb=match(p['expected_answer_b'],x['answer_b'],p['answer_type']);result.append({'pair_id':p['pair_id'],'answer_a':x['answer_a'],'expected_a':p['expected_answer_a'],'correct_a':aa,'answer_b':x['answer_b'],'expected_b':p['expected_answer_b'],'correct_b':bb,'both_correct':aa and bb,'different_outputs':x['answer_a'].strip().casefold()!=x['answer_b'].strip().casefold()})
 except (ValueError,TypeError,KeyError,AttributeError,AssertionError,json.JSONDecodeError) as exc:status='parse_or_completion_failure:'+type(exc).__name__
 out.append({'capability':row['capability'],'status':status,'questions_correct':sum(int(x['correct_a'])+int(x['correct_b']) for x in result),'questions_total':16,'pairs_correct':sum(x['both_correct'] for x in result),'pairs_total':8,'outputs_differ':sum(x['different_outputs'] for x in result),'pairs':result,'finish_reason':choice.get('finish_reason'),'usage':response.get('usage',{}),'cost_usd':e.get('cost') if e else None})
settled=sum((Decimal(e['cost']) for e in ledger['entries'] if e['status']=='completed'),Decimal(0));unresolved=sum((Decimal(e['reservation']) for e in ledger['entries'] if e['status'] not in ('completed','cancelled')),Decimal(0));prior=Decimal(ledger['prior_including_q057']);total=prior+settled+unresolved
report={'classification':'exposed-and-newly-authored capability diagnostic; paired, batched, correlated sources; not an independent held-out benchmark','response_ledger_sha256':seal['ledger_sha256'],'contrast_sha256':manifest['contrast_sha256'],'rubric_sha256':manifest['scoring_rubric_sha256'],'categories':out,'total_individual_correct':sum(x['questions_correct'] for x in out),'total_individual':96,'total_pairs_correct':sum(x['pairs_correct'] for x in out),'total_pairs':48,'prior_including_q057_usd':str(prior),'new_settled_usd':str(settled),'new_unresolved_usd':str(unresolved),'total_committed_usd':str(total),'cap_usd':ledger['cap'],'remaining_cap_usd':str(Decimal(ledger['cap'])-total)}
f=O/'CAPABILITY_PILOT_RESULTS.json';assert not f.exists();f.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='categories'},indent=2));
for c in out:print(c['capability'],c['status'],str(c['questions_correct'])+'/16',str(c['pairs_correct'])+'/8','differ',c['outputs_differ'],'errors',[(x['pair_id'],x['answer_a'],x['answer_b']) for x in c['pairs'] if not x['both_correct']])
