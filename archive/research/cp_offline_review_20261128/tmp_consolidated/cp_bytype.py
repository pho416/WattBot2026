import json,collections,math
import Score as s
G=json.load(open('/tmp/cp_vn_report_data.json'))['gold'];R=json.load(open('outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_COMPAT_RESULTS.json'))['pairs']
def kind(g):
 v=g['answer_value'].strip()
 if s.is_blank(v):return 'NA'
 if g['question'].lower().lstrip().startswith('true or false') and v in ('0','1'):return 'boolean'
 t=s.listish_kind(v)
 if t=='range':return 'range'
 if t=='list':return 'list'
 try:float(v);return 'số scalar'
 except ValueError:return 'category'
def calc(rs,arm):
 vals=[];f=[];acc=0
 for r in rs:
  q=r['question_id'];g=G[q];x=r[arm];bits=s.row_bits(g,{'answer_value':x['answer_value'],'answer_unit':g['answer_unit'],'ref_id':x['ref_id']});pr,rec,f1=s.ref_prf(g['ref_id'],x['ref_id']);acc+=int(bits['val']);f.append(f1);vals.append(.75*bits['val']+.2*f1+.05*bits['na'])
 return {'n':len(rs),'correct':acc,'answer_accuracy':acc/len(rs),'citation_f1':sum(f)/len(rs),'score_f1':sum(vals)/len(rs)}
for typ in sorted({kind(g) for g in G.values()}):
 subset=[r for r in R if kind(G[r['question_id']])==typ];print(typ,'baseline',calc(subset,'baseline'),'cp',calc(subset,'cp'))
subset=[r for r in R if G[r['question_id']]['CrossPaper']=='1'];print('crosspaper_all',calc(subset,'cp'),[x['question_id'] for x in subset]);subset=[r for r in subset if kind(G[r['question_id']]) in ('số scalar','range','list')];print('crosspaper_numeric',calc(subset,'cp'),[x['question_id'] for x in subset]);open('/tmp/cp_types.json','w').write(json.dumps({typ:{a:calc([r for r in R if kind(G[r['question_id']])==typ],a) for a in ['baseline','cp']} for typ in sorted({kind(g) for g in G.values()})},indent=2))
