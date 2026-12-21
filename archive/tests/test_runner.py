"""Runner/CLI isolation tests. Fake transport is never accuracy evidence."""
from dataclasses import asdict
import csv
import json
from pathlib import Path

import pytest
import wattbot_research.cli as cli; from wattbot.native import runner
from wattbot.native.benchmark import load_inputs, eligible
from wattbot.common import digest, write_csv
from wattbot.contracts import ContractError, Question
from wattbot.generation.reservations import BudgetSpec
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[2]


def test_frozen_working_ids_and_reserved_cohort():
    questions=load_inputs(ROOT,ROOT/'outputs/core_v2/working_v1')
    locked=json.loads((ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text(encoding='utf-8'))
    allowed,_,blocked=eligible(ROOT)
    assert len(questions)==16 and len({q.id for q in questions})==16
    assert len(set(locked['question_ids']))==64
    assert {q.id for q in questions}<=allowed
    assert not {q.id for q in questions}&blocked


def test_submission_projects_question_fields_and_demands_317(tmp_path):
    raw=tmp_path/'data/raw';raw.mkdir(parents=True)
    rows=[{'id':f'q{i}','question':'What energy?','answer_unit':'kWh','answer_value':'NEVER PASS THIS'} for i in range(317)]
    write_csv(raw/'test_Q.csv',rows)
    questions=runner.run_inputs(tmp_path,None,'submission')
    assert len(questions)==317
    assert all(set(asdict(q))=={'id','question','answer_unit'} for q in questions)
    rows.pop();write_csv(raw/'test_Q.csv',rows)
    with pytest.raises(ContractError,match='317'):runner.run_inputs(tmp_path,None,'submission')


def test_full_submission_serialization(tmp_path):
    (tmp_path/'questions').mkdir()
    ids=[f'q{i}' for i in range(317)]
    for qid in ids:
        save(tmp_path/'questions'/(qid+'.json'),{'id':qid,'status':'answer','configuration_digest':'x',
            'submission':{'id':qid,'answer_value':'1','answer_unit':'kWh','ref_id':'["doc"]','explanation':'Supported.'}})
    runner.export(tmp_path,ids,'x')
    with (tmp_path/'submission.csv').open(newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f);rows=list(reader)
    assert reader.fieldnames==['id','answer_value','answer_unit','ref_id','explanation']
    assert [r['id'] for r in rows]==ids


def setup_run(monkeypatch,tmp_path,fail=False):
    monkeypatch.setenv('OPENROUTER_API_KEY','isolated-test-key')
    (tmp_path/'Score.py').write_text('official placeholder',encoding='utf-8')
    monkeypatch.setattr(runner,'SCORER_SHA',runner.file_hash(tmp_path/'Score.py'))
    monkeypatch.setattr(runner,'sources',lambda root:{'source':'pinned'})
    monkeypatch.setattr(runner,'run_inputs',lambda *a:[Question('q1','What energy?','kWh')])
    monkeypatch.setattr(runner.Corpus,'load',lambda root:object())
    monkeypatch.setattr(runner,'HybridSearch',lambda *a:object())
    monkeypatch.setattr(runner,'load_budget',lambda *a:object())
    spec=BudgetSpec(maximum_requests=3)
    def pricing(spec,out,**kwargs):
        out.mkdir()
        receipt={'verified':True,'model':spec.model,'context_limit':100000,'catalog_api_calls':1,
                 'input_ceiling':spec.input_dollars_per_million_ceiling,'output_ceiling':spec.output_dollars_per_million_ceiling}
        save(out/'pricing_receipt.json',receipt)
        return receipt
    monkeypatch.setattr(runner,'verify_pricing',pricing)
    class Engine:
        def __init__(self,*args,**kwargs):self.client=args[3]
        def answer(self,q):
            if fail:raise ContractError('Malformed generator JSON')
            return {'id':q.id,'status':'answer','submission':{'id':q.id,'answer_value':'2',
                'answer_unit':q.answer_unit,'ref_id':'["doc"]','explanation':'Supported.'}}
    monkeypatch.setattr(runner,'WattBot',Engine)
    return spec


def test_runner_resume_and_source_identity(monkeypatch,tmp_path):
    spec=setup_run(monkeypatch,tmp_path)
    out=tmp_path/'run'
    kwargs={'approved_dollars':'5','total_calls':4}
    result=runner.run(tmp_path,tmp_path,out,spec,**kwargs)
    assert result['questions']==1 and (out/'submission.csv').exists()
    assert not (out/'.running.lock').exists()
    runner.run(tmp_path,tmp_path,out,spec,resume=True,**kwargs)
    monkeypatch.setattr(runner,'sources',lambda root:{'source':'changed'})
    with pytest.raises(ContractError,match='mismatch'):
        runner.run(tmp_path,tmp_path,out,spec,resume=True,**kwargs)


def test_runner_operational_failure_is_durable_not_abstention(monkeypatch,tmp_path):
    spec=setup_run(monkeypatch,tmp_path,fail=True)
    out=tmp_path/'run'
    with pytest.raises(ContractError,match='Malformed'):
        runner.run(tmp_path,tmp_path,out,spec,approved_dollars='5',total_calls=4)
    record=json.loads((out/'questions/q1.json').read_text())
    assert record['status']=='execution_error' and 'submission' not in record
    assert not (out/'submission.csv').exists()
    with pytest.raises(ContractError,match='Saved failure'):
        runner.run(tmp_path,tmp_path,out,spec,approved_dollars='5',total_calls=4,resume=True)


def test_explicit_budget_before_network(monkeypatch,tmp_path):
    monkeypatch.setattr(runner,'verify_pricing',lambda *a,**k:pytest.fail('No network before approval'))
    with pytest.raises(ContractError,match='approval'):
        runner.run(tmp_path,tmp_path,tmp_path/'run',BudgetSpec(),approved_dollars='4',total_calls=49)


@pytest.mark.parametrize('command,task',[('run','development'),('submit','submission')])
def test_only_cli_routes_same_runner(monkeypatch,tmp_path,command,task):
    calls=[]
    monkeypatch.setattr(runner,'run',lambda *a,**k:calls.append((a,k)) or {})
    cli.main([command,'--output',str(tmp_path),'--model','provider/model',
              '--max-calls','48','--max-dollars','5','--approve-spend','5'])
    args,kwargs=calls[0]
    assert kwargs['task']==task and kwargs['total_calls']==48
    assert args[3].maximum_requests==47 and args[3].retries==0
