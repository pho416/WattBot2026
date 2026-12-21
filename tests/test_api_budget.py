"""Financial and transport failure tests; all responses/keys are synthetic."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import socket
import threading

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot.generation.llm_io import TransportError
from wattbot.storage import save


@pytest.fixture
def limits():
    return ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)


@pytest.fixture
def budget(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    return SharedBudget(tmp_path / 'shared')


def request():
    return {'model': 'vendor/model', 'messages': [{'role': 'user', 'content': 'test'}],
            'tools': [{'type': 'function', 'function': {'name': 'complete',
                'parameters': {'type': 'object', 'properties': {}}}}],
            'tool_choice': 'required', 'max_tokens': 1024}


def test_opt_in_zero_request_price_preserves_legacy_body(limits):
    legacy, reserve = limits.request(request())
    assert legacy['provider']['max_price'] == {'prompt': 1.0, 'completion': 4.0}
    kwargs = request()
    kwargs['provider'] = {'allow_fallbacks': True, 'max_price': {'request': '0', 'prompt': 999}}
    body, bounded = limits.request(kwargs)
    assert body['provider']['max_price'] == {'prompt': 1.0, 'completion': 4.0, 'request': '0'}
    assert body['provider']['allow_fallbacks'] is False
    assert bounded >= reserve


@pytest.mark.parametrize('fee', ['0.01', '-1', 'NaN', 'Infinity', True, None, {}, ''])
def test_request_fee_rejected_before_dispatch(limits, fee):
    kwargs = request()
    kwargs['provider'] = {'max_price': {'request': fee}}
    with pytest.raises(ContractError):
        limits.request(kwargs)


def response(cost='0.001', reason='tool_calls'):
    return {'id': 'synthetic', 'model': 'vendor/model', 'usage': {'cost': cost},
            'choices': [{'index': 0, 'finish_reason': reason, 'message': {
                'role': 'assistant', 'content': None, 'tool_calls': [{'id': 'call-1',
                'type': 'function', 'function': {'name': 'complete', 'arguments': '{}'}}]}}]}


def test_native_tool_request_and_raw_cost_retained(budget, limits):
    def transport(body, timeout):
        ledger = json.loads(budget.path.read_text())
        assert ledger['entries'][0]['status'] == 'reserved'
        assert body['tools'] == request()['tools'] and body['tool_choice'] == 'required'
        assert body['provider']['allow_fallbacks'] is False
        return response()
    assert budget.call('paperqa', 'q', limits, request(), pricing_verified=True,
                       transport=transport)['choices'][0]['message']['tool_calls']
    assert budget.receipt()['new_actual_dollars'] == '0.001'
    assert json.loads((budget.directory / 'response-0001.json').read_text())['usage']['cost'] == '0.001'


def test_global_cap_shared_across_candidates(budget, limits):
    calls = []
    budget.max_calls = 2
    data = json.loads(budget.path.read_text())
    data['max_calls'] = 2
    budget.path.write_text(json.dumps(data))
    for candidate in ['wattbot', 'paperqa']:
        budget.call(candidate, 'q', limits, request(), pricing_verified=True,
                    transport=lambda *args: (calls.append(candidate) or response()))
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        budget.call('kohaku', 'q', limits, request(), pricing_verified=True,
                    transport=lambda *args: calls.append('unexpected'))
    assert calls == ['wattbot', 'paperqa']


def test_confirmation_call_amendment_preserves_dollar_ceiling(budget):
    before=budget.receipt()
    budget.amend_call_bound(1536, 'Predeclared balanced confirmation; dollar caps unchanged')
    after=budget.receipt()
    assert budget.max_calls==1536
    assert after['hard_cap']==before['hard_cap']=='2.00'
    assert after['working_cap']==before['working_cap']=='1.80'
    assert after['charged_dollars']==before['charged_dollars']
    budget.amend_call_bound(4096, 'Receipt-reconciled recovery; dollar caps unchanged')
    assert budget.receipt()['charged_dollars']==before['charged_dollars']
    assert budget.max_calls==4096
    with pytest.raises(ContractError, match='Invalid bounded request'):
        budget.amend_call_bound(4097, 'Unbounded expansion forbidden')


def test_dollars_rejected_before_dispatch(tmp_path, monkeypatch, limits):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    guard = SharedBudget(tmp_path, cap='0.01')
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        guard.call('pqa', 'q', limits, request(), pricing_verified=True,
                   transport=lambda *args: pytest.fail('must not dispatch'))
    assert guard.receipt()['new_api_calls'] == 0


@pytest.mark.parametrize('cost', [None, 'NaN', '-1', True, '100'])
def test_uncertain_or_excess_cost_halts_all_candidates(budget, limits, cost):
    with pytest.raises(ContractError):
        budget.call('paperqa', 'q', limits, request(), pricing_verified=True,
                    transport=lambda *args: response(cost))
    with pytest.raises(ContractError, match='halt all candidates'):
        budget.call('wattbot', 'other', limits, request(), pricing_verified=True,
                    transport=lambda *args: pytest.fail('uncertain charge must halt'))
    assert (budget.directory / 'response-0001.json').exists()


def test_transport_failure_is_sanitized_and_not_retried(budget, limits):
    def failed(*args):
        raise TransportError('echo synthetic-test-credential',
                             raw_response='echo synthetic-test-credential', http_status=502)
    with pytest.raises(TransportError):
        budget.call('pqa', 'q', limits, request(), pricing_verified=True, transport=failed)
    for path in budget.directory.glob('*.json'):
        assert 'synthetic-test-credential' not in path.read_text()
    assert budget.receipt()['new_api_calls'] == 1


def timeout_exception_workspace(tmp_path, monkeypatch, *, multiarm=False):
    """Build only the two exact immutable failures named by the user authorization."""
    from wattbot.generation.api_budget import _AUTHORIZED_UNVERIFIED_TIMEOUTS, _TIMEOUT_ACKNOWLEDGMENT
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    root = tmp_path.resolve()
    directory = root / 'outputs' / 'research' / 'backbone_api_budget'
    guard = SharedBudget(directory, max_calls=4096, workspace_root=root)
    data = json.loads(guard.path.read_text())
    data['max_calls'] = 4096
    data['entries'] = []
    for number in range(1, 2105):
        ref = _AUTHORIZED_UNVERIFIED_TIMEOUTS.get(number)
        data['entries'].append({'number': number,
            'candidate': ref['candidate'] if ref else 'prior-completed',
            'question_id': ref['question_id'] if ref else 'prior',
            'status': 'failed' if ref else 'completed',
            'reservation_dollars': ref['reservation_dollars'] if ref else '0',
            'request_hash': ref['request_hash'] if ref else '0' * 64,
            **({'actual_cost': '0'} if not ref else {})})
    guard.path.write_text(json.dumps(data))
    run_id = 'native_ab_a_d_test_run'
    candidates = [run_id + suffix for suffix in (
        ('_planner', '_A_native', '_D_P', '_E_P', '_F_P', '_G_P') if multiarm else
        ('_planner', '_A_native', '_D_P'))]
    rows = [{'number': number, **ref, 'status': 'failed'}
        for number, ref in _AUTHORIZED_UNVERIFIED_TIMEOUTS.items()]
    from wattbot.common import file_hash
    receipt = root / 'outputs' / 'research' / run_id / 'TIMEOUT_EXCEPTION_ACK.json'
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps({'schema': 1, 'run_id': run_id,
        'workspace': str(root), 'user_authorized': True,
        'acknowledgment': _TIMEOUT_ACKNOWLEDGMENT,
        'permitted_candidates': candidates, 'entries': rows,
        'ledger_sha256_at_acknowledgment': file_hash(guard.path)}))
    return guard, receipt, rows


def test_exact_unverified_timeout_ack_keeps_reservations_and_is_run_scoped(tmp_path, monkeypatch, limits):
    guard, receipt, rows = timeout_exception_workspace(tmp_path, monkeypatch)
    before = guard.receipt()['charged_dollars']
    assert before == '0.010526346'
    guard.authorize_unverified_timeout_acknowledgment(receipt)
    run_id = json.loads(receipt.read_text())['run_id']
    candidate = run_id + '_A_native'
    result = guard.call(candidate, 'q446', limits, request(), pricing_verified=True,
                        transport=lambda *args: response('0.001'))
    assert result['id'] == 'synthetic'
    data = json.loads(guard.path.read_text())
    assert [(e['number'], e['status'], e['reservation_dollars']) for e in data['entries']
            if e['number'] in (2094, 2104)] == [
        (2094, 'failed', '0.009649154'), (2104, 'failed', '0.000877192')]
    assert guard.receipt()['charged_dollars'] == '0.011526346'
    # The loaded exception cannot be used for a different candidate/run.
    with pytest.raises(ContractError, match='Uncertain/failed charge'):
        guard.call('other_run_A_native', 'q447', limits, request(), pricing_verified=True,
                   transport=lambda *args: pytest.fail('out-of-scope candidate dispatched'))


def test_timeout_ack_allows_only_exact_multiarm_candidates(tmp_path, monkeypatch, limits):
    guard, receipt, _ = timeout_exception_workspace(tmp_path, monkeypatch, multiarm=True)
    guard.authorize_unverified_timeout_acknowledgment(receipt)
    run_id = json.loads(receipt.read_text())['run_id']
    for arm in ('E_P', 'F_P', 'G_P'):
        guard.call(run_id + '_' + arm, 'q446', limits, request(), pricing_verified=True,
                   transport=lambda *args: response('0.0001'))
    with pytest.raises(ContractError, match='Uncertain/failed charge'):
        guard.call(run_id + '_OTHER', 'q447', limits, request(), pricing_verified=True,
                   transport=lambda *args: pytest.fail('unlisted candidate dispatched'))


def test_timeout_ack_does_not_carry_future_failure_or_mutated_history(tmp_path, monkeypatch, limits):
    guard, receipt, _ = timeout_exception_workspace(tmp_path, monkeypatch)
    guard.authorize_unverified_timeout_acknowledgment(receipt)
    data = json.loads(guard.path.read_text())
    data['entries'].append({'number': 2105, 'candidate': 'unrelated', 'question_id': 'q999',
        'status': 'failed', 'reservation_dollars': '0.001', 'request_hash': 'f' * 64})
    guard.path.write_text(json.dumps(data))
    with pytest.raises(ContractError, match='Uncertain/failed charge'):
        guard.call('native_ab_a_d_test_run_D_P', 'q446', limits, request(), pricing_verified=True,
                   transport=lambda *args: pytest.fail('new failed entry must block'))
    receipt.write_text(receipt.read_text() + '\n')
    # A receipt changed after authorization invalidates the exception.
    data = json.loads(guard.path.read_text())
    data['entries'].pop()
    guard.path.write_text(json.dumps(data))
    with pytest.raises(ContractError, match='Uncertain/failed charge'):
        guard.call('native_ab_a_d_test_run_D_P', 'q446', limits, request(), pricing_verified=True,
                   transport=lambda *args: pytest.fail('mutated receipt must block'))


def accepted_failure_workspace(tmp_path, monkeypatch):
    from wattbot.generation.api_budget import _AUTHORIZED_UNVERIFIED_TIMEOUTS
    root = tmp_path.resolve()
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    budget = SharedBudget.for_workspace(root)
    data = json.loads(budget.path.read_text())
    data['max_calls'] = 4096
    budget.max_calls = 4096
    data['entries'] = []
    requests = []
    for number in range(1, 2105):
        ref = _AUTHORIZED_UNVERIFIED_TIMEOUTS.get(number)
        if ref:
            body = {'model': 'test/model', 'messages': [{'role': 'user', 'content': str(number)}]}
            request_path = budget.directory / f'request-{number:04d}.json'
            error_path = budget.directory / f'transport-error-{number:04d}.json'
            request_path.write_text(json.dumps(body), encoding='utf-8')
            error_path.write_text('{"error":"timeout"}', encoding='utf-8')
            entry = {'number': number, **ref, 'request_hash': digest(body), 'status': 'failed'}
            data['entries'].append(entry)
            requests.append({'number': number, 'candidate': ref['candidate'],
                'question_id': ref['question_id'], 'reservation_dollars': ref['reservation_dollars'],
                'request_hash': entry['request_hash'], 'request_archive_sha256': file_hash(request_path),
                'transport_error_sha256': file_hash(error_path)})
        else:
            data['entries'].append({'number': number, 'candidate': 'completed_prior',
                'question_id': 'prior', 'status': 'completed', 'reservation_dollars': '0',
                'actual_cost': '0', 'request_hash': '0' * 64})
    save(budget.path, data)
    owner = root / 'owner.json'
    save(owner, {'schema': 1, 'workspace': str(root), 'hostname': socket.gethostname(),
        'windows_workers_stopped': True, 'windows_workers_will_not_resume_concurrently': True,
        'confirmation_source': 'explicit_user_confirmation', 'confirmation': 'synthetic test owner'})
    budget.authorize_single_writer(owner)
    return budget, root, requests


def make_acceptance_receipt(root, requests):
    from decimal import Decimal
    from wattbot.storage import save
    receipt = root / 'acceptance.json'
    save(receipt, {'schema': 'shared-budget-failed-request-disposition-v1',
        'authorization_source': 'explicit_user_confirmation',
        'disposition': 'ACCEPTED_UNRECONCILED', 'billing_state': 'UNKNOWN',
        'liability_retained': True, 'provider_confirmed': False,
        'accepted_liability_dollars': str(sum((Decimal(x['reservation_dollars']) for x in requests), Decimal(0))),
        'requests': requests})
    return receipt


def test_exact_failures_can_be_permanently_accepted_without_releasing_liability(tmp_path, monkeypatch, limits):
    budget, root, requests = accepted_failure_workspace(tmp_path, monkeypatch)
    receipt = make_acceptance_receipt(root, requests)
    old = json.loads(budget.path.read_text())['entries']
    before = budget.receipt()
    assert before['charged_dollars'] == '0.010526346'
    budget.record_accepted_unreconciled(receipt)
    budget.record_accepted_unreconciled(receipt)  # idempotent resume
    after = budget.receipt()
    rows = json.loads(budget.path.read_text())['entries']
    assert [(e['number'], e['status'], e['reservation_dollars']) for e in rows if e['number'] in (2094, 2104)] == [
        (2094, 'failed', '0.009649154'), (2104, 'failed', '0.000877192')]
    assert [(e['number'], e['status'], e['reservation_dollars']) for e in old if e['number'] in (2094, 2104)] == [
        (2094, 'failed', '0.009649154'), (2104, 'failed', '0.000877192')]
    assert after['charged_dollars'] == '0.010526346'
    assert after['accepted_unreconciled_liability_dollars'] == '0.010526346'
    assert len(json.loads(budget.path.read_text())['failure_dispositions']) == 2
    budget.call('new_campaign_A', 'q-new', limits, request(), pricing_verified=True,
                transport=lambda *args: response('0.001'))
    assert budget.receipt()['charged_dollars'] == '0.011526346'


def test_new_unacknowledged_failure_still_blocks_after_permanent_old_disposition(tmp_path, monkeypatch, limits):
    budget, root, requests = accepted_failure_workspace(tmp_path, monkeypatch)
    budget.record_accepted_unreconciled(make_acceptance_receipt(root, requests))
    with pytest.raises(TransportError):
        budget.call('new_campaign_A', 'q-new', limits, request(), pricing_verified=True,
                    transport=lambda *args: (_ for _ in ()).throw(TransportError('timeout')))
    with pytest.raises(ContractError, match='halt all candidates'):
        budget.call('another_campaign_A', 'q-next', limits, request(), pricing_verified=True,
                    transport=lambda *args: pytest.fail('new unresolved failure must block'))


def test_capacity_extension_is_campaign_scoped_and_hard_cap_bound(tmp_path, monkeypatch):
    from wattbot.storage import save
    budget, root, requests = accepted_failure_workspace(tmp_path, monkeypatch)
    budget.record_accepted_unreconciled(make_acceptance_receipt(root, requests))
    cap_receipt = root / 'capacity.json'
    save(cap_receipt, {'schema': 'shared-budget-liability-capacity-v1',
        'authorization_source': 'explicit_user_confirmation',
        'campaign_id': 'option_c_6e7b8f003a29',
        'scope': 'CAMPAIGN_PHASE_RESERVATION_ONLY',
        'referenced_failure_numbers': [2094, 2104], 'amount_usd': '0.010526346'})
    event = budget.authorize_campaign_liability_capacity(cap_receipt)
    assert event['amount_usd'] == '0.010526346'
    receipt = budget.receipt()
    assert receipt['working_cap'] == '1.80' and receipt['hard_cap'] == '2.00'
    assert receipt['campaign_capacity_extensions'] == {'option_c_6e7b8f003a29': '0.010526346'}
    assert receipt['remaining_working_dollars'] == '1.789473654'
    assert receipt['remaining_hard_capacity_dollars'] == '1.989473654'
    over = root / 'over.json'
    save(over, {'schema': 'shared-budget-liability-capacity-v1',
        'authorization_source': 'explicit_user_confirmation',
        'campaign_id': 'option_c_6e7b8f003a29', 'scope': 'CAMPAIGN_PHASE_RESERVATION_ONLY',
        'referenced_failure_numbers': [2094, 2104], 'amount_usd': '0.010526347'})
    with pytest.raises(ContractError, match='exceeds user authorization'):
        budget.authorize_campaign_liability_capacity(over)


def test_capacity_extension_is_used_only_by_existing_campaign_phase_reservation(tmp_path, monkeypatch):
    from wattbot.storage import save
    budget, root, requests = accepted_failure_workspace(tmp_path, monkeypatch)
    budget.record_accepted_unreconciled(make_acceptance_receipt(root, requests))
    capacity = root / 'capacity.json'
    save(capacity, {'schema': 'shared-budget-liability-capacity-v1',
        'authorization_source': 'explicit_user_confirmation',
        'campaign_id': 'option_c_6e7b8f003a29', 'scope': 'CAMPAIGN_PHASE_RESERVATION_ONLY',
        'referenced_failure_numbers': [2094, 2104], 'amount_usd': '0.010526346'})
    budget.authorize_campaign_liability_capacity(capacity)
    run = 'option_c_6e7b8f003a29'
    protocol = root / 'protocol.json'
    auth = root / 'authorization.json'
    save(protocol, {'run_id': run})
    save(auth, {'authorized': True, 'confirmation_source': 'explicit_user_confirmation',
        'campaign_id': run, 'workspace': str(root), 'hard_cap': '2.00', 'working_cap': '1.95',
        'protocol_sha256': file_hash(protocol)})
    budget.reserve_campaign_phase(run_id=run, phase='answers', amount='1.795',
        authorization=auth, protocol=protocol, evidence_sha256='a' * 64)
    state = budget.receipt()
    assert state['phase_reserved_dollars'] == '1.795'
    assert state['over_working_cap_dollars'] == '0.005526346'
    assert state['remaining_hard_capacity_dollars'] == '0.194473654'
    # Ordinary requests cannot draw the campaign-only extension.
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        budget.call('unrelated_campaign_A', 'q', ModelLimit('vendor/model', '1', '4', 200000),
            request(), pricing_verified=True, transport=lambda *args: pytest.fail('must remain blocked'))


def test_timeout_ack_append_continuation_requires_authenticated_run_planner_suffix(tmp_path):
    from types import SimpleNamespace
    run='multiarm-run'
    request_body={'model':'deepseek/deepseek-v4.1-flash-1017','messages':[]}
    response={'id':'resp-1','usage':{'cost':'0.001'},'choices':[{'message':{'content':'{}'}}]}
    entry={'number':1,'candidate':run+'_planner','question_id':'q001','status':'completed',
        'reservation_dollars':'0.01','actual_cost':'0.001','usage':response['usage'],
        'request_hash':digest(request_body),'response_digest':digest(response)}
    (tmp_path/'request-0001.json').write_text(json.dumps(request_body),encoding='utf-8')
    (tmp_path/'response-0001.json').write_text(json.dumps(response),encoding='utf-8')
    data={'hard_cap':'2.00','working_cap':'1.80','max_calls':256,'legacy':[],'entries':[entry]}
    static={key:data[key] for key in ('hard_cap','working_cap','max_calls','legacy')}
    ack={'run_id':run,'ledger_sha256_at_acknowledgment':'base-hash',
        'permitted_candidates':[run+'_planner',run+'_A_native']}
    continuation={'schema':1,'run_id':run,'base_ledger_sha256':'base-hash',
        'base_entry_count':0,'through_entry_count':1,'question_ids':['q001'],
        'planner_entries_sha256':digest([entry]),'static_budget_sha256':digest(static)}
    checker=SimpleNamespace(directory=tmp_path)
    assert SharedBudget._valid_timeout_ack_continuation(checker,data,ack,continuation)
    altered=dict(entry,actual_cost='0.002')
    assert not SharedBudget._valid_timeout_ack_continuation(
        checker,dict(data,entries=[altered]),ack,continuation)
    outsider=dict(data,entries=[entry,dict(entry,number=2,candidate='other_run_planner')])
    assert not SharedBudget._valid_timeout_ack_continuation(checker,outsider,ack,continuation)


@pytest.mark.parametrize('change', [{'stream': True}, {'n': 2}, {'model': 'other/model'},
    {'max_tokens': 1025}, {'messages': [{'role': 'user', 'content': [{'type': 'image_url', 'image_url': {}}]}]}])
def test_unpriced_request_forms_rejected(budget, limits, change):
    with pytest.raises(ContractError):
        budget.call('pqa', 'q', limits, request() | change, pricing_verified=True,
                    transport=lambda *args: pytest.fail('unsupported request dispatched'))
    assert budget.receipt()['new_api_calls'] == 0


def test_key_and_pricing_checked_before_dispatch(budget, limits, monkeypatch):
    with pytest.raises(ContractError, match='pricing'):
        budget.call('pqa', 'q', limits, request())
    monkeypatch.delenv('OPENROUTER_API_KEY')
    with pytest.raises(ContractError, match='OPENROUTER_API_KEY_NOT_AVAILABLE'):
        budget.call('pqa', 'q', limits, request(), pricing_verified=True)


def test_concurrent_native_summaries_reserve_before_http(budget, limits):
    barrier = threading.Barrier(4)
    def transport(*args):
        barrier.wait(timeout=5)
        assert len(json.loads(budget.path.read_text())['entries']) == 4
        return response()
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(budget.call, 'paperqa', str(i), limits, request(),
            pricing_verified=True, transport=transport) for i in range(4)]
        for future in futures:
            future.result()
    assert budget.receipt()['new_api_calls'] == 4


def test_crash_unknown_and_cap_widening_cannot_resume(budget, limits):
    data = json.loads(budget.path.read_text())
    data['entries'] = [{'number': 1, 'status': 'reserved', 'reservation_dollars': '0.01'}]
    budget.path.write_text(json.dumps(data))
    with pytest.raises(ContractError, match='Crash-unknown'):
        SharedBudget(budget.directory)
    with pytest.raises(ContractError, match='at most'):
        SharedBudget(budget.directory, cap='2.01')


def test_legacy_known_costs_and_uncertain_reservations_carried(tmp_path):
    legacy = tmp_path / 'prior.json'
    legacy.write_text(json.dumps({'entries': [{'status': 'completed', 'actual_cost': '0.10',
        'reservation_dollars': '0.20'}, {'status': 'reserved', 'reservation_dollars': '0.30'}]}))
    guard = SharedBudget(tmp_path / 'new', legacy_ledgers=[legacy])
    assert guard.receipt()['charged_dollars'] == '0.40'


def test_context_bound_preserves_native_input_without_truncation(limits):
    with pytest.raises(ContractError, match='context'):
        replace(limits, context_tokens=1000).request(request())
    body, _ = limits.request(request())
    assert body['messages'] == request()['messages']


def test_large_native_context_keeps_full_evidence_and_dollar_guard(budget, limits, tmp_path):
    native = request() | {'messages': [{'role': 'user', 'content': '7.25 kWh source evidence\n' * 7000}]}
    with pytest.raises(ContractError, match='context'):
        limits.request(native)
    expanded = replace(limits, max_request_bytes=512000, context_tokens=1048576)
    body, reserve = expanded.request(native)
    assert body['messages'] == native['messages']
    assert reserve > limits.request(request())[1]
    tiny = SharedBudget(tmp_path / 'tiny', cap='0.01')
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        tiny.call('kohaku', 'q', expanded, native, pricing_verified=True,
                  transport=lambda *args: pytest.fail('must reserve full context before dispatch'))
    assert tiny.receipt()['new_api_calls'] == 0


def test_real_transport_cannot_skip_fidelity_gates(budget, limits):
    with pytest.raises(ContractError, match='FIDELITY_GATES_NOT_PASSED'):
        budget.call('pqa', 'q', limits, request(), pricing_verified=True)
    assert budget.receipt()['new_api_calls'] == 0


def test_invalid_paired_gate_receipt_rejected(budget, tmp_path):
    gate = tmp_path / 'gates.json'
    gate.write_text(json.dumps({'all_fidelity_gates_passed': False,
                               'gates': {'1': 'passed', '2': 'blocked'}}))
    with pytest.raises(ContractError, match='FIDELITY_GATES_NOT_PASSED'):
        budget.authorize_fidelity(gate, tmp_path / 'protocol.json')


def workspace_gate(tmp_path):
    guard = SharedBudget.for_workspace(tmp_path)
    protocol = tmp_path / 'protocol.json'
    protocol.write_text('{}')
    source = tmp_path / 'source.py'
    source.write_text('verified_source = True\n')
    gate = tmp_path / 'fidelity.json'
    gate.write_text(json.dumps({'all_fidelity_gates_passed': True,
        'gates': {str(number): 'passed' for number in range(1, 5)},
        'protocol_sha256': file_hash(protocol), 'source_hashes': {str(source): file_hash(source)}}))
    guard.authorize_fidelity(gate, protocol)
    return guard


def single_writer_receipt(tmp_path, **changes):
    receipt = tmp_path / 'single_writer.json'
    receipt.write_text(json.dumps({'schema': 1, 'workspace': str(tmp_path.resolve()),
        'hostname': socket.gethostname(), 'windows_workers_stopped': True,
        'windows_workers_will_not_resume_concurrently': True,
        'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'Synthetic test operator confirmation; not real Windows status.', **changes}))
    return receipt


def test_fidelity_alone_cannot_dispatch_without_windows_confirmation(tmp_path, monkeypatch, limits):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    guard = workspace_gate(tmp_path)
    monkeypatch.setattr('wattbot.generation.api_budget.bounded_call', lambda *args: pytest.fail('must not dispatch'))
    before = guard.path.read_bytes()
    with pytest.raises(ContractError, match='WINDOWS_SINGLE_WRITER_NOT_CONFIRMED'):
        guard.call('kohaku', 'q', limits, request(), pricing_verified=True)
    assert guard.path.read_bytes() == before


@pytest.mark.parametrize('change', [
    {'windows_workers_stopped': False}, {'windows_workers_stopped': 'true'},
    {'windows_workers_will_not_resume_concurrently': False},
    {'confirmation_source': 'inferred_from_linux_process_list'}, {'confirmation': ''},
    {'workspace': 'E:\\WattBot2026'}, {'hostname': 'another-host'}])
def test_single_writer_gate_requires_explicit_same_workspace_confirmation(tmp_path, change):
    guard = workspace_gate(tmp_path)
    with pytest.raises(ContractError, match='WINDOWS_SINGLE_WRITER_NOT_CONFIRMED'):
        guard.authorize_single_writer(single_writer_receipt(tmp_path, **change))


@pytest.mark.parametrize('change', ['content', 'delete', 'host'])
def test_changed_windows_confirmation_halts_before_reservation(tmp_path, monkeypatch, limits, change):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    guard = workspace_gate(tmp_path)
    receipt = single_writer_receipt(tmp_path)
    guard.authorize_single_writer(receipt)
    if change == 'content':
        receipt.write_text('{}')
    elif change == 'delete':
        receipt.unlink()
    else:
        monkeypatch.setattr('wattbot.generation.api_budget.socket.gethostname', lambda: 'another-host')
    monkeypatch.setattr('wattbot.generation.api_budget.bounded_call', lambda *args: pytest.fail('must not dispatch'))
    before = guard.path.read_bytes()
    with pytest.raises(ContractError, match='single-writer confirmation changed'):
        guard.call('paperqa', 'q', limits, request(), pricing_verified=True)
    assert guard.path.read_bytes() == before


def test_confirmed_canonical_transport_still_reserves_every_request(tmp_path, monkeypatch, limits):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    guard = workspace_gate(tmp_path)
    guard.authorize_single_writer(single_writer_receipt(tmp_path))
    physical_calls = []
    def synthetic_transport(body, timeout):
        entry = json.loads(guard.path.read_text())['entries'][-1]
        assert entry['status'] == 'reserved'
        physical_calls.append(entry['candidate'])
        return response()
    monkeypatch.setattr('wattbot.generation.api_budget.bounded_call', synthetic_transport)
    for candidate in ('kohaku_source_native', 'paperqa_source_native', 'repaired_wattbot'):
        guard.call(candidate, 'q', limits, request(), pricing_verified=True)
    assert physical_calls == ['kohaku_source_native', 'paperqa_source_native', 'repaired_wattbot']
    assert guard.receipt()['new_api_calls'] == 3


def test_noncanonical_ledger_cannot_authorize_live_single_writer(budget, tmp_path):
    with pytest.raises(ContractError, match='CANONICAL_GLOBAL_BUDGET_REQUIRED'):
        budget.authorize_single_writer(single_writer_receipt(tmp_path))


def test_rejected_confirmation_revokes_previous_in_memory_authorization(tmp_path, monkeypatch, limits):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-test-credential')
    guard = workspace_gate(tmp_path)
    guard.authorize_single_writer(single_writer_receipt(tmp_path))
    with pytest.raises(ContractError, match='WINDOWS_SINGLE_WRITER_NOT_CONFIRMED'):
        guard.authorize_single_writer(single_writer_receipt(tmp_path, windows_workers_stopped=False))
    monkeypatch.setattr('wattbot.generation.api_budget.bounded_call', lambda *args: pytest.fail('must not dispatch'))
    with pytest.raises(ContractError, match='WINDOWS_SINGLE_WRITER_NOT_CONFIRMED'):
        guard.call('kohaku', 'q', limits, request(), pricing_verified=True)
    assert guard.receipt()['new_api_calls'] == 0
