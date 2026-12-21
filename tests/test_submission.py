"""Offline submission contracts and scoped funding; no real inference or labels."""
from copy import deepcopy
from decimal import Decimal
import json

import pytest

from wattbot.generation.api_budget import ModelLimit, SharedBudget
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.generation.submission_budget import ReplayBudgetView, SubmissionBudget
from wattbot.submission.csv_export import load_test, prediction_row, read_table, validate_rows, validate_value, write_submission
from wattbot.native.submission_run import SubmissionNativeBudget, SubmissionProofCompletion, forecast


FIELDS = ['id', 'question', 'answer', 'answer_value', 'answer_unit', 'ref_id', 'ref_url', 'supporting_materials', 'explanation', 'Cohort']


def original():
    return dict(zip(FIELDS, ['test_one', 'What energy was measured? “Énergie”', '', '', 'kWh', '', '', '', '', 'Test']))


def record():
    text = 'Energy was 2.1 kWh, measured as “énergie”.\nSecond original line.'
    return {'id': 'test_one', 'status': 'answer', 'mock_inference': False,
        'primary_backbone': 'kohaku_source_native', 'answer_head': 'source_bound_scientific',
        'answer_type': 'scalar', 'submission': {'id': 'test_one', 'answer_value': '2.1', 'answer_unit': 'kWh',
            'ref_id': '["paper2026"]', 'explanation': 'The source reports the measured energy.'},
        'evidence': [{'id': 'source_one', 'doc_id': 'paper2026', 'source_sha256': 'a' * 64, 'text': text, 'page': 1}],
        'facts': [{'id': 'fact_one', 'evidence_id': 'source_one', 'doc_id': 'paper2026', 'source_sha256': 'a' * 64,
            'source_start': 0, 'source_end': len(text), 'original_quote': text, 'page': 1}]}


def metadata():
    return {'paper2026': {'id': 'paper2026', 'url': 'https://arxiv.org/pdf/2405.01814v2'}}


def row():
    return prediction_row(original(), record(), metadata(), {'paper2026': 'a' * 64})


def test_unicode_csv_all_original_columns_and_readback(tmp_path):
    prediction = row()
    validate_rows(FIELDS, [prediction], [original()], metadata(), expected_rows=1)
    checksum = write_submission(tmp_path / 'submission.csv', FIELDS, [prediction])
    assert len(checksum) == 64
    assert read_table(tmp_path / 'submission.csv') == (FIELDS, [prediction])
    assert prediction['Cohort'] == 'Test' and prediction['answer_unit'] == 'kWh'
    assert 'énergie' in (tmp_path / 'submission.csv').read_text()
    assert write_submission(tmp_path / 'submission.csv', FIELDS, [prediction]) == checksum
    changed = dict(prediction, answer='Other')
    with pytest.raises(ContractError, match='preserve'):
        write_submission(tmp_path / 'submission.csv', FIELDS, [changed])


@pytest.mark.parametrize('field,value', [('id', 'different'), ('answer_unit', 'MWh'),
    ('question', 'Changed question'), ('Cohort', 'Training'), ('ref_url', '["https://wrong.example"]'),
    ('ref_id', '["invented"]'), ('explanation', ''), ('supporting_materials', 'not-json')])
def test_csv_validator_rejects_corrupted_fields(field, value):
    prediction = row()
    prediction[field] = value
    with pytest.raises(ContractError):
        validate_rows(FIELDS, [prediction], [original()], metadata(), expected_rows=1)


def test_missing_duplicate_and_original_header_rejected(tmp_path):
    with pytest.raises(ContractError, match='Missing'):
        validate_rows(FIELDS, [], [original()], metadata(), expected_rows=1)
    with pytest.raises(ContractError, match='Duplicate'):
        validate_rows(FIELDS, [row(), row()], [original(), original()], metadata(), expected_rows=2)
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    write_submission(raw / 'test_Q.csv', FIELDS, [original()])
    assert load_test(tmp_path, expected_rows=1) == (FIELDS, [original()])
    with pytest.raises(ContractError, match='count'):
        load_test(tmp_path)


