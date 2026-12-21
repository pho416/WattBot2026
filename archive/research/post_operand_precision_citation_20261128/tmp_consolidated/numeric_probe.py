import csv,gzip,json,re,ast
from pathlib import Path
R=Path('outputs/research');p=R/'post_cp_attribution_20261128';res=json.load(open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json'));tr={r['id']:r for r in csv.DictReader(open('data/raw/train_QA.csv',encoding='utf-8-sig'))};req={r['effective_sha256']:r['request'] for r in map(json.loads,gzip.open(R/'post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_REQUESTS.jsonl.gz','rt'))};tags=re.compile(r'\[ref_id=([\w.-]+)(?:;[^\]]*)?\]');numeric=re.compile(r'(?<![\w.])[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w.])');out=[]
for r in res['pairs']:
 q=r['question_id'];g=tr[q];unit=g['answer_unit'];gold=g['answer_value']
 if unit.lower() in ('is_blank','') or gold.lower()=='is_blank':continue
 try:refs=ast.literal_eval(g['ref_id'])
 except Exception:refs=[]
 row={'question_id':q,'question':g['question'],'unit':unit,'gold_value':gold,'gold_references':refs,'gold_supporting_materials':g['supporting_materials'],'gold_numeric_tokens':[x.group() for x in numeric.finditer(gold)],'arms':{}}
 for arm in ['baseline','cp']:
  x=r[arm];text=req[x['effective_sha256']]['messages'][1]['content'];ms=list(tags.finditer(text));chunks=[]
  for i,m in enumerate(ms):
   if m.group(1) not in refs:continue
   s=text[m.end():ms[i+1].start() if i+1<len(ms) else len(text)];close=s.find('[/ref_id='+m.group(1)+']');s=s[:close] if close>=0 else s;chunks.append((m.group(1),m.end(),s))
  hits=[]
  for v in row['gold_numeric_tokens']:
   pat=re.compile(r'(?<![\d.])'+re.escape(v)+r'(?![\d.])')
   for doc,start,t in chunks:
    match=pat.search(t)
    if match:hits.append({'token':v,'document':doc,'prompt_offset':start+match.start(),'exact_excerpt':t[max(0,match.start()-100):match.end()+150]});break
  row['arms'][arm]={'answer_value':x['answer_value'],'answer_correct':x['answer_correct'],'prediction_numeric_tokens':[z.group() for z in numeric.finditer(str(x['answer_value']))],'visible_gold_doc_ids':sorted(set(c[0] for c in chunks)),'literal_gold_token_hits_in_gold_doc':hits,'scope_of_check':'literal token occurrence only, not operand role, source precision proof, semantic entailment, or derivation'}
 out.append(row)
(p/'NUMERICAL_SOURCE_PRECISION_INVENTORY.json').write_text(json.dumps(out,indent=2,ensure_ascii=False));print('numeric questions',len(out),'failures',[(x['question_id'],x['gold_value']) for x in out if any(not y['answer_correct'] for y in x['arms'].values())]);print('no literal gold token in either gold ref',[(x['question_id'],x['gold_value']) for x in out if not x['arms']['baseline']['literal_gold_token_hits_in_gold_doc'] and not x['arms']['cp']['literal_gold_token_hits_in_gold_doc']])
