from decimal import Decimal
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

from wattbot.native import multiarm as runner
from wattbot.generation import api_budget
from wattbot.generation.api_budget import ModelLimit


def test_prospective_strata_use_question_metadata_only():
    assert runner._category({'question':'True or False: x?','answer_unit':'is_blank'}) == 'boolean'
    assert runner._category({'question':'What value is shown in the table?','answer_unit':'MWh'}) == 'table_sensitive_text'
    assert runner._category({'question':'Compare A and B','answer_unit':'ratio'}) == 'comparison_text'
    assert runner._category({'question':'How much energy?','answer_unit':'kWh'}) == 'numeric'


def test_incomplete_authenticated_continuation_is_removed_as_a_pair():
    left=SimpleNamespace(node_id='left'); right=SimpleNamespace(node_id='right')
    relations=[{'member_ids':['left','right']}]
    kept,dropped=runner._drop_incomplete_boundary_groups([left],relations)
    assert kept == []
    assert dropped == ['left']


def test_request_identity_deduplication_is_question_local_and_exact():
    records=[{'question_id':'q001','arm':'A_native','request_sha256':'same'},
             {'question_id':'q001','arm':'D_P','request_sha256':'same'},
             {'question_id':'q002','arm':'A_native','request_sha256':'same'}]
    assert runner._identical_context_groups(records) == [['q001/A_native','q001/D_P','q002/A_native']]


def test_archived_wire_request_matches_frozen_prompt_with_sdk_transport_fields():
    limit=ModelLimit(model='deepseek/deepseek-v4.1-flash-1017',input_per_million='0.05',
        output_per_million='0.60',context_tokens=1048576,max_output_tokens=4096,
        max_request_bytes=512000,deadline_seconds=120)
    record={'system':'system instructions','prompt':'native prompt'}
    request={'model':limit.model,'messages':[{'role':'system','content':record['system']},
        {'role':'user','content':record['prompt']}],'max_tokens':4096,
        'reasoning':{'enabled':False},'stream':False,'usage':{'include':True},
        'provider':{'only':['wafer'],'allow_fallbacks':False,'require_parameters':True,
            'max_price':{'prompt':0.05,'completion':0.6}}}
    assert runner._validate_archived_request_against_frozen(request,record,limit)


def test_archived_wire_request_rejects_prompt_or_route_mutation():
    limit=ModelLimit(model='deepseek/deepseek-v4.1-flash-1017',input_per_million='0.05',
        output_per_million='0.60',context_tokens=1048576,max_output_tokens=4096,
        max_request_bytes=512000,deadline_seconds=120)
    record={'system':'system instructions','prompt':'native prompt'}
    request={'model':limit.model,'messages':[{'role':'system','content':record['system']},
        {'role':'user','content':record['prompt']}],'max_tokens':4096,
        'reasoning':{'enabled':False},'stream':False,
        'provider':{'only':['wafer'],'allow_fallbacks':False,
            'max_price':{'prompt':0.05,'completion':0.6}}}
    changed=json.loads(json.dumps(request));changed['messages'][1]['content']='changed prompt'
    with pytest.raises(runner.ContractError,match='messages differ'):
        runner._validate_archived_request_against_frozen(changed,record,limit)
    changed=json.loads(json.dumps(request));changed['provider']['only']=['other']
    with pytest.raises(runner.ContractError,match='provider route'):
        runner._validate_archived_request_against_frozen(changed,record,limit)


def test_resume_verifies_frozen_schedule_but_allows_fresh_budget_snapshot(tmp_path):
    path=tmp_path/'schedule.json'
    original={'request_sha256':'same','budget_gate_passed':True,
        'run_exposure_before_answers_usd':'0.01','shared_remaining_before_answers_usd':'0.7'}
    runner._write_json_once_or_verify(path,original)
    resumed={**original,'budget_gate_passed':False,
        'run_exposure_before_answers_usd':'0.02','shared_remaining_before_answers_usd':'0.6'}
    runner._write_json_once_or_verify(path,resumed,ignore_keys=(
        'budget_gate_passed','run_exposure_before_answers_usd','shared_remaining_before_answers_usd'))
    assert json.loads(path.read_text(encoding='utf-8'))==original
    with pytest.raises(runner.ContractError,match='identity changed'):
        runner._write_json_once_or_verify(path,{**resumed,'request_sha256':'changed'},ignore_keys=(
            'budget_gate_passed','run_exposure_before_answers_usd','shared_remaining_before_answers_usd'))


def test_worst_case_72_request_budget_fits_current_authorized_shared_headroom():
    answer=((Decimal(120000+8192)*Decimal('0.05'))+Decimal(4096)*Decimal('0.60'))/Decimal(1000000)
    planner=((Decimal(120000+8192)*Decimal('0.05'))+Decimal(512)*Decimal('0.60'))/Decimal(1000000)
    full=60*answer+12*planner
    assert full == Decimal('0.612633600')
    assert full < Decimal('0.778003627')
    assert full < Decimal('1.00')


