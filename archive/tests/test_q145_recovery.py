"""Offline narrow-recovery bounds and original successful native replay."""
from decimal import Decimal
import json
from pathlib import Path

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot_research.q145_recovery import RecoveryBudget, verify_checkpoints
import wattbot_research.q145_recovery as recovery_module
from wattbot.storage import save
from wattbot.generation.submission_budget import ReplayBudgetView
from wattbot.native.submission_run import SubmissionNativeBudget


@pytest.fixture
def recovery(tmp_path):
    budget = object.__new__(RecoveryBudget)
    budget.recovery_path = tmp_path / 'authorization.json'
    baseline = {'entries': [{'number': number, 'question_id': 'q145',
        'status': 'rate_limited', 'reservation_dollars': '.01'} for number in range(1, 9)], 'legacy': []}
    save(tmp_path / 'ledger_before.json', baseline)
    approval = {'confirmation_source': 'explicit_user_confirmation', 'question_id': 'q145',
        'maximum_new_physical_requests': 8, 'maximum_new_conservative_exposure': '.15',
        'original_hard_cap': '4.00', 'reserve': '0.40',
        'implementation_sha256': file_hash(Path(recovery_module.__file__)),
        'ledger_before_sha256': file_hash(tmp_path / 'ledger_before.json'),
        'baseline_guarded_exposure': '.08', 'available_new_credit': '2'}
    save(budget.recovery_path, approval)
    budget.recovery_hash = file_hash(budget.recovery_path)
    budget.recovery = approval
    budget.route = {'baseline_guarded_exposure': '.08', 'available_new_account_exposure': '2'}
    return budget, baseline


def test_authorized_scope_preserves_old_eight_and_global_ceiling(recovery):
    budget, data = recovery
    original = json.dumps(data)
    budget.guard_recovery(data, 'q145', Decimal('.02'))
    assert json.dumps(data) == original
    assert budget.maximum_physical_calls_per_question == 8
    assert budget.hard_cap == Decimal('4') and budget.working_cap == Decimal('3.60')


def test_recovery_rejects_other_question_and_modified_old_attempt(recovery):
    budget, data = recovery
    with pytest.raises(ContractError, match='authorization changed'):
        budget.guard_recovery(data, 'q147', Decimal('.01'))
    data['entries'][0]['status'] = 'completed'
    with pytest.raises(ContractError, match='Historical entries changed'):
        budget.guard_recovery(data, 'q145', Decimal('.01'))


def test_new_physical_cap_survives_restart(recovery):
    budget, data = recovery
    data['entries'] += [{'number': number, 'question_id': 'q145', 'status': 'completed',
        'reservation_dollars': '.001', 'actual_cost': '.0001'} for number in range(9, 17)]
    with pytest.raises(ContractError, match='physical request ceiling'):
        budget.guard_recovery(data, 'q145', Decimal('.001'))


def test_conservative_cap_counts_full_reservations_not_completed_cost(recovery):
    budget, data = recovery
    data['entries'].append({'number': 9, 'question_id': 'q145', 'status': 'completed',
        'reservation_dollars': '.14', 'actual_cost': '.001'})
    with pytest.raises(ContractError, match='conservative exposure ceiling'):
        budget.guard_recovery(data, 'q145', Decimal('.02'))


def test_uncertain_new_attempt_cannot_authorize_another_retry(recovery):
    budget, data = recovery
    data['entries'].append({'number': 9, 'question_id': 'q145', 'status': 'uncertain',
        'reservation_dollars': '.01'})
    with pytest.raises(ContractError, match='Unresolved new recovery'):
        budget.guard_recovery(data, 'q145', Decimal('.01'))


@pytest.mark.parametrize('integrity_bound', [False, True])
def test_original_native_receipt_replay_requires_integrity_without_paid_dispatch(tmp_path, integrity_bound):
    limits = ModelLimit(model='deepseek/deepseek-v4.1-flash-1017', input_per_million='.038',
        output_per_million='.5', context_tokens=1048576, max_output_tokens=8192,
        max_request_bytes=512000, deadline_seconds=120)
    kwargs = {'model': limits.model, 'messages': [{'role': 'user', 'content': 'source'}]}
    body, reserve = limits.request(dict(kwargs, provider={'max_price': {'request': '0'}}))
    entry = {'number': 301, 'candidate': 'native', 'question_id': 'q145', 'status': 'completed',
        'request_hash': digest(body), 'usage': {'cost': '.001'}, 'actual_cost': '.001', 'seconds': 1}
    save(tmp_path / 'request-0301.json', body)
    response = {'id': 'original-native', 'usage': entry['usage']}
    save(tmp_path / 'response-0301.json', response)
    if integrity_bound:
        entry['response_digest'] = digest(response)
    class FakeBudget:
        directory = tmp_path
        def _read(self):
            return {'entries': [entry, dict(entry, number=303, candidate='proof', status='rate_limited')]}
        def call(self, *args, **kwargs):
            raise AssertionError('Successful native checkpoint must never be rerun')
    native = SubmissionNativeBudget(ReplayBudgetView(FakeBudget()), 'native')
    native.begin('q145')
    if not integrity_bound:
        with pytest.raises(ContractError, match='REPLAY_INTEGRITY_UNAVAILABLE'):
            native.call('kohaku_source_native', 'q145', limits, kwargs)
        assert native.calls == []
        return
    assert native.call('kohaku_source_native', 'q145', limits, kwargs)['id'] == 'original-native'
    assert native.calls[0]['replayed'] is True


def test_checkpoint_integrity_requires_only_q145_missing(tmp_path):
    questions = tmp_path / 'questions'
    questions.mkdir()
    save(questions / 'q147.json', {'answer': 'original'})
    hashes = {'q147': file_hash(questions / 'q147.json')}
    verify_checkpoints(tmp_path, {'question_ids': ['q145', 'q147']}, hashes)
    save(questions / 'q147.json', {'answer': 'changed'})
    with pytest.raises(ContractError, match='checkpoint changed'):
        verify_checkpoints(tmp_path, {'question_ids': ['q145', 'q147']}, hashes)
