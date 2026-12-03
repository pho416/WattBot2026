import collections,gzip,json,re,statistics,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from repro.post_oracle.evidence_prioritization_segmented import _segments,_TAG
D=R/'outputs/research/cp_full60_stability_prep_20261128';qs={x['question_id'] for x in json.load(open(D/'STABILITY_59_F1_RESULTS.json'))['questions']};summary=[]
for r in map(json.loads,gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')):
 if r['question_id'] not in qs:continue
 m=r['request']['messages'][1]['content'];a,b,c=_segments(m);occ=[];prefixes=[]
 for lo,hi in ((a,b),(b,c)):
  region=m[lo:hi];t=list(_TAG.finditer(region));prefixes.append(region[:t[0].start()] if t else region)
  for i,x in enumerate(t):occ.append((x.group(1),region[x.start():t[i+1].start() if i+1<len(t) else len(region)]))
 lens=lambda s:len(re.findall(r'\w+|[^\w\s]',s,re.UNICODE));sources=collections.defaultdict(int)
 for source,block in occ:sources[source]+=lens(block)
 mainpre=prefixes[0].strip();tables=sum(bool(re.search(r'(?im)^\s*\|.*\||pinned-pdf table|table grid',z)) for _,z in occ)
 imgs=sum(len(re.findall(pat,m,re.I)) for pat in [r'data:image/',r'!\[[^\]]*\]\(',r'<img\b',r'"image_url"'])
 summary.append({'question_id':r['question_id'],'blocks':len(occ),'sources':len(sources),'tokens':sum(sources.values()),'source_tokens_max':max(sources.values(),default=0),'max_block':max((lens(b) for _,b in occ),default=0),'table_blocks':tables,'image_markers':imgs,'main_prefix_nonempty':bool(mainpre),'supplement_blocks':len(list(_TAG.finditer(m[b:c]))),'all_tags_accounted':len(_TAG.findall(m))==len(occ)})
print('n',len(summary),'blocks range',min(z['blocks'] for z in summary),statistics.median(z['blocks'] for z in summary),max(z['blocks'] for z in summary),'sources max',max(z['sources'] for z in summary),'tokens max',max(z['tokens'] for z in summary),'source max',max(z['source_tokens_max'] for z in summary),'block max',max(z['max_block'] for z in summary),'tables',sum(z['table_blocks'] for z in summary),'images markers',sum(z['image_markers'] for z in summary),'prefix nonempty',sum(z['main_prefix_nonempty'] for z in summary),'tag mismatch',sum(not z['all_tags_accounted'] for z in summary))
for q in ['q029','q009','q052','q183','q252','q025','q061','q150']:print(next(z for z in summary if z['question_id']==q))