def test_new_run_limits_and_arm_order_are_frozen():
    assert runner.ARMS == ('A_native','D_P','E_P','F_P','G_P')
    assert runner.TASK_CAP == Decimal('1.00')
    assert runner.ANSWER_LIMIT['model'] == 'deepseek/deepseek-v4.1-flash-1017'
    assert runner.PLANNER_LIMIT['max_output_tokens'] == 512


def test_runner_uses_module_level_spawned_http_environment_probe(monkeypatch):
    monkeypatch.setattr(api_budget, 'execution_environment', lambda: {
        'key_available': True, 'http_worker': {'key_available': True}, 'paid_api_calls': 0})
    assert runner._require_http_worker_credential()['paid_api_calls'] == 0


def test_runner_fails_closed_when_spawned_worker_lacks_credential(monkeypatch):
    monkeypatch.setattr(api_budget, 'execution_environment', lambda: {
        'key_available': True, 'http_worker': {'key_available': False}, 'paid_api_calls': 0})
    with pytest.raises(runner.ContractError, match='credential did not reach'):
        runner._require_http_worker_credential()


def test_single_writer_check_ignores_only_identified_credential_probe():
    rows=[{'Id':100,'ProcessName':'python'}, {'Id':101,'ProcessName':'python'},
          {'Id':102,'ProcessName':'python'}]
    assert runner._foreign_writer_processes(rows,100,101,102) == []
    assert runner._foreign_writer_processes(rows,100,101,999) == [rows[2]]


def test_timeout_acknowledgment_is_immutable_on_runner_resume(tmp_path):
    from wattbot.generation.api_budget import _AUTHORIZED_UNVERIFIED_TIMEOUTS
    (tmp_path/'EXPERIMENT_PROTOCOL.json').write_text(json.dumps({
        'run_id':'frozen-run','question_ids':['q001']}),encoding='utf-8')
    ledger=tmp_path/'global_budget.json'
    ledger.write_text('snapshot-one',encoding='utf-8')
    class Budget:
        path=ledger
        def _read(self):
            return {'entries':[{'number':number,'status':'failed',**row}
                for number,row in _AUTHORIZED_UNVERIFIED_TIMEOUTS.items()]}
    first=runner._timeout_ack(tmp_path,Budget())
    digest=hashlib.sha256((tmp_path/'TIMEOUT_EXCEPTION_ACK.json').read_bytes()).hexdigest()
    ledger.write_text('snapshot-two',encoding='utf-8')
    second=runner._timeout_ack(tmp_path,Budget())
    assert second['ledger_sha256_at_acknowledgment']==first['ledger_sha256_at_acknowledgment']
    assert hashlib.sha256((tmp_path/'TIMEOUT_EXCEPTION_ACK.json').read_bytes()).hexdigest()==digest


def test_oversized_supplement_is_a_nonfitting_candidate_but_other_contract_errors_raise():
    assert runner._bounded_request_bytes(
        lambda:(_ for _ in ()).throw(runner.ContractError(
            'Native context exceeds conservative token/byte bound')),120000)==120001
    with pytest.raises(runner.ContractError,match='source hash'):
        runner._bounded_request_bytes(
            lambda:(_ for _ in ()).throw(runner.ContractError('source hash mismatch')),120000)


def test_shared_receipt_call_count_is_primary_entry_count_not_legacy_total():
    assert runner._continuation_base_entry_count({'new_api_calls':2131},2143)==2131
    with pytest.raises(runner.ContractError,match='ledger boundary'):
        runner._continuation_base_entry_count({'new_api_calls':2144},2143)


def test_remaining_budget_reserves_only_unfinished_planners_before_exact_answer_schedule():
    protocol={'run_id':'run-x','question_ids':['q001','q002'],
        'model_route':{'answer_limits':runner.ANSWER_LIMIT|{'max_request_bytes':200000},
            'planner_limits':runner.PLANNER_LIMIT}}
    entries=[{'candidate':'run-x_planner','question_id':qid,'status':'completed'}
        for qid in protocol['question_ids']]
    assert runner._remaining_run_worst_case(protocol,entries)==0
    entries.pop()
    expected=runner._limit_worst_case(ModelLimit(**protocol['model_route']['planner_limits']))
    assert runner._remaining_run_worst_case(protocol,entries)==expected


def test_active_protocol_prefers_append_only_revision(tmp_path):
    base=tmp_path/'EXPERIMENT_PROTOCOL.json';base.write_text('{}',encoding='utf-8')
    assert runner._active_protocol_path(tmp_path)==base
    revision=tmp_path/'EXPERIMENT_PROTOCOL_REVISION_001.json';revision.write_text('{"revision":1}',encoding='utf-8')
    assert runner._active_protocol_path(tmp_path)==revision
