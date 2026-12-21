"""Grading-only process: select allowed IDs before reading label fields."""
import csv
from decimal import Decimal
import importlib.util
import json
from pathlib import Path

import pandas as pd
from wattbot.common import file_hash
from wattbot.scientific_run import read
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    approval=read(OUT/'authorization.json')
    ids=approval['question_ids']
    split=read(ROOT/'data/splits/retrieval_seed2026.json')
    lock=read(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert set(ids)<=set(split['development'])-set(lock['question_ids'])
    assert not set(ids)&set(split['validation'])
    baseline=read(OUT/'ledger_before.json')
    ledger=read(ROOT/'outputs/research/backbone_api_budget/global_budget.json')
    assert ledger['entries'][:len(baseline['entries'])]==baseline['entries']
    fresh=ledger['entries'][len(baseline['entries']):]
    assert len(fresh)<=12 and sum((Decimal(entry['reservation_dollars']) for entry in fresh),Decimal(0))<=Decimal('.30')
    labels={}
    with (ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            if row['id'] not in ids:
                continue
            labels[row['id']]=row
    assert set(labels)==set(ids)
    spec=importlib.util.spec_from_file_location('official_pilot_scorer',ROOT/'Score.py')
    scorer=importlib.util.module_from_spec(spec);spec.loader.exec_module(scorer)
    rows=[];metrics={};paired={};predictions={}
    for arm in ['B','C']:
        outputs=[];selected=[]
        for identifier in ids:
            path=OUT/'predictions'/arm/f'{identifier}.json'
            if not path.exists():continue
            result=read(path);sub=result['submission']
            bits=scorer.row_bits(labels[identifier],sub)
            precision,recall,f1=scorer.ref_prf(labels[identifier]['ref_id'],sub['ref_id'])
            entries=[entry for entry in fresh if entry['candidate']==f'round2b_paired_pilot_{arm}' and entry['question_id']==identifier]
            rows.append({'id':identifier,'arm':arm,'answer_value':sub['answer_value'],'ref_id':sub['ref_id'],
                'value_correct':bool(bits['val']),'citation_precision':precision,'citation_recall':recall,'citation_f1':f1,
                'official_score':scorer.score(pd.DataFrame([labels[identifier]]),pd.DataFrame([sub]),'id',verbose=False),
                'abstained':sub['answer_value']=='is_blank','requests':len(entries),
                'prompt_tokens':sum(entry.get('usage',{}).get('prompt_tokens',0) for entry in entries),
                'completion_tokens':sum(entry.get('usage',{}).get('completion_tokens',0) for entry in entries),
                'actual_cost':str(sum((Decimal(entry.get('actual_cost',0)) for entry in entries),Decimal(0))),
                'api_seconds':sum(entry.get('seconds',0) for entry in entries),
                'resumed_checkpoint_wall_seconds':result['elapsed_seconds'],
                'kind':'real new inference on exposed frozen native controls; not independent validation'})
            predictions[(identifier,arm)]=rows[-1]
            outputs.append(sub);selected.append(labels[identifier])
        if outputs:
            cohort=[row for row in rows if row['arm']==arm]
            metrics[arm]={'n':len(cohort),'correct':sum(row['value_correct'] for row in cohort),
                'official_score':scorer.score(pd.DataFrame(selected),pd.DataFrame(outputs),'id',verbose=False),
                'citation_f1':sum(row['citation_f1'] for row in cohort)/len(cohort),
                'abstentions':sum(row['abstained'] for row in cohort)}
    for identifier in ids:
        left=predictions.get((identifier,'B'));right=predictions.get((identifier,'C'))
        if not left or not right:
            paired[identifier]={'outcome':'incomplete_pair'};continue
        paired[identifier]={'outcome':'C_win' if right['value_correct']>left['value_correct'] else 'C_loss' if right['value_correct']<left['value_correct'] else 'correctness_unchanged',
            'score_delta':right['official_score']-left['official_score'],
            'value_changed':left['answer_value']!=right['answer_value'],
            'citation_changed':left['ref_id']!=right['ref_id']}
    with (OUT/'PAIRED_EVALUATION.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,list(rows[0]) if rows else ['id','arm']);writer.writeheader();writer.writerows(rows)
    result={'metrics':metrics,'pairs':paired,'new_requests':len(fresh),
        'new_actual_cost':str(sum((Decimal(entry.get('actual_cost',0)) for entry in fresh),Decimal(0))),
        'new_conservative_exposure':str(sum((Decimal(entry['reservation_dollars']) for entry in fresh),Decimal(0))),
        'working_cap':'0.30','reserve':'0.05','total_cap':'0.35',
        'remaining_total_conservative_allowance':str(Decimal('.35')-sum((Decimal(entry['reservation_dollars']) for entry in fresh),Decimal(0))),
        'statuses':[entry['status'] for entry in fresh],
        'source_score_sha256':file_hash(ROOT/'Score.py'),
        'protected_labels_used':False,'independent_validation':False,'fresh_native_generation':False}
    save(OUT/'PILOT_RESULTS.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
