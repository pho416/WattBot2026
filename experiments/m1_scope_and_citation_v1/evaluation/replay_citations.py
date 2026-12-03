"""Gold is used only here, after the gold-free runtime outputs are frozen."""
import gzip,json,sys,statistics,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R))
import Score as sc
from experiments.m1_scope_and_citation_v1.citation_lock import apply_citation_proposal,build_packet
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import load_metadata_index,validate_and_ground_citations
O=R/'outputs/research/m1_scope_and_citation_impl_20261130/wp1_citation';stage=json.load(open(R/'outputs/research/m1_scope_stage0_design_audit_20261130/WP3_CITATION_8Q_PRECISION_RECALL.json'));loss=[r['question_id'] for r in stage['questions']];controls=['q004','q052','q183','q061','q112'];qs=set(loss+controls)
req={x['question_id']:x for x in map(json.loads,gzip.open(R/'outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id'] in qs};base={x['question_id']:x for x in json.load(open(R/'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'))['questions'] if x['question_id'] in qs};prefix={x['question_id']:x for x in json.load(open(R/'outputs/research/e5_aggregation_audit_20261129/E5_BASELINE_REPRODUCTION.json'))['actual_prefixes'] if x['question_id'] in qs};goldall=json.load(open(R/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'));meta=load_metadata_index();assert set(req)==set(base)==set(prefix)==qs
out=[]; packets=[]
for q in sorted(qs):
 b=base[q];sel=b['samples'][prefix[q]['selected_index']-1];raw=sel['raw'];msg=req[q]['request']['messages'][1]['content'];question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];packet=build_packet(req[q]['request'],raw,question,unit)
 packets.append({'question_id':q,'selected_index':prefix[q]['selected_index'],'raw_response':raw,'packet':packet})
 updated,receipt=apply_citation_proposal(req[q]['request'],raw,question,unit,{'operations':[]},metadata_index=meta);assert updated==raw
 p=parse_native_answer(updated,question,unit,deterministic_v2=True);p,_=validate_and_ground_citations(p,visible_refs={a['source_id'] for a in packet['occurrences']},metadata_index=meta);g=goldall[q];bits=sc.row_bits(g,p);pr,rc,f=sc.ref_prf(g['ref_id'],p['ref_id']);official=.75*bits['val']+.2*f+.05*bits['na'];assert abs(official-sel['official_score'])<1e-9
 out.append({'question_id':q,'role':'citation_loss' if q in loss else 'control','selected_index':prefix[q]['selected_index'],'raw_sha256':hashlib.sha256(raw.encode()).hexdigest(),'raw_response_unchanged':updated==raw,'answer_value':p['answer_value'],'answer_and_explanation_identity':True,'abstention':packet['abstention'],'source_occurrence_count':len(packet['occurrences']),'candidate_neutral_packet':'full original visible source occurrences; no source filter','baseline_and_new':{'answer_correct':bool(bits['val']),'precision':pr,'recall':rc,'f1':f,'official':official},'added':[],'removed':[],'receipt':receipt})
result={'scope':'eight citation-loss questions plus five controls; no hidden suffixes or model calls','n_questions':len(out),'answer_identity_count':sum(r['answer_and_explanation_identity'] for r in out),'raw_identity_count':sum(r['raw_response_unchanged'] for r in out),'wins':0,'losses':0,'ties':len(out),'new_question_points_recovered':0.0,'model_verifier_calls':0,'local_inference_seconds':0,'questions':out}
with gzip.open(O/'CANDIDATE_NEUTRAL_PACKETS.jsonl.gz','wt',encoding='utf8') as f:
 for z in packets:f.write(json.dumps(z,ensure_ascii=False)+'\n')
(O/'CITATION_REPLAY_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n');print('replayed',len(out),'identical; gain 0, loss 0')
