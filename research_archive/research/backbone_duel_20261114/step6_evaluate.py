"""Post-freeze official scoring and predeclared paired bootstrap; no inference."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT=Path('E:/WattBot2026')
sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.evaluation import grade_rows
from wattbot.storage import save
OUT=ROOT/'outputs/research/backbone_duel_20261114'
RUN=OUT/'confirmation'


def plan():
    target=RUN/'evaluation_plan.json'
    assert not target.exists()
    save(target,{'created_at':datetime.now(timezone.utc).isoformat(),
        'evaluator_sha256':file_hash(Path(__file__)),
        'method':'Paired percentile bootstrap of per-question official-score differences; same sampled question indices for both comparisons.',
        'seed':20261114,'resamples':20000,'interval':[0.025,0.975],
        'selection':'All 18 predeclared question IDs, no replacements/exclusions; official Score.py unchanged.',
        'decision':'Use the rule in protocol.json; no hidden validation claim.'})
    print('Evaluation method frozen without reading confirmation labels.')


def evaluate():
    protocol=json.loads((RUN/'protocol.json').read_text())
    declaration=json.loads((RUN/'evaluation_plan.json').read_text())
    assert declaration['evaluator_sha256']==file_hash(Path(__file__))
    assert json.loads((RUN/'completion.json').read_text())['three_way_complete']
    freeze=json.loads((RUN/'prediction_freeze.json').read_text())
    assert freeze['protocol_sha256']==file_hash(RUN/'protocol.json')
    assert file_hash(ROOT/'Score.py')==protocol['scorer_sha256']
    ids=protocol['question_ids'];candidates=protocol['candidates'];records={}
    for candidate in candidates:
        assert all(file_hash(RUN/p)==h for p,h in freeze['predictions'][candidate].items())
        records[candidate]={q:json.loads((RUN/'live'/candidate/'questions'/(q+'.json')).read_text()) for q in ids}
        assert all(r['mock_inference'] is False and r['status'] in {'answer','abstain'} for r in records[candidate].values())
    # Labels enter only here, after every candidate's complete predictions freeze.
    gold=[]
    for row in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='')):
        if row['id'] not in ids:
            continue
        gold.append({k:row[k] for k in ('id','answer_value','answer_unit','ref_id')})
    results={c:grade_rows(ROOT,gold,[records[c][q]['submission'] for q in ids],records[c]) for c in candidates}
    import numpy as np
    draws=np.random.default_rng(20261114).integers(0,len(ids),size=(20000,len(ids)))
    paired={}
    index={c:{r['id']:r for r in result['per_question']} for c,result in results.items()}
    for other in ['repaired_wattbot','kohaku_source_native']:
        differences=np.array([index['paperqa_source_native'][q]['official_row_score']-index[other][q]['official_row_score'] for q in ids])
        lo,hi=np.quantile(differences[draws].mean(axis=1),[0.025,0.975])
        paired[other]={'mean_difference':float(differences.mean()),'ci95':[float(lo),float(hi)],
            'paperqa_score_wins':int((differences>0).sum()),'ties':int((differences==0).sum()),
            'paperqa_score_losses':int((differences<0).sum())}
    slices={}
    for stratum in sorted(set(protocol['primary_stratum'].values())):
        members=[q for q in ids if protocol['primary_stratum'][q]==stratum]
        slices[stratum]={c:{'n':len(members),
            'official_score':float(np.mean([index[c][q]['official_row_score'] for q in members])),
            'answer_correctness':float(np.mean([index[c][q]['value_correct'] for q in members])),
            'citation_f1':float(np.mean([index[c][q]['citation_f1'] for q in members]))} for c in candidates}
    multi={}
    for flag in ['Quote','Table','Math','Figure','CrossPaper','Reconcile','numeric_unit']:
        members=[q for q in ids if protocol['evidence_flags'][q][flag]]
        if members:
            multi[flag]={c:{'n':len(members),'official_score':float(np.mean([index[c][q]['official_row_score'] for q in members]))} for c in candidates}
    score_gate=all(v['mean_difference']>0 and v['ci95'][0]>0 for v in paired.values())
    correctness_gate=all(results['paperqa_source_native']['answer_correctness']>=results[c]['answer_correctness'] for c in candidates)
    sources_before=json.loads((RUN/'run_configuration.json').read_text())['historical_native_checkpoints']
    assert all(file_hash(OUT/'kohaku_index/documents'/(q+'.json'))==h for q,h in sources_before.items())
    old_freeze=json.loads((OUT/'prediction_freeze.json').read_text())
    assert all(file_hash(OUT/p)==h for hashes in old_freeze['predictions'].values() for p,h in hashes.items())
    budget=SharedBudget.for_workspace(ROOT).receipt()
    entries=json.loads((ROOT/'outputs/research/backbone_api_budget/global_budget.json').read_text())['entries']
    costs={}
    for candidate in candidates:
        es=[e for e in entries if e['candidate']==candidate and e['question_id'] in ids]
        assert all(e['status']=='completed' for e in es)
        costs[candidate]={'calls':len(es),'actual_dollars':str(sum((Decimal(e['actual_cost']) for e in es),Decimal(0)))}
    result={'created_at':datetime.now(timezone.utc).isoformat(),'question_ids':ids,
        'three_way_complete':True,'candidates':results,'paired_paperqa_differences':paired,
        'primary_strata':slices,'multi_label_slices':multi,'costs':costs,'global_budget':budget,
        'statistical_gates':{'paired_score_ci_gate':score_gate,'answer_correctness_gate':correctness_gate},
        'native_checkpoints_and_historical_predictions_unchanged':True,
        'interpretation':'Statistical gate is necessary but task-adapter/fidelity review is also required by the predeclared decision rule. No validation/generalization claim.'}
    target=RUN/'paired_evaluation.json';assert not target.exists()
    save(target,result)
    rows=[]
    for q in ids:
        for c in candidates:
            rows.append({'question_id':q,'primary_stratum':protocol['primary_stratum'][q],
                'candidate':c,'answer_value':records[c][q]['submission']['answer_value'],
                'status':records[c][q]['status'],'value_correct':index[c][q]['value_correct'],
                'citation_f1':index[c][q]['citation_f1'],'official_row_score':index[c][q]['official_row_score'],
                'diagnosis':index[c][q]['diagnosis']})
    with (RUN/'per_question_results.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps({c:{k:v for k,v in x.items() if k!='per_question'} for c,x in results.items()},indent=2))
    print('PAIRED',json.dumps(paired));print('BUDGET',json.dumps(budget))


if __name__=='__main__':
    if sys.argv[1]=='plan':plan()
    elif sys.argv[1]=='evaluate':evaluate()
