import copy,gzip,json,re,hashlib
from pathlib import Path
from repro.reader_reasoner.pilot import assemble_reasoner
from repro.post_oracle.operand_organization import _BLOCK_RE
from wattbot.common import digest
P=Path('outputs/research/cp_reader_reasoner_pilot_20261128'); O=Path('outputs/research/cp_reader_reasoner_repair_audit_20261128');ledger=json.loads((P/'PILOT_EXECUTION_LEDGER.json').read_text());records=[json.loads(x) for x in (P/'PILOT_RESPONSES.jsonl').read_text().splitlines()];readers={x['question_id']:x for x in records if x['phase']=='reader'};manifest=json.loads((P/'PILOT_MANIFEST.json').read_text());bases={x['canonical_sha256']:x['request'] for x in map(json.loads,gzip.open(manifest['requests']['baseline_bodies_file'],'rt'))};byq={x['question_id']:x for x in manifest['cohort']};out=[];ready=[]
def normalize(s,dehyphen):
 chars=[];spans=[];i=0
 while i<len(s):
  if dehyphen and s[i]=='-':
   m=re.match(r'-[ \t]*\n[ \t]*',s[i:])
   if m:i+=len(m.group());continue
  if s[i].isspace():
   j=i+1
   while j<len(s) and s[j].isspace():j+=1
   chars.append(' ');spans.append((i,j));i=j;continue
  chars.append(s[i]);spans.append((i,i+1));i+=1
 return ''.join(chars),spans
for fail in ledger['blocked']:
 q=fail['question_id'];r=readers[q];d=json.loads(r['raw_content']);base=bases[byq[q]['reasoner_base_sha256']];msg=base['messages'][1]['content'];blocks={}
 for m in _BLOCK_RE.finditer(msg):blocks.setdefault(m.group(1),[]).append((m.start(2),m.group(2)))
 mapped=[];details=[]
 for j,item in enumerate(d['observations']):
  ref=item['ref_id'];quote=item['quote'];matches=[];mode=None
  for mode_try in ['exact','whitespace','linewrap_dehyphenation']:
   matches=[];nq,_=normalize(quote,mode_try=='linewrap_dehyphenation')
   for start,text in blocks.get(ref,[]):
    if mode_try=='exact':
     pos=0
     while (k:=text.find(quote,pos))>=0:matches.append((start+k,start+k+len(quote),text[k:k+len(quote)]));pos=k+1
    else:
     ns,spans=normalize(text,mode_try=='linewrap_dehyphenation');pos=0
     while (k:=ns.find(nq,pos))>=0:
      st=spans[k][0];en=spans[k+len(nq)-1][1];matches.append((start+st,start+en,text[st:en]));pos=k+1
   if matches:mode=mode_try;break
  variants={x[2] for x in matches};ok=bool(matches) and len(variants)==1
  entry={'index':j,'source_id':ref,'match_type':mode,'matched_positions':[[x[0],x[1]] for x in matches],'distinct_original_span_texts':len(variants),'reader_quote':quote,'result':'mapped' if ok else 'unmapped_or_ambiguous'}
  if ok:entry['source_quote']=matches[0][2];mapped.append({'ref_id':ref,'quote':matches[0][2]})
  details.append(entry)
 status='unrecoverable';reason=None
 if len(mapped)==len(d['observations']):
  repaired=json.dumps({'observations':mapped},ensure_ascii=False,separators=(',',':'))
  try:
   body,receipt=assemble_reasoner(base,repaired);wire=json.dumps(body,ensure_ascii=False).encode();status='fully_recoverable';ready.append({'question_id':q,'reader_response_id':r['response_id'],'original_reader_request_sha256':r['request_sha256'],'reasoner_base_sha256':byq[q]['reasoner_base_sha256'],'reasoner_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'repaired_notes':json.loads(repaired),'request':body})
  except ValueError as e:reason=str(e)
 out.append({'question_id':q,'status':status,'reason':reason,'observation_count':len(d['observations']),'all_observations_mapped':len(mapped)==len(d['observations']),'observations':details})
(O/'QUOTE_MAPPING_AUDIT.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
with gzip.open(O/'REPAIRED_REASONER_REQUESTS.jsonl.gz','wt') as f:
 for row in ready:f.write(json.dumps(row,ensure_ascii=False)+'\n')
print('cases',len(out),'ready',len(ready));
for x in out:
 print(x['question_id'],x['status'],'matches',len(x['observations']),'modes',[(z['index'],z['match_type'],len(z['matched_positions']),z['distinct_original_span_texts']) for z in x['observations'] if z['match_type']!='exact' or z['result']!='mapped'], 'error',x['reason'])
