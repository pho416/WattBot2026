import gzip,json,re,sys
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT));import Score as sc
p=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127'; res=json.loads((p/'CP_60Q_WAFER_COMPAT_RESULTS.json').read_text());man=json.loads((p/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json').read_text());gold=json.load(open('/tmp/cp_vn_report_data.json'))['gold'];rows={r['question_id']:r for r in res['pairs']};cf={q for q,r in rows.items() if r['cp']['citation_f1']<1};bf={q for q,r in rows.items() if r['baseline']['citation_f1']<1};wf={q for q,r in rows.items() if not r['cp']['answer_correct']};selected=cf|bf|wf
sha={(x['question_id'],x['arm']):x['effective_sha256'] for x in man['rows']};wanted={sha[q,arm] for q in selected for arm in ('cp','baseline')};req={}
with gzip.open(p/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
 for line in f:
  r=json.loads(line)
  if r['effective_sha256'] in wanted:req[r['effective_sha256']]=r['request']
assert len(req)==len(wanted)
result=[]
for q in sorted(selected):
 g=gold[q];gr=[] if sc.is_blank(g['ref_id']) else list(dict.fromkeys(sc.canon_refs(g['ref_id'])));out={'qid':q,'gold_refs':gr,'gold_value':g['answer_value'],'question':g['question'],'gold_answer':g['answer'],'cp_failure_f1':q in cf,'baseline_failure_f1':q in bf,'cp_failure_value':q in wf}
 for arm in ('cp','baseline'):
  x=req[sha[q,arm]];text='\n'.join(m['content'] for m in x['messages'] if isinstance(m.get('content'),str)); docs=list(dict.fromkeys(s.lower() for s in re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]',text)));pred=[] if sc.is_blank(rows[q][arm]['ref_id']) else list(dict.fromkeys(sc.canon_refs(rows[q][arm]['ref_id'])));out[arm]={'docs':docs,'gold_ranks':{d:(docs.index(d)+1 if d in docs else None) for d in gr},'pred_refs':pred,'f1':rows[q][arm]['citation_f1'],'value':rows[q][arm]['answer_value'],'request_sha256':sha[q,arm]}
 result.append(out)
print('CP bad f1',len(cf),'baseline bad f1',len(bf),'union',len(cf|bf),'CP wrong',len(wf),'combined',len(selected))
for r in result:
 print(r['qid'],'CP',r['cp']['gold_ranks'],'pred',r['cp']['pred_refs'],'n',len(r['cp']['docs']),'B',r['baseline']['gold_ranks'])
for q in ['q009','q029','q052','q183','q176']:
 print('\n',q,'Q:',gold[q]['question'],'GOLD:',gold[q]['answer_value'],'ANSWER:',gold[q]['answer'])
Path('/tmp/cp_context_extract.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
