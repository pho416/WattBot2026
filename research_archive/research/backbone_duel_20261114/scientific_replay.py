"""Offline interpretation of preserved paid proofs after an adapter correction.

This is not new end-to-end inference or independent validation. No API is called.
"""
import csv
import json
from pathlib import Path
import sys
ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
from wattbot.common import file_hash
from wattbot.contracts import ContractError,EvidenceError,Question
from wattbot.corpus import Corpus
from wattbot.evaluation import grade_rows
from wattbot.scientific import evaluate_proof,native_packets
from wattbot.storage import save
OUT=ROOT/'outputs/research/backbone_duel_20261114';SOURCE=OUT/'answer_head';RUN=SOURCE/'adapter_replay'

def run():
    assert not RUN.exists();RUN.mkdir();(RUN/'questions').mkdir()
    from scientific_comparison import controls
    questions,native,_=controls();corpus=Corpus.load(ROOT)
    frozen=json.loads((SOURCE/'prediction_freeze.json').read_text());records={}
    for q in questions:
        path=SOURCE/'questions'/(q.id+'.json');assert file_hash(path)==frozen['predictions'][q.id]
        original=json.loads(path.read_text());packets=native_packets(native[q.id],corpus);proof=None;errors=[]
        for i,attempt in enumerate(original['proof_attempts']):
            try:proof=evaluate_proof(attempt['raw_proof'],q,packets)
            except (ContractError,EvidenceError,KeyError,ValueError,TypeError,AttributeError) as exc:errors.append(str(exc));continue
            if proof is not None:break
        record={'id':q.id,'status':native[q.id]['status'],'submission':native[q.id]['submission'],
            'interpretation':'Offline corrected-adapter replay of actual paid model responses; not new inference',
            'source_checkpoint_sha256':file_hash(path),'paid_calls':0,'replay_errors':errors}
        if proof is not None:record.update(proof=proof,submission=proof['submission'],status=proof['status'],selected_original_attempt=i+1)
        records[q.id]=record;save(RUN/'questions'/(q.id+'.json'),record)
    save(RUN/'prediction_freeze.json',{'predictions':{q:file_hash(RUN/'questions'/(q+'.json')) for q in records},
        'corrected_source_sha256':file_hash(ROOT/'wattbot/scientific.py'),'original_paid_prediction_freeze_sha256':file_hash(SOURCE/'prediction_freeze.json')})
    grade()

def grade():
    assert not (RUN/'evaluation.json').exists()
    from scientific_comparison import controls
    _,native,_=controls()
    frozen=json.loads((RUN/'prediction_freeze.json').read_text())
    records={q:json.loads((RUN/'questions'/(q+'.json')).read_text()) for q,h in frozen['predictions'].items()}
    assert all(file_hash(RUN/'questions'/(q+'.json'))==h for q,h in frozen['predictions'].items())
    ids=set(records);gold=[]
    for row in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='')):
        if row['id'] in ids:gold.append({k:row[k] for k in ('id','answer_value','answer_unit','ref_id')})
    # The common diagnostic expects baseline slot proofs. Preserve our distinct
    # proof schema in its artifact, and supply source-neutral records to grading.
    scores={name:grade_rows(ROOT,gold,[r['submission'] for r in rows.values()],
        {q:{k:v for k,v in r.items() if k!='proof'} for q,r in rows.items()}) for name,rows in [('native',native),('corrected_replay',records)]}
    old={x['id']:x for x in scores['native']['per_question']};new={x['id']:x for x in scores['corrected_replay']['per_question']}
    result={'scores':scores,'regressions':[q for q in ids if old[q]['value_correct'] and not new[q]['value_correct']],
        'paid_calls':0,'independent_validation':False,'new_end_to_end_inference':False}
    save(RUN/'evaluation.json',result)
    print(json.dumps({k:{a:b for a,b in v.items() if a!='per_question'} for k,v in scores.items()},indent=2));print('REGRESSIONS',result['regressions'])
    for q,r in records.items():print(q,'verified',bool(r.get('proof')),'correct',new[q]['value_correct'],'value',r['submission']['answer_value'],'errors',r['replay_errors'][-1:])

if __name__=='__main__':
    grade() if '--grade-only' in sys.argv else run()
