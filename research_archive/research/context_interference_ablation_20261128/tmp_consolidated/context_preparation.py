import ast,collections,gzip,hashlib,json,re
from pathlib import Path
from decimal import Decimal,InvalidOperation
O=Path('outputs/research/context_interference_ablation_20261128');P=Path('outputs/research/cp_full60_stability_prep_20261128');Q=('q009','q029','q052','q183','q004','q104','q108','q324','q326','q334','q444','q541','q555');seed='wattbot-context-ablation-20261128-v1'
st={x['question_id']:x for x in json.loads((P/'STABILITY_59_F1_RESULTS.json').read_text())['questions'] if x['question_id'] in Q};b={x['question_id']:json.loads(x['raw_content']) for x in map(json.loads,(P/'PHASE_B2_RESPONSES.jsonl').read_text().splitlines()) if x['question_id'] in Q};cp={r['question_id']:r for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in Q}
def numbers(s):
 vals=set()
 for x in re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?',str(s)):
  try:
   z=Decimal(x.replace(',',''))
   if z!=0:vals.add(z.normalize())
  except InvalidOperation:pass
 return vals
out={};all_windows=[]
for q in Q:
 user=cp[q]['request']['messages'][1]['content'];question=re.search(r'\nQuestion: (.*?)\n\nContext:',user,re.S).group(1);main=user[user.index('\n\nContext:')+len('\n\nContext:'):user.rindex('\n\nReturn STRICT JSON')];tail=user[user.rindex('\n\nReturn STRICT JSON'):user.rindex('JSON Answer:')];first=re.search(r'\[ref_id=([A-Za-z0-9_.-]+)\]',tail);supplement=tail[first.start():] if first else '';context=main+supplement;tags=list(re.finditer(r'\[ref_id=([A-Za-z0-9_.-]+)\]',context));assert tags and not context[:tags[0].start()].strip();e5ids=set();b2ids=set();anchors=set()
 for s in st[q]['samples']:
  try:r=ast.literal_eval(s['parsed']['ref_id']);e5ids.update(r if isinstance(r,list) else [])
  except (ValueError,SyntaxError,TypeError):pass
  anchors |= numbers(s['parsed'].get('explanation',''))
 for c in (b.get(q,{}).get('candidate_calculations') or [])+(b.get(q,{}).get('qualitative_candidates') or []):
  for op in (c.get('input_operands') or [])+(c.get('supporting_evidence') or []):
   if op.get('source_id'):b2ids.add(op['source_id'])
   anchors |= numbers(op.get('value',''));anchors |= numbers(op.get('excerpt',''))
 ids=e5ids|b2ids; blocks=[];dropped=[]
 for i,m in enumerate(tags):
  sid=m.group(1);block=context[m.start():tags[i+1].start() if i+1<len(tags) else len(context)];z={'source_id':sid,'ordinal':i,'text':block,'sha256':hashlib.sha256(block.encode()).hexdigest()}
  if sid in ids:
   ws=[]
   for n in range(0,len(block),512):
    v=block[n:n+512];win={'question_id':q,'source_id':sid,'block_ordinal':i,'start_in_block':n,'length_codepoints':len(v),'sha256':hashlib.sha256(v.encode()).hexdigest(),'text':v};ws.append(win);all_windows.append(win)
   assert ''.join(w['text'] for w in ws)==block;z['windows']=ws;blocks.append(z)
  else:
   overlap=sorted(str(x) for x in (numbers(block)&anchors));dropped.append({'source_id':sid,'ordinal':i,'sha256':z['sha256'],'bytes':len(block.encode()),'shared_numeric_anchors':overlap[:15]})
 blocks.sort(key=lambda x:hashlib.sha256((seed+'|'+q+'|'+str(x['ordinal'])+'|'+x['sha256']).encode()).hexdigest()); candidate='\n'.join(z['text'] for z in blocks);out[q]={'original_question':question,'full_context_sha256':hashlib.sha256(context.encode()).hexdigest(),'supplemental_evidence_codepoints':len(supplement),'full_context_codepoints':len(context),'full_context_bytes':len(context.encode()),'selected_sources_e5':sorted(e5ids),'selected_sources_b2':sorted(b2ids),'cited_sources_absent':sorted(ids-set(t.group(1) for t in tags)),'candidate_context_sha256':hashlib.sha256(candidate.encode()).hexdigest(),'candidate_context_codepoints':len(candidate),'candidate_context_bytes':len(candidate.encode()),'candidate_source_order':[z['source_id'] for z in blocks],'retained_block_count':len(blocks),'omitted_block_count':len(dropped),'omitted_blocks_with_numeric_overlap':sum(bool(z['shared_numeric_anchors']) for z in dropped),'omitted_blocks':dropped,'context_ready':False,'context_readiness_reason':'Uncited omitted blocks have not been exhaustively adjudicated for contradictory/relevant evidence; numeric overlap is only a heuristic, not a semantic guarantee.','baseline_canonical_sha256':cp[q]['canonical_sha256'],'baseline_wire_sha256':hashlib.sha256(json.dumps(cp[q]['request'],ensure_ascii=False).encode()).hexdigest(),'all_e5_sample_count':len(st[q]['samples']),'b2_available':q in b};(O/(q+'_candidate_context.txt')).write_text(candidate)
(O/'PASSAGE_WINDOWS.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in all_windows));(O/'CONTEXT_SELECTION_GOLD_FREE.json').write_text(json.dumps(out,indent=2)+'\n');print('gold-free selection SHA',hashlib.sha256((O/'CONTEXT_SELECTION_GOLD_FREE.json').read_bytes()).hexdigest(),'passage windows',len(all_windows))
for q,x in out.items():print(q,'full',x['full_context_bytes'],'candidate',x['candidate_context_bytes'],'selected',x['retained_block_count'],'omitted',x['omitted_block_count'],'omitted with overlapping numbers',x['omitted_blocks_with_numeric_overlap'],'sources absent',x['cited_sources_absent'])