@pytest.mark.parametrize('value', ['NaN', 'Infinity', 'null', 'true', '{"fact":"internal"}', '[1, NaN]', '(1,)', '1e999'])
def test_malformed_answer_values_rejected(value):
    with pytest.raises(ContractError):
        validate_value(value, 'What is the result?')


def test_boolean_pair_range_and_zero_contracts():
    for value in ('0', '1'):
        validate_value(value, 'True or false: supported assertion?')
    with pytest.raises(ContractError):
        validate_value('yes', 'True or false: supported assertion?')
    validate_value('(0, 2.1)', 'What are the values?', 'pair')
    validate_value('[0, 2.1]', 'What is the interval?', 'range')
    with pytest.raises(ContractError):
        validate_value('[0, 2.1]', 'What are the distinct values?', 'pair')


def test_abstention_blanks_evidence_but_preserves_supplied_unit():
    result = record()
    result['submission'].update(answer_value='is_blank', ref_id='is_blank')
    result.update(status='abstain', facts=[])
    prediction = prediction_row(original(), result, metadata(), {'paper2026': 'a' * 64})
    assert prediction['answer_unit'] == 'kWh'
    assert all(prediction[field] == 'is_blank' for field in ('answer_value', 'ref_id', 'ref_url', 'supporting_materials'))
    validate_rows(FIELDS, [prediction], [original()], metadata(), expected_rows=1)


def test_invented_source_span_and_pdf_identity_rejected():
    for update in ({'original_quote': 'Invented source quote'}, {'source_start': 5}, {'source_sha256': 'b' * 64}):
        result = record()
        result['facts'][0].update(update)
        with pytest.raises(ContractError):
            prediction_row(original(), result, metadata(), {'paper2026': 'a' * 64})


def test_native_fallback_preserves_real_evidence_without_claiming_verified_proof():
    result = record()
    result.pop('facts')
    result['verification'] = 'unverified_native_fallback'
    prediction = prediction_row(original(), result, metadata(), {'paper2026': 'a' * 64})
    assert json.loads(prediction['supporting_materials'])[0]['quote'] == result['evidence'][0]['text']


def test_synthetic_material_fallback_selects_first_packet_without_claim_support():
    result = record()
    result['facts'] = []
    first = dict(result['evidence'][0], id='unrelated_first',
        text='This passage is unrelated to the energy claim.')
    second = dict(result['evidence'][0], id='relevant_second',
        text='Energy was 2.1 kWh, measured as “énergie”.')
    result['evidence'] = [first, second]
    result['submission']['explanation'] = 'The source reports 2.1 kWh.'
    prediction = prediction_row(original(), result, metadata(), {'paper2026': 'a' * 64})
    material = json.loads(prediction['supporting_materials'])[0]
    assert material['quote'] == first['text']
    assert material['quote'] != second['text']


def allocation(tmp_path):
    development = SharedBudget.for_workspace(tmp_path)
    credit = tmp_path / 'credit.json'
    credit.write_text(json.dumps({'authenticated': True, 'available_for_submission': '3.8',
        'held_development_reserve': '.20', 'held_historical_uncertainty': '.162631'}))
    authorization = tmp_path / 'allocation.json'
    authorization.write_text(json.dumps({'allocation': 'submission_trial_01',
        'task': 'unlabeled_kaggle_submission', 'competition': 'WattBot2026',
        'maximum_kaggle_submissions': 1, 'workspace': str(tmp_path.resolve()),
        'hard_cap': '4.00', 'working_cap': '3.60', 'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'Synthetic isolated test approval.', 'question_ids': ['test_one'],
        'permitted_candidates': ['trial_native', 'trial_scientific'], 'model': 'vendor/model',
        'credit_receipt': str(credit), 'credit_receipt_sha256': file_hash(credit),
        'development_ledger_sha256': file_hash(development.path)}))
    return development, authorization


