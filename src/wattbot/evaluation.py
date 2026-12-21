"""Post-inference grading boundary. Never imported by inference modules."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pandas as pd

from wattbot.common import file_hash, reference_ids
from wattbot.storage import save
from wattbot.native.benchmark import load_inputs
from wattbot.contracts import ContractError
from wattbot.native.runner import SCORER_SHA


def metric_module(root):
    if file_hash(root/'Score.py')!=SCORER_SHA:
        raise ContractError('Official scorer identity mismatch')
    spec=importlib.util.spec_from_file_location('official_wattbot_score',root/'Score.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.REF_SCORE!='f1':
        raise ContractError('Official citation scoring must be F1')
    return module


def grade_rows(root,gold,predictions,records=None):
    scorer=metric_module(root)
    ids=[g['id'] for g in gold]
    if len(set(ids))!=len(ids) or len(predictions)!=len(ids) or {p['id'] for p in predictions}!=set(ids):
        raise ContractError('Exact unique prediction/solution IDs required')
    by_id={p['id']:p for p in predictions}
    official=scorer.score(pd.DataFrame(gold).copy(),pd.DataFrame(predictions).copy(),'id',verbose=False)
    rows=[]
    for g in gold:
        p=by_id[g['id']]
        bits=scorer.row_bits(g,p)
        _,_,f1=scorer.ref_prf(g['ref_id'],p['ref_id'])
        na=scorer.is_blank(g['answer_value'])
        blank=scorer.is_blank(p['answer_value'])
        record=(records or {}).get(g['id'],{})
        docs={e['doc_id'] for e in record.get('evidence',[])}
        refs=set(reference_ids(g['ref_id']))
        rows.append({'id':g['id'],'value_correct':bool(bits['val']),'citation_f1':f1,
                     'official_row_score':.75*bits['val']+.20*f1+.05*bits['na'],
                     'false_answer':bool(not blank and not bits['val']),
                     'false_answer_on_na':bool(na and not blank),'false_abstention':bool(not na and blank),
                     'retrieved_gold_document_recall':len(refs&docs)/len(refs) if refs else None,
                     'evidence_coverage_note':'Document overlap proxy; does not establish operand/claim support',
                     'verified_slots':len({f['slot'] for f in record.get('proof',{}).get('facts',[])}),
                     'required_slots':len(record.get('plan',{}).get('slots',[])) or None,
                     'elapsed_seconds':record.get('elapsed_seconds'),
                     'diagnosis':'false_abstention' if not na and blank else 'wrong_answer' if not bits['val'] else 'citation_error' if f1<1 else 'pass'})
    return {'official_score':official,'questions':len(rows),
            'answer_correctness':sum(r['value_correct'] for r in rows)/len(rows),
            'citation_f1':sum(r['citation_f1'] for r in rows)/len(rows),
            'false_answers':sum(r['false_answer'] for r in rows),
            'false_answers_on_na':sum(r['false_answer_on_na'] for r in rows),
            'false_abstentions':sum(r['false_abstention'] for r in rows),'per_question':rows}



def evaluate_run(root:Path,benchmark:Path,run:Path):
    questions=load_inputs(root,benchmark)
    ids=[q.id for q in questions]
    cfg=json.loads((run/'configuration.json').read_text(encoding='utf-8'))
    if cfg.get('task')!='development' or cfg['question_ids']!=ids:
        raise ContractError('Development run/benchmark mismatch')
    # Validate all predictions/checkpoints before selecting any development labels.
    from wattbot.native.runner import export
    expected=export(run,ids,cfg['configuration_digest'])
    records={qid:json.loads((run/'questions'/(qid+'.json')).read_text(encoding='utf-8')) for qid in ids}
    path=run/'evaluation.json'
    if path.exists():
        raise ContractError('Evaluation exists; preserve the first evaluation')
    gold=[]
    with (root/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['id'] in ids:
                gold.append({k:r[k] for k in ('id','answer_value','answer_unit','ref_id')})
    results=grade_rows(root,gold,expected,records)
    ledger=json.loads((run/'requests.json').read_text(encoding='utf-8'))
    from decimal import Decimal
    entries=ledger['entries']
    if any(e.get('status')!='completed' or 'actual_cost' not in e for e in entries):
        raise ContractError('Unreconciled request cost/status')
    results.update(actual_api_calls=len(entries)+1,
        actual_cost_dollars=str(sum((Decimal(e['actual_cost']) for e in entries),Decimal(0))),
        actual_request_seconds=sum(e['seconds'] for e in entries),
        configuration_digest=cfg['configuration_digest'],
        note='Working development evaluation; no validation/generalization claim. Document recall is not evidence sufficiency.')
    save(path,results)
    return results
