"""Exploratory replay only; no inference, no gold-guided candidate selection."""
import json,gzip,re,sys,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT));import Score as sc
P=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127'; O=ROOT/'outputs/research/cp_offline_review_20261128'

def ref_list(v):
 return [] if sc.is_blank(v) else list(dict.fromkeys(sc.canon_refs(v)))
def row_score(g,v,refs):
 vref=repr(refs) if refs else 'is_blank'; sub={'answer_value':v,'answer_unit':g['answer_unit'],'ref_id':vref};bits=sc.row_bits(g,sub); pr,rec,f=sc.ref_prf(g['ref_id'],vref)
 return {'value_correct':bool(bits['val']),'citation_precision':pr,'citation_recall':rec,'citation_f1':f,'score':.75*bool(bits['val'])+.20*f+.05*bool(bits['na'])}
def aggregate(rows,key):
 n=len(rows); metrics=['value_correct','citation_precision','citation_recall','citation_f1','score'];return {m:sum(float(r[key][m]) for r in rows)/n for m in metrics}|{'n':n}
def main():
 gold=json.load(open(O/'gold_exposed_60.json'))
 matched=json.load(open(P/'CP_60Q_WAFER_COMPAT_RESULTS.json'))['pairs'];manifest=json.load(open(P/'CP_60Q_WAFER_COMPAT_RUN_MANIFEST.json'))
 needed={r['effective_sha256'] for r in manifest['rows'] if r['arm']=='cp'};bodies={}
 with gzip.open(P/'CP_60Q_WAFER_REQUESTS.jsonl.gz','rt') as f:
  for line in f:
   d=json.loads(line)
   if d['effective_sha256'] in needed:bodies[d['effective_sha256']]=d['request']
 assert len(bodies)==len(needed)
 mapping={r['question_id']:r['effective_sha256'] for r in manifest['rows'] if r['arm']=='cp'};citation=[]
 for p in matched:
  q=p['question_id'];g=gold[q]; cp=p['cp'];b=p['baseline'];v=cp['answer_value'];cr=ref_list(cp['ref_id']);br=ref_list(b['ref_id']);body=bodies[mapping[q]];message=body['messages'][1]['content'];visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',message))
  # No abstention rewriting; union only references already cited by either arm and visible to CP.
  merged=cr if sc.is_blank(v) else list(dict.fromkeys(cr+[r for r in br if r in visible]));before=row_score(g,v,cr);after=row_score(g,v,merged)
  citation.append({'qid':q,'answer_value_before':v,'answer_value_after':v,'cp_refs':cr,'baseline_refs':br,'union_refs':merged,'baseline_refs_missing_from_cp_context':[r for r in br if r not in visible],'before':before,'after':after,'delta':after['score']-before['score']})
 # Three exact pinned responses: earliest saved historical + both new replicates, deterministic ordering.
 st=json.load(open(ROOT/'outputs/research/cp_native_stability_20261128/NATIVE_STABILITY_EXPERIMENT_RESULTS.json'))['questions'];ensemble=[]
 for q,v in st.items():
  exact=[o for o in v['observations'] if o['request_kind']=='pinned'];hist=sorted((o for o in exact if o['provenance']=='historical_exact'),key=lambda x:(x['source'],x['line']));new=sorted((o for o in exact if o['provenance']=='new_exact'),key=lambda x:x['replicate']);assert hist and len(new)==2
  chosen=[hist[0],*new];assert len({o['request_sha256'] for o in chosen})==1
  counts=collections.Counter(o['answer_value'] for o in chosen);n=max(counts.values());winners={k for k,c in counts.items() if c==n};winner=next(o for o in chosen if o['answer_value'] in winners);base=chosen[0];g=gold[q]
  before=row_score(g,base['answer_value'],base['citations']);after=row_score(g,winner['answer_value'],winner['citations']);ensemble.append({'qid':q,'request_sha256':winner['request_sha256'],'candidate_values':[o['answer_value'] for o in chosen],'candidate_sources':[o.get('source',f"new_replicate_{o.get('replicate')}") for o in chosen],'tie':len(winners)>1,'chosen_index':chosen.index(winner),'baseline_value':base['answer_value'],'selected_value':winner['answer_value'],'baseline_refs':base['citations'],'selected_refs':winner['citations'],'before':before,'after':after,'delta':after['score']-before['score']})
 result={'citation_policy':'union B + CP predicted citations, keep CP answer fixed, filter union to CP-visible IDs, preserve NA', 'citation_rows':citation,'citation_summary':{'before':aggregate(citation,'before'),'after':aggregate(citation,'after'),'wins':sum(r['delta']>1e-12 for r in citation),'losses':sum(r['delta']< -1e-12 for r in citation),'ties':sum(abs(r['delta'])<=1e-12 for r in citation),'changed_citation_sets':sum(set(r['cp_refs'])!=set(r['union_refs']) for r in citation)},'ensemble_policy':'three exact pinned bodies: first historical by source+line, two new reps; exact answer majority, 3-way ties choose first; preserve chosen response citations','ensemble_rows':ensemble,'ensemble_summary':{'before':aggregate(ensemble,'before'),'after':aggregate(ensemble,'after'),'wins':sum(r['delta']>1e-12 for r in ensemble),'losses':sum(r['delta']< -1e-12 for r in ensemble),'ties':sum(abs(r['delta'])<=1e-12 for r in ensemble),'answer_ties':sum(r['tie'] for r in ensemble)},'notes':['Exploratory after observing historical studies; no predictive validation, gold used only after selection for scoring.','Citation reference F1 is not source entailment.','Prior 58-case observational mapper replay and six synthetic controls are not repeated.'],'paid_calls':0}
 O.mkdir(parents=True,exist_ok=True);(O/'OFFLINE_REPLAY_RESULTS.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');print(json.dumps({'citation':result['citation_summary'],'ensemble':result['ensemble_summary']},indent=2))
if __name__=='__main__':main()
