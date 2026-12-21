import gzip,hashlib,json,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[3];P=R/'outputs/research';O=Path(__file__).parent;sys.path[:0]=[str(R),str(P/'qwen_continuous_signal_audit_20261129')]
from offline_policy import _parse_main
qs=['q009','q029','q025','q004','q052','q183','q176'];frozen={x['question_id']:x for x in map(json.loads,gzip.open(P/'cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs};assert len(frozen)==7
b={};question={}
for q in qs:
 s=frozen[q]['request']['messages'][1]['content'];a,z,c,p,bl,gap=_parse_main(s);b[q]=[x+y for x,y in zip(bl,gap)];question[q]=s.split('Question: ')[1].split('\n\nContext:')[0]
 if q=='q176':
  tail=s[z:];m=re.search(r'limited\s+availability\s+of\s+this\s+data',tail,re.I);assert m;start=tail.rfind('[ref_id=',0,m.start());end=tail.find('[/ref_id=ebert2024]',m.end());assert start>=0 and end>=0;protected=tail[start:end+len('[/ref_id=ebert2024]')]
row=next(x['evidence_text'] for x in json.load(open(P/'cp_transfer_audit_20261129/WP2_SPAN_COHORT.json'))['pairs'] if x['pair_id']=='q029_table_row0');assert row in b['q029'][98]
# Manually fixed controlled examples, labels are held out from model inputs; C/alternative labels are descriptive not assumed scientifically wrong.
items={'q009':{'num':b['q009'][31],'decoy':b['q009'][48],'den':b['q009'][28],'alternate':b['q009'][25]},'q029':{'num':row,'decoy':b['q029'][52],'den':b['q029'][2],'alternate':b['q029'][91]},'q025':{'num':b['q025'][0],'decoy':b['q025'][14],'den':b['q025'][14],'altcontext':b['q025'][15]},'q004':{'num':b['q004'][38],'decoy':b['q004'][30],'den':b['q004'][0]},'q052':{'num':b['q052'][9],'decoy':b['q052'][23],'den':b['q052'][5],'altcontext':b['q052'][31]},'q183':{'num':b['q183'][4],'decoy':b['q183'][10],'den':b['q183'][3],'altcontext':b['q183'][2]},'q176':{'num':protected,'decoy':b['q176'][8],'den':b['q176'][8],'altcontext':b['q176'][22]}}
pairs={'q009':(('num','den'),('num','decoy')),'q029':(('num','den'),('num','decoy')),'q025':(('num','den'),('decoy','altcontext')),'q004':(('num','den'),('num','decoy')),'q052':(('num','den'),('decoy','altcontext')),'q183':(('num','den'),('decoy','altcontext')),'q176':(('num','den'),('decoy','altcontext'))}
instructions={'B':'Determine whether this evidence directly supplies a fact, operand, definition, or qualifier needed to answer the question. Distinguish the requested measurement and scope from related but different quantities. Answer yes only when the evidence directly supports a needed requirement.','C':'Determine whether the two supplied passages together provide sufficient compatible evidence to answer the question, respecting all requested measurements, scope, units and qualifiers. Answer yes only if the combined evidence is sufficient; do not assume missing facts.'}
tasks=[];labels=[]
for q in qs:
 for side in ('num','decoy'):
  tasks.append({'id':f'{q}:B:{side}','formulation':'B','question':question[q],'documents':[items[q][side]]});labels.append({'id':f'{q}:B:{side}','case':q,'relation':'requested_fact' if side=='num' else 'related_or_competing','scoring_scope':'relative comparison, source-grounded annotations may be gold-exposed'})
# No novelty bonus for mixed sources: two directions and explicit redundant/same-source controls.
for q in qs:
 for typ,ids in zip(('complete','comparison'),pairs[q]):
  for rev in (False,True):
   docs=[items[q][x] for x in ids];docs=docs[::-1] if rev else docs;name=f'{q}:C:{typ}:{"reverse" if rev else "forward"}';tasks.append({'id':name,'formulation':'C','question':question[q],'documents':docs});labels.append({'id':name,'case':q,'relation':typ,'comparison_note':'comparison is incomplete or different question scope; not necessarily scientifically wrong'})
# Alternate scientifically plausible scope and redundant same-source/role controls, both orders.
extra={'q009':{'alternate':[items['q009']['num'],items['q009']['alternate']],'redundant':[items['q009']['num'],b['q009'][0]]},'q029':{'alternate':[items['q029']['alternate'],items['q029']['den']],'redundant':[items['q029']['num'],b['q029'][59]]}}
for q,groups in extra.items():
 for typ,docs in groups.items():
  for rev in (False,True):
   name=f'{q}:C:{typ}:{"reverse" if rev else "forward"}';tasks.append({'id':name,'formulation':'C','question':question[q],'documents':docs[::-1] if rev else docs});labels.append({'id':name,'case':q,'relation':typ,'comparison_note':'alternative source scope may be scientifically defensible; redundant set lacks a complementary requirement'})
# Protected q176 baseline is not in existing main-block cache; get generic separately.
tasks.append({'id':'q176:A:num','formulation':'A','question':question['q176'],'documents':[protected]})
inputs={'cohort':qs,'inference_contract':'Each model call receives only the original question, universal formulation instruction and the literal document(s); no labels, question IDs, gold answers, annotations, previous model outcomes or source-selection rules.','instructions':instructions|{'A':"Retrieve documents relevant to the user's question."},'tasks':tasks,'checkpoint':'4bd860ac4f15ad1897a214615cccc700f8f71818','local_inference_budget_seconds':1800,'actual_context_candidate_universe':'all fixed original evidence blocks; controlled labels not used as localization candidates','notes':'q176 protected passage is scored in place for analysis only; do not promote; cached pointwise has full 612 main blocks for other 6 questions and q176 main'}
(O/'FROZEN_MODEL_INPUTS.json').write_text(json.dumps(inputs,indent=2,ensure_ascii=False)+'\n');(O/'EVALUATION_LABELS.json').write_text(json.dumps(labels,indent=2)+'\n');print('cohort',qs,'controlled B',14,'C both orders',36,'generic protected',1,'tasks',len(tasks));print('input sha',hashlib.sha256((O/'FROZEN_MODEL_INPUTS.json').read_bytes()).hexdigest())