def test_separate_trial_allocation_preserves_development_and_shared_lock(tmp_path, monkeypatch):
    development, authorization = allocation(tmp_path)
    before = development.path.read_bytes()
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    response = {'id': 'synthetic', 'usage': {'cost': '0.01'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    budget.call('trial_native', 'test_one', limits, request, pricing_verified=True,
                transport=lambda *args: response)
    assert budget.receipt()['new_actual_dollars'] == '0.01'
    assert budget.receipt()['hard_cap'] == '4.00'
    assert development.path.read_bytes() == before
    assert development.receipt()['remaining_working_dollars'] == '1.80'
    for candidate, identifier in [('development', 'test_one'), ('trial_native', 'hidden_other')]:
        with pytest.raises(ContractError, match='another task'):
            budget.call(candidate, identifier, limits, request, pricing_verified=True, transport=lambda *args: response)
    lock = development.directory / '.running.lock'
    lock.write_text('synthetic-other-worker')
    with pytest.raises(ContractError, match='shared budget lock'):
        budget.receipt()
    lock.unlink()


def test_trial_refuses_credit_shortfall_changed_history_or_reset(tmp_path):
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    credit = tmp_path / 'credit.json'
    credit.write_text('{}')
    with pytest.raises(ContractError, match='credit reconciliation changed'):
        budget.receipt()
    development.path.write_text('{}')
    with pytest.raises(ContractError, match='Development ledger changed'):
        SubmissionBudget(tmp_path, authorization)


def test_conservative_forecast_includes_all_call_costs_and_retry_ceiling():
    records = [{'actual_dollars': '.003', 'elapsed_seconds': 10} for _ in range(5)]
    limits = ModelLimit('vendor/model', '.038', '.50', 1048576,
                        max_output_tokens=8192, max_request_bytes=512000)
    result = forecast(records, limits)
    assert Decimal(result['conservative_inference_forecast']) > Decimal('.003') * 317
    assert Decimal(result['conservative_inference_forecast']) < Decimal('3.60')


def test_provider_extension_compatibility_replays_without_another_paid_request(tmp_path, monkeypatch):
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}],
               'provider': {'max_price': {'request': '0'}}}
    response = {'id': 'synthetic', 'model': limits.model, 'service_tier': 'asap', 'usage': {'cost': '.01'},
        'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '{}'}}]}
    budget.call('trial_native', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    adapter = SubmissionNativeBudget(budget, 'trial_native')
    adapter.begin('test_one')
    revised = adapter.call('kohaku_source_native', 'unused-native-closure-id', limits, request, pricing_verified=True)
    assert 'service_tier' not in revised
    assert revised['choices'] == response['choices']
    assert adapter.calls[0]['replayed'] is True
    assert budget.receipt()['new_api_calls'] == 1
    assert json.loads((budget.directory / 'response-0001.json').read_text())['service_tier'] == 'asap'


def test_timeout_resume_retains_full_liability_and_replay_ignores_no_success(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    def timeout(*arguments):
        raise TransportError('The read operation timed out', raw_response='', http_status=None)
    with pytest.raises(TransportError):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=timeout)
    held_before = Decimal(budget.receipt()['charged_dollars'])
    resumed = SubmissionBudget(tmp_path, authorization)
    assert resumed._read()['entries'][0]['status'] == 'uncertain'
    assert Decimal(resumed.receipt()['charged_dollars']) == held_before
    assert ReplayBudgetView(resumed)._read()['entries'] == []
    response = {'id': 'synthetic', 'usage': {'cost': '.01'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    resumed.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    assert Decimal(resumed.receipt()['charged_dollars']) == held_before + Decimal('.01')
    assert len(ReplayBudgetView(resumed)._read()['entries']) == 1
    with pytest.raises(TransportError):
        resumed.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=timeout)
    resumed_again = SubmissionBudget(tmp_path, authorization)
    assert resumed_again.receipt()['uncertain_requests'] == 2
    assert Decimal(resumed_again.receipt()['charged_dollars']) == held_before * 2 + Decimal('.01')


def test_transient_transport_retries_retain_each_liability_and_exact_body(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    for message in ['The read operation timed out', '<urlopen error [Errno 32] Broken pipe>']:
        def fail(*arguments):
            raise TransportError(message)
        with pytest.raises(TransportError):
            budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=fail)
        budget = SubmissionBudget(tmp_path, authorization)
    before = budget.receipt()
    assert before['uncertain_requests'] == 2
    changed = dict(request, messages=[{'role': 'user', 'content': 'changed'}])
    with pytest.raises(ContractError, match='exact frozen request'):
        budget.call('trial_scientific', 'test_one', limits, changed, pricing_verified=True, transport=fail)
    response = {'id': 'synthetic', 'usage': {'cost': '.01'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    assert Decimal(budget.receipt()['charged_dollars']) == Decimal(before['charged_dollars']) + Decimal('.01')
    assert len(ReplayBudgetView(budget)._read()['entries']) == 1


def test_live_transport_retries_are_bounded_and_fully_reserved(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    monkeypatch.setattr(budget, '_require_fidelity', lambda: None)
    monkeypatch.setattr(budget, '_require_single_writer', lambda: None)
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    dispatched = []
    def fail(body, deadline, **options):
        dispatched.append(body)
        raise TransportError('The read operation timed out')
    monkeypatch.setattr('wattbot.generation.submission_budget.submission_transport', fail)
    with pytest.raises(ContractError, match='unknown-attempt ceiling'):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True)
    receipt = budget.receipt()
    assert len(dispatched) == receipt['uncertain_requests'] == 4
    assert receipt['new_actual_dollars'] == '0'
    assert Decimal(receipt['charged_dollars']) == limits.request(request)[1] * 4
    assert all(body == dispatched[0] for body in dispatched)
    with pytest.raises(ContractError, match='unknown-attempt ceiling'):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True)


def test_nontransient_transport_failure_still_blocks(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    def fail(*arguments):
        raise TransportError('HTTP 401', raw_response='unauthorized', http_status=401)
    with pytest.raises(TransportError):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=fail)
    with pytest.raises(ContractError, match='cannot be safely'):
        SubmissionBudget(tmp_path, authorization)


def test_rate_limit_retry_obeys_provider_delay_and_retains_reservation(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    monkeypatch.setattr(budget, '_require_fidelity', lambda: None)
    monkeypatch.setattr(budget, '_require_single_writer', lambda: None)
    delays = []
    now = [1000.0]
    monkeypatch.setattr('wattbot.generation.submission_budget.time.time', lambda: now[0])
    def sleep(seconds):
        delays.append(seconds)
        now[0] += seconds
    monkeypatch.setattr('wattbot.generation.submission_budget.time.sleep', sleep)
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    response = {'id': 'synthetic', 'usage': {'cost': '.01'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    attempts = []
    def limited(body, deadline, **options):
        attempts.append(body)
        if len(attempts) == 1:
            raw = json.dumps({'error': {'code': 429, 'metadata': {'retry_after_seconds': 180}}})
            raise TransportError('HTTP 429', raw_response=raw, http_status=429)
        return response
    monkeypatch.setattr('wattbot.generation.submission_budget.submission_transport', limited)
    assert budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True) == response
    assert sum(delays) == 210
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert budget.receipt()['uncertain_requests'] == 0
    assert budget.receipt()['rate_limited_requests'] == 1
    assert Decimal(budget.receipt()['charged_dollars']) == limits.request(request)[1] + Decimal('.01')


@pytest.mark.parametrize('queries', [[], ['first'], ['first', 'second'], ['first', 'second', 'third']])
def test_recovery_query_boundary_preserves_response_and_successful_replay(tmp_path, monkeypatch, queries):
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'system', 'content': 'system'},
        {'role': 'user', 'content': 'prompt'}], 'temperature': 0, 'max_tokens': limits.max_output_tokens,
        'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}}
    proof = {'status': 'insufficient', 'missing': ['operand'], 'recovery_queries': queries,
             'explanation': 'Evidence is missing.'}
    response = {'id': 'synthetic', 'usage': {'cost': '.01'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(proof)}}]}
    budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    adapter = SubmissionProofCompletion(budget, limits, 'trial_scientific', 'test_one')
    normalized = adapter('system', 'prompt')
    assert json.loads(normalized['content']) == dict(proof, recovery_queries=queries[:2])
    assert json.loads((budget.directory / 'response-0001.json').read_text()) == response
    assert budget.receipt()['new_api_calls'] == 1
    assert adapter.calls[-1]['replayed'] is True
    assert adapter.calls[-1].get('recovery_query_bound_applied', False) is (len(queries) > 2)


def test_paid_incomplete_output_retains_cost_and_is_not_replayed_as_success(tmp_path, monkeypatch):
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    partial = {'id': 'partial', 'usage': {'cost': '.002'},
        'choices': [{'finish_reason': 'length', 'message': {'content': '{"status":'}}]}
    with pytest.raises(ContractError, match='Incomplete output'):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: partial)
    held = budget.receipt()['charged_dollars']
    resumed = SubmissionBudget(tmp_path, authorization)
    assert resumed.receipt()['incomplete_requests'] == 1
    assert Decimal(resumed.receipt()['new_actual_dollars']) == Decimal('.002')
    assert resumed.receipt()['charged_dollars'] == held
    assert ReplayBudgetView(resumed)._read()['entries'] == []
    response = {'id': 'complete', 'usage': {'cost': '.001'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    resumed.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    assert len(ReplayBudgetView(resumed)._read()['entries']) == 1
    assert Decimal(resumed.receipt()['new_actual_dollars']) == Decimal('.003')
    assert Decimal(resumed.receipt()['charged_dollars']) == Decimal(held) + Decimal('.001')
    assert json.loads((resumed.directory / 'response-0001.json').read_text()) == partial


def test_four_confirmed_429s_restart_without_spending_or_relaxing_guards(tmp_path, monkeypatch):
    from wattbot.generation.llm_io import TransportError
    from wattbot.storage import save
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    monkeypatch.setattr('wattbot.generation.submission_budget.time.time', lambda: 1000.0)
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    success = {'id': 'complete', 'usage': {'cost': '.001'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    for native_call in range(2):
        budget.call('trial_native', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: success)
    rejection = json.dumps({'error': {'code': 429, 'metadata': {'provider_name': 'Sail Research',
        'provider_error_code': 'ttft_deadline_guard', 'headers': {'Retry-After': '180'}}}})
    def reject(*arguments):
        raise TransportError('HTTP429', raw_response=rejection, http_status=429)
    for attempt in range(4):
        with pytest.raises(TransportError):
            budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=reject)
        budget = SubmissionBudget(tmp_path, authorization)
    before = budget.receipt()
    assert before['uncertain_requests'] == 0 and before['rate_limited_requests'] == 4
    assert budget.maximum_unknown_attempts_per_question == 4
    assert budget.maximum_physical_calls_per_question == 8 and budget.max_calls == 1585
    state_path = budget.directory / 'retry_state.json'
    state = json.loads(state_path.read_text())
    assert state['streak'] == 4 and state['not_before'] == 1930
    restarted = SubmissionBudget(tmp_path, authorization)
    assert restarted.receipt() == before
    assert json.loads(state_path.read_text()) == state
    save(state_path, dict(state, not_before=0))
    restarted._save_retry_state(restarted._read())
    assert json.loads(state_path.read_text())['not_before'] == 1930
    for proof_call in range(2):
        restarted.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: success)
    assert len(ReplayBudgetView(restarted)._read()['entries']) == 4
    assert Decimal(restarted.receipt()['charged_dollars']) == Decimal(before['charged_dollars']) + Decimal('.002')
    with pytest.raises(ContractError, match='physical attempt ceiling'):
        restarted.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: success)


def test_legacy_429_reclassification_preserves_review_and_full_reservation(tmp_path, monkeypatch):
    from wattbot.common import digest
    from wattbot.generation.llm_io import TransportError
    from wattbot.storage import save
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    raw = json.dumps({'error': {'code': 429, 'metadata': {'retry_after_seconds': 180}}})
    def reject(*arguments):
        raise TransportError('HTTP429', raw_response=raw, http_status=429)
    with pytest.raises(TransportError):
        budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=reject)
    data = budget._read()
    original = dict(data['entries'][0])
    prior = budget.directory / 'timeout-review-0001.json'
    save(prior, {'original_failed_entry': original})
    data['entries'][0].update(status='uncertain', uncertainty_review_sha256=file_hash(prior))
    save(budget.path, data)
    prior_bytes = prior.read_bytes()
    held = budget.receipt()['charged_dollars']
    resumed = SubmissionBudget(tmp_path, authorization)
    assert resumed.receipt()['charged_dollars'] == held
    assert resumed.receipt()['rate_limited_requests'] == 1
    assert prior.read_bytes() == prior_bytes
    assert resumed._read()['entries'][0]['request_hash'] == digest(limits.request(request)[0])


def test_rate_limit_headers_and_dates_are_not_clipped_or_misclassified():
    from wattbot.generation.submission_budget import rate_limit_details
    raw = {'error': {'code': 429, 'metadata': {'retry_after_seconds': 180}}}
    error = {'http_status': 429, 'raw_response': json.dumps(raw)}
    assert rate_limit_details(error, {'Retry-After': '600'})['retry_after_seconds'] == 600
    assert rate_limit_details(error, {'Retry-After': 'Thu, 01 Jan 1970 00:20:00 GMT'}, 1000)['retry_after_seconds'] == 200
    for field in ['id', 'usage', 'choices']:
        contaminated = dict(raw, **{field: 'possible completion or billing'})
        assert rate_limit_details(dict(error, raw_response=json.dumps(contaminated))) is None
    assert rate_limit_details(dict(error, http_status=None)) is None
    assert rate_limit_details(dict(error, raw_response='not JSON')) is None


def test_orphan_reserved_request_is_not_cleared_on_restart(tmp_path, monkeypatch):
    from wattbot.storage import save
    development, authorization = allocation(tmp_path)
    budget = SubmissionBudget(tmp_path, authorization)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    limits = ModelLimit('vendor/model', '1', '4', 200000, max_output_tokens=1024)
    request = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'test'}]}
    response = {'id': 'complete', 'usage': {'cost': '.001'},
        'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}]}
    budget.call('trial_scientific', 'test_one', limits, request, pricing_verified=True, transport=lambda *args: response)
    data = budget._read()
    entry = data['entries'][0]
    entry['status'] = 'reserved'
    entry.pop('actual_cost')
    entry.pop('usage')
    save(budget.path, data)
    (budget.directory / 'response-0001.json').unlink()
    before = budget.path.read_bytes()
    with pytest.raises(ContractError, match='requires reconciliation'):
        SubmissionBudget(tmp_path, authorization)
    assert budget.path.read_bytes() == before
    assert Decimal(budget.receipt()['charged_dollars']) == limits.request(request)[1]


def test_batch_resume_preserves_completed_prediction_and_exports_automatically(tmp_path, monkeypatch):
    import asyncio
    from wattbot.storage import save
    import wattbot.native.submission_run as runner
    output = tmp_path / 'trial'
    output.mkdir()
    originals = [original(), dict(original(), id='test_two')]
    protocol = {'question_ids': ['test_one', 'test_two'], 'reference': str(tmp_path),
        'index': str(tmp_path), 'policy': str(tmp_path), 'pdf_hashes': {'paper2026': 'a' * 64},
        'native_tag': 'trial_native', 'scientific_tag': 'trial_scientific', 'smoke_questions': 5,
        'limits': {'model': 'vendor/model', 'input_per_million': '1', 'output_per_million': '4', 'context_tokens': 200000}}
    save(output / 'protocol.json', protocol)
    provider = output / 'provider.json'
    save(provider, {'limits': protocol['limits'], 'verified': True})
    save(output / 'live_authorization.json', {'provider_receipt': str(provider), 'provider_receipt_sha256': file_hash(provider)})
    results = []
    for item in originals:
        result = record()
        result.update(id=item['id'], protocol_sha256=file_hash(output / 'protocol.json'),
            actual_dollars='.001', native_calls=[], scientific_calls=[], elapsed_seconds=1)
        result['submission']['id'] = item['id']
        results.append(result)
    (output / 'questions').mkdir()
    first = output / 'questions/test_one.json'
    save(first, results[0])
    save(output / 'checkpoint_hashes.json', {'test_one': file_hash(first)})
    first_bytes = first.read_bytes()
    called = []
    class Budget:
        cap = Decimal('3.60')
        def __init__(self, *arguments): pass
        def authorize_fidelity(self, *arguments): pass
        def authorize_single_writer(self, *arguments): pass
        def receipt(self): return {'charged_dollars': '0'}
        def _read(self): return {'entries': []}
    class Bot:
        def __init__(self, *arguments, **options): pass
        async def answer(self, question):
            called.append(question.id)
            return deepcopy(results[1])
    monkeypatch.setattr(runner, 'SubmissionBudget', Budget)
    monkeypatch.setattr(runner, 'SubmissionKohakuWattBot', Bot)
    monkeypatch.setattr(runner, 'configure_native_environment', lambda *arguments: None)
    monkeypatch.setattr(runner, 'verify_sources', lambda *arguments: None)
    monkeypatch.setattr(runner, 'current_worker_check', lambda: None)
    monkeypatch.setattr(runner, 'execution_environment', lambda: {})
    monkeypatch.setattr(runner, 'load_test', lambda *arguments: (FIELDS, originals))
    monkeypatch.setattr(runner, 'load_metadata', lambda *arguments: [dict(metadata()['paper2026'], id='paper2026')])
    monkeypatch.setattr(runner, 'export', lambda *arguments: {'automatic_export_called': True})
    assert asyncio.run(runner.run(tmp_path, output)) == {'automatic_export_called': True}
    assert called == ['test_two'] and first.read_bytes() == first_bytes
    assert set(json.loads((output / 'prediction_freeze.json').read_text())['predictions']) == {'test_one', 'test_two'}
    assert asyncio.run(runner.run(tmp_path, output)) == {'automatic_export_called': True}
    assert called == ['test_two'] and first.read_bytes() == first_bytes


def test_submission_transport_preserves_actual_retry_after_header(tmp_path, monkeypatch):
    import io
    from types import SimpleNamespace
    import urllib.error
    from wattbot.common import digest
    from wattbot.storage import save
    from wattbot.generation.submission_budget import submission_http_worker
    monkeypatch.setenv('OPENROUTER_API_KEY', 'synthetic-credential')
    monkeypatch.setattr('wattbot.generation.submission_budget.time.time', lambda: 1000.0)
    body = {'model': 'vendor/model', 'messages': [{'role': 'user', 'content': 'test'}]}
    save(tmp_path / 'global_budget.json', {'entries': [{'number': 1, 'status': 'reserved', 'request_hash': digest(body)}]})
    raw = json.dumps({'error': {'code': 429, 'metadata': {'retry_after_seconds': 180}}})
    def reject(*arguments, **options):
        raise urllib.error.HTTPError('https://openrouter.ai/api/v1/chat/completions', 429,
            'rate limited', {'Retry-After': '600'}, io.BytesIO(raw.encode()))
    monkeypatch.setattr('wattbot.generation.submission_budget.urllib.request.build_opener', lambda *arguments: SimpleNamespace(open=reject))
    messages = []
    connection = SimpleNamespace(send=messages.append, close=lambda: None)
    submission_http_worker(connection, body, 30, tmp_path)
    assert messages[0]['http_status'] == 429 and messages[0]['raw_response'] == raw
    receipt = json.loads((tmp_path / 'retry-headers-0001.json').read_text())
    assert receipt == {'request_hash': digest(body), 'headers': {'Retry-After': '600'}, 'received_at': 1000.0}
