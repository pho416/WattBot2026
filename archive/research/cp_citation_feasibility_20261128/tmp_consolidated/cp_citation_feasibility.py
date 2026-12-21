import re,csv,json,gzip,collections,unicodedata
from pathlib import Path
root=Path('/tmp/cp_citation_feasibility_pdftext')
meta=list(csv.DictReader(open('data/raw/metadata.csv',encoding='utf-8-sig')))
def norm(s):return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s).lower()))
titles={r['id']:norm(r['title']) for r in meta if len(norm(r['title']).split())>=4}
links=[];stats=collections.Counter()
for f in sorted(root.glob('*.txt')):
 text=f.read_text(errors='replace'); heads=list(re.finditer(r'(?im)^\s*(?:\d+\s*[.]?\s*)?(?:references|bibliography|works cited)\s*$',text));
 if not heads:continue
 stats['reference_heading_docs']+=1; sec=text[heads[-1].end():]; marks=list(re.finditer(r'(?m)^\s*\[(\d{1,3})\]\s*',sec))
 if not marks:continue
 stats['bracketed_bibliography_docs']+=1
 for i,m in enumerate(marks):
  entry=sec[m.end():marks[i+1].start() if i+1<len(marks) else min(len(sec),m.end()+1800)]
  if len(entry)>1800:entry=entry[:1800]
  nt=norm(entry);matches=[id for id,title in titles.items() if id!=f.stem and title in nt]
  if len(matches)==1:links.append({'from':f.stem,'marker':m.group(1),'to':matches[0],'bib_excerpt':re.sub(r'\s+',' ',entry).strip()[:600]})
  elif len(matches)>1:stats['ambiguous_entries']+=1
stats['raw_unique_matched_entries']=len(links)
# Conflicting repeated bibliography numbers are not resolvable.
by=collections.defaultdict(set)
for l in links:by[l['from'],l['marker']].add(l['to'])
links=[l for l in links if len(by[l['from'],l['marker']])==1]
print('stats',dict(stats),'links',len(links),'source docs',len({l['from'] for l in links}));print('first',json.dumps(links[:6],indent=2));print('q009', [x for x in links if x['from'] in ['jegham2025','chen2025grid'] and x['to']=='patterson2021'])
out={'stats':dict(stats),'links':links}
open('/tmp/cp_citation_links.json','w').write(json.dumps(out,indent=2))
manifest=json.load(open('outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_MANIFEST.json')); objs={r['canonical_sha256']:r['request'] for r in map(json.loads,gzip.open('outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_REQUESTS.jsonl.gz','rt'))}
linked=collections.defaultdict(list)
for l in links:linked[l['from']].append(l)
obs=[];qs=[]
for item in manifest['matched_rows']:
 q=item['question_id'];o=objs[item['cp_sha256']];s=o['messages'][1]['content'];tags=list(re.finditer(r'\[ref_id=([A-Za-z0-9_.-]+)\]',s));visible={x.group(1) for x in tags}; qcount=0
 for i,t in enumerate(tags):
  src=t.group(1);block=s[t.end():tags[i+1].start() if i+1<len(tags) else len(s)]
  for link in linked[src]:
   pattern=r'\['+re.escape(link['marker'])+r'\]'
   for hit in list(re.finditer(pattern,block))[:2]:
    before=block[max(0,hit.start()-260):hit.start()];after=block[hit.end():hit.end()+90];
    obs.append({'question_id':q,'source':src,'marker':link['marker'],'target':link['to'],'target_visible':link['to'] in visible,'claim_context':re.sub(r'\s+',' ',before+' ['+link['marker']+'] '+after).strip(),'bib_excerpt':link['bib_excerpt'],'wire_bytes':len(json.dumps(o,ensure_ascii=False).encode())});qcount+=1
 qs.append({'question_id':q,'markers_matched':qcount,'wire_bytes':len(json.dumps(o,ensure_ascii=False).encode())})
unique={(x['question_id'],x['source'],x['marker'],x['target']):x for x in obs};obs=list(unique.values());missing=[x for x in obs if not x['target_visible']]
print('case marker links',len(obs),'questions',len({x['question_id'] for x in obs}),'missing document links',len(missing),'questions',len({x['question_id'] for x in missing}))
for x in missing:print(x['question_id'],x['source'],x['marker'],'->',x['target'],x['claim_context'][-220:])
open('/tmp/cp_citation_observed.json','w').write(json.dumps({'case_rows':qs,'links':obs,'missing':missing},indent=2))
