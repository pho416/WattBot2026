"""Grade frozen actual model predictions on only the three permitted exposed IDs."""
from pathlib import Path
from decimal import Decimal
import json,csv,sys,importlib.util
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from wattbot.common import file_hash
from wattbot.storage import save
IDS=['q222','q243','q133'];ARMS=['CONTROL','CANDIDATE']
def read(p):return json.loads(p.read_text())

def main():
    frozen=read(OUT/'prediction_freeze.json')
    for key,sha in frozen['predictions'].items():
        arm=key.split('/')[1];identifier=key.split('/')[0]
        assert file_hash(OUT/'predictions'/arm/(identifier+'.json'))==sha
    split=read(ROOT/'data/splits/retrieval_seed2026.json');lock=read(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert set(IDS)<=set(split['development'])-set(lock['question_ids']) and not set(IDS)&set(split['validation'])
    labels={}
    with (ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='') as stream:
      for row in csv.DictReader(stream):
        if row['id'] not in IDS:continue
        labels[row['id']]={k:row[k] for k in ['id','answer_value','answer_unit','ref_id']}
    assert set(labels)==set(IDS)
    import pandas as pd
    spec=importlib.util.spec_from_file_location('round2e2_unchanged_official_score',ROOT/'Score.py')
    scorer=importlib.util.module_from_spec(spec);spec.loader.exec_module(scorer)
    rows=[];metrics={};details={}
    fresh=frozen['fresh_entries']
    for arm in ARMS:
      outputs=[]
      for identifier in IDS:
        record=read(OUT/'predictions'/arm/(identifier+'.json'));sub=record['submission']
        bits=scorer.row_bits(labels[identifier],sub);precision,recall,f1=scorer.ref_prf(labels[identifier]['ref_id'],sub['ref_id'])
        es=[e for e in fresh if e['candidate']=='round2e2_paid_pilot_'+arm and e['question_id']==identifier]
        cache=[]
        for e in es:
          usage=e.get('usage',{});cache.append({'request_number':e['number'],'usage':usage})
        accepted=record.get('verification') not in ['unverified_native_fallback','rejected_model_proof'] and record['status']!='unresolved'
        facts=record.get('facts',[])
        selection=[{'fact_id':f['id'],'doc_id':f['doc_id'],'page':f['page'],'value':f.get('value'),'unit':f.get('unit'),
          'raw_cell':f.get('cell_binding',{}).get('original_cell_quote'),'row_key':f.get('cell_binding',{}).get('original_row_label'),
          'header':f.get('cell_binding',{}).get('original_column_header'),'annotation':f.get('cell_binding',{}).get('numeric_annotation')} for f in facts]
        genuine=accepted and {'1247.61','50.5'}<={f.get('value') for f in facts if f.get('doc_id')=='gao2025'}
        rows.append({'id':identifier,'arm':arm,'answer_value':sub['answer_value'],'ref_id':sub['ref_id'],
          'value_correct':bool(bits['val']),'citation_precision':precision,'citation_recall':recall,'citation_f1':f1,
          'official_score':scorer.score(pd.DataFrame([labels[identifier]]),pd.DataFrame([sub]),'id',verbose=False),
          'status':record['status'],'verification':record.get('verification'),'accepted_generated_proof':accepted,
          'native_fallback':record.get('verification')=='unverified_native_fallback','abstained_or_unresolved':sub['answer_value']=='is_blank',
          'genuine_gao_operands':genuine,'new_physical_requests':len(es),
          'prompt_tokens':sum(e.get('usage',{}).get('prompt_tokens',0) for e in es),
          'completion_tokens':sum(e.get('usage',{}).get('completion_tokens',0) for e in es),
          'cached_tokens':sum(e.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens',0) for e in es),
          'actual_cost':str(sum((Decimal(e.get('actual_cost',0)) for e in es),Decimal(0))),
          'api_seconds':sum(e.get('seconds',0) for e in es)})
        details[identifier+'/'+arm]={'source_fact_selection':selection,'usage_by_request':cache,
          'proof_attempts':record.get('proof_attempts'), 'rejection':record.get('rejection'),
          'operand_binding_verification':record.get('operand_binding_verification')}
        outputs.append(sub)
      cohort=[r for r in rows if r['arm']==arm]
      metrics[arm]={'questions':3,'correct':sum(r['value_correct'] for r in cohort),'answer_correctness':sum(r['value_correct'] for r in cohort)/3,
        'citation_f1':sum(r['citation_f1'] for r in cohort)/3,
        'official_wattbot_score':scorer.score(pd.DataFrame([labels[i] for i in IDS]),pd.DataFrame(outputs),'id',verbose=False),
        'native_fallbacks':sum(r['native_fallback'] for r in cohort),'unresolved_or_abstained':sum(r['abstained_or_unresolved'] for r in cohort)}
    pairs={}
    for i in IDS:
      a,b=[next(r for r in rows if r['id']==i and r['arm']==arm) for arm in ARMS]
      pairs[i]={'outcome':'candidate_win' if b['value_correct']>a['value_correct'] else 'candidate_loss' if b['value_correct']<a['value_correct'] else 'unchanged_correctness',
        'control_correct':a['value_correct'],'candidate_correct':b['value_correct'],'score_delta':b['official_score']-a['official_score'],
        'citation_f1_delta':b['citation_f1']-a['citation_f1'],'answer_changed':a['answer_value']!=b['answer_value']}
    with (OUT/'PAIRED_EVALUATION.csv').open('w',newline='') as stream:
      writer=csv.DictWriter(stream,list(rows[0]));writer.writeheader();writer.writerows(rows)
    save(OUT/'MODEL_SELECTION_AND_USAGE.json',details)
    improve=metrics['CANDIDATE']['correct']>metrics['CONTROL']['correct'] or metrics['CANDIDATE']['citation_f1']>metrics['CONTROL']['citation_f1']
    regressions=[i for i,p in pairs.items() if p['outcome']=='candidate_loss' or p['citation_f1_delta']<0]
    result={'metrics':metrics,'pairs':pairs,'per_question':rows,'new_physical_requests':frozen['new_physical_requests'],
      'actual_cost':frozen['actual_cost'],'conservative_exposure':frozen['conservative_exposure'],'working_ceiling':'0.20','reserve':'0.05','total_allocation':'0.25',
      'decision':'NEXT_CONTROLLED_VALIDATION' if improve and not regressions else 'HOLD','regressions':regressions,
      'official_scorer_sha256':file_hash(ROOT/'Score.py'),'real_fresh_proof_head_inference':True,'fresh_end_to_end_RAG':False,
      'protected_or_hidden_labels_read':False,'independent_validation':False}
    save(OUT/'PILOT_RESULTS.json',result)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
