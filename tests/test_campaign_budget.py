"""Progressive shared-campaign fiscal tests: all HTTP is substituted offline."""
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import json
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.generation.openrouter_resume import WaferLimit
from wattbot.generation.run_budget import RunBudget
from wattbot.storage import save

LIMITS = WaferLimit('deepseek/deepseek-v4.1-flash-1017', '.038', '.5', 1048576, 8192, 512000)


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    protocols, bindings, auths = {}, {}, {}
    for cohort, count in [('smoke', 3), ('full', 317)]:
        output = tmp_path / 'outputs/runs' / cohort
        output.mkdir(parents=True)
        ids = ['q222', 'q243', 'q133'] if cohort == 'smoke' else ['test_' + str(i) for i in range(count)]
        p = {'run_id': cohort, 'cohort': cohort, 'profile': 'candidate', 'question_ids': ids,
             'native_tag': cohort + '_native', 'scientific_tag': cohort + '_proof',
             'limits': asdict(LIMITS), 'native_max_output_tokens': 4096,
             'forecast': {'maximum_physical_requests': count * 4}}
        save(output / 'protocol.json', p)
        protocols[cohort] = p
        bindings[cohort] = {'output': str(output), 'protocol_sha256': file_hash(output / 'protocol.json'),
                           'question_ids': ids, 'permitted_candidates': [p['native_tag'], p['scientific_tag']],
                           'maximum_physical_requests': count * 4, 'cohort': cohort}
    grant_path = tmp_path / 'campaign.json'
    grant = {'authorized': True, 'confirmation_source': 'explicit_user_confirmation', 'confirmation': 'Offline fixture',
             'workspace': str(tmp_path), 'working_cap': '2.50', 'hard_cap': '3.00', 'reserve': '0.50',
             'maximum_physical_requests': 1280, 'runs': bindings, 'campaign_id': 'offline_campaign'}
    save(grant_path, grant)
    for cohort in protocols:
        b = bindings[cohort]
        auth = dict(authorized=True, confirmation_source='explicit_user_confirmation', confirmation='Offline fixture',
            workspace=str(tmp_path), output=b['output'], protocol_sha256=b['protocol_sha256'], question_ids=b['question_ids'],
            limits=asdict(LIMITS), provider='Wafer', permitted_candidates=b['permitted_candidates'],
            maximum_physical_requests=b['maximum_physical_requests'], working_cap='2.50', hard_cap='3.00', reserve='0.50',
            budget_mode='progressive_campaign', campaign_authorization=str(grant_path),
            campaign_authorization_sha256=file_hash(grant_path), campaign_id='offline_campaign')
        path = Path(b['output']) / 'authorization.json'
        save(path, auth)
        auths[cohort] = path
    monkeypatch.setattr(RunBudget, '_verify_preflight', lambda self: None)
    monkeypatch.setattr(RunBudget, 'authorize_single_writer', lambda *args: None)
    monkeypatch.setattr(RunBudget, '_require_single_writer', lambda *args: None)
    monkeypatch.setattr('wattbot.native.submission_run.verify_sources', lambda *args: None)
    credit_checks = []
    def credit(*args):
        credit_checks.append(True)
        return {'available_after_holds': '5.00'}
    monkeypatch.setattr('wattbot.native.submission_run.canonical_credit_route', credit)
    monkeypatch.setenv('OPENROUTER_API_KEY', 'offline-only-fixture-key')
    calls = []
    def transport(body, deadline):
        budget = state['budget']
        journal = budget._read()
        assert journal['entries'][-1]['status'] == 'reserved'
        assert budget.charged(journal) <= Decimal('2.50')
        assert (budget.directory / f'request-{len(journal["entries"]):04d}.json').exists()
        calls.append(body)
        return {'id': 'offline-response-' + str(len(calls)), 'provider': 'Wafer',
                'choices': [{'finish_reason': 'stop', 'message': {'content': '{}'}}],
                'usage': {'cost': .001, 'prompt_tokens': 10, 'completion_tokens': 2}}
    monkeypatch.setattr('wattbot.generation.transport.bounded_call', transport)
    state = {'root': tmp_path, 'bindings': bindings, 'auths': auths, 'grant': grant, 'grant_path': grant_path,
             'calls': calls, 'credit_checks': credit_checks}
    def create(cohort):
        budget = RunBudget(tmp_path, Path(bindings[cohort]['output']), auths[cohort])
        state['budget'] = budget
        return budget
    state['create'] = create
    return state


def call(budget, cohort='smoke'):
    q = 'q222' if cohort == 'smoke' else 'test_0'
    return budget.call(cohort + '_proof', q, LIMITS, {'model': LIMITS.model,
        'messages': [{'role': 'user', 'content': 'Offline fiscal test.'}], 'max_tokens': 8192, 'temperature': 0})


def test_smoke_and_full_share_one_journal_and_actual_spend(campaign):
    smoke = campaign['create']('smoke')
    call(smoke)
    full = campaign['create']('full')
    assert smoke.path == full.path
    assert full.receipt()['remaining_working_dollars'] == '2.499'
    call(full, 'full')
    assert len(full._read()['entries']) == 2
    assert full.charged(full._read()) == Decimal('.002')
    assert full.receipt()['reserve'] == '0.50'
    assert len(campaign['credit_checks']) == 2
    # Reservations were substantially larger; only actual completed charges
    # replace the holds, permitting a safely bounded later request.
    assert sum(Decimal(e['reservation_dollars']) for e in full._read()['entries']) > Decimal('.002')


def test_next_maximum_liability_cannot_cross_working_ceiling(campaign):
    budget = campaign['create']('smoke')
    data = budget._read()
    data['entries'] = [{'number': 1, 'candidate': 'full_native', 'question_id': 'test_1',
        'status': 'completed', 'reservation_dollars': '2.50', 'actual_cost': '2.499'}]
    save(budget.path, data)
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        call(budget)
    assert not campaign['calls']
    assert len(budget._read()['entries']) == 1
    assert budget.receipt()['remaining_working_dollars'] == '0.001'


def test_unknown_charge_retains_reservation_and_blocks_other_phase(campaign, monkeypatch):
    budget = campaign['create']('smoke')
    def timeout(*args): raise TimeoutError('Offline uncertain POST')
    monkeypatch.setattr('wattbot.generation.transport.bounded_call', timeout)
    with pytest.raises(ContractError, match='uncertain POST'):
        call(budget)
    entry = budget._read()['entries'][0]
    assert entry['status'] == 'failed' and 'actual_cost' not in entry
    assert budget.charged(budget._read()) == Decimal(entry['reservation_dollars'])
    with pytest.raises(ContractError, match='Unknown/failed charge retained'):
        campaign['create']('full')


def test_reserve_cannot_be_spent_when_actual_account_credit_is_low(campaign, monkeypatch):
    budget = campaign['create']('smoke')
    monkeypatch.setattr('wattbot.native.submission_run.canonical_credit_route', lambda *args: {'available_after_holds': '.50001'})
    with pytest.raises(ContractError, match='safety reserve cannot fit'):
        call(budget)
    assert not campaign['calls'] and not budget._read()['entries']


def test_smoke_physical_request_limit_is_separate_from_campaign_limit(campaign):
    budget = campaign['create']('smoke')
    data = budget._read()
    data['entries'] = [{'number': i + 1, 'candidate': 'smoke_native', 'question_id': 'q133',
        'status': 'completed', 'reservation_dollars': '.02', 'actual_cost': '.001'} for i in range(12)]
    save(budget.path, data)
    with pytest.raises(ContractError, match='Run physical request ceiling'):
        call(budget)
    assert not campaign['calls']


def test_campaign_cannot_be_widened_in_a_run_approval(campaign):
    path = campaign['auths']['smoke']
    auth = json.loads(path.read_text()); auth['working_cap'] = '2.51'; save(path, auth)
    with pytest.raises(ContractError, match='authorization required'):
        campaign['create']('smoke')


def test_campaign_journal_cannot_be_replaced_by_a_new_phase(campaign):
    smoke = campaign['create']('smoke'); call(smoke)
    data = smoke._read(); data['authorization_sha256'] = 'unrelated'; save(smoke.path, data)
    with pytest.raises(ContractError, match='journal changed'):
        campaign['create']('full')


def test_incomplete_response_holds_billed_cost_and_stops_resume(campaign, monkeypatch):
    budget = campaign['create']('smoke')
    monkeypatch.setattr('wattbot.generation.transport.bounded_call', lambda *args: {'id': 'offline-length', 'provider': 'Wafer',
        'usage': {'cost': .001}, 'choices': [{'finish_reason': 'length', 'message': {'content': '{}'}}]})
    with pytest.raises(ContractError, match='Incomplete output'):
        call(budget)
    data = budget._read(); assert data['entries'][0]['status'] == 'failed'
    assert budget.charged(data) >= Decimal(data['entries'][0]['reservation_dollars'])
    with pytest.raises(ContractError, match='Unknown/failed'):
        campaign['create']('smoke')


def test_current_price_or_account_check_failure_never_dispatches(campaign, monkeypatch):
    budget = campaign['create']('smoke')
    def failed(*args): raise ContractError('Route price changed')
    monkeypatch.setattr('wattbot.native.submission_run.canonical_credit_route', failed)
    with pytest.raises(ContractError, match='Route price changed'):
        call(budget)
    assert not campaign['calls'] and not budget._read()['entries']


def test_campaign_resume_preserves_completed_smoke_snapshot(tmp_path, monkeypatch):
    import asyncio
    import wattbot.native.submission_run as runner
    import wattbot.generation.run_budget as funding
    root = tmp_path
    smoke = root / 'outputs/runs/smoke'
    full = root / 'outputs/runs/full'
    receipts = root / 'campaign'
    for path in [smoke, full, receipts]: path.mkdir(parents=True)
    protocols = {}
    runs = {}
    for cohort, output in [('smoke', smoke), ('full', full)]:
        protocol = {'cohort': cohort, 'native_tag': cohort + '_native', 'scientific_tag': cohort + '_proof'}
        save(output / 'protocol.json', protocol)
        save(output / 'authorization.template.json', {})
        protocols[str(output)] = protocol
        runs[cohort] = {'cohort': cohort, 'output': str(output), 'protocol_sha256': file_hash(output / 'protocol.json')}
    save(smoke / 'smoke_receipt.json', {'passed': True, 'budget_snapshot': '.01'})
    save(smoke / 'smoke_review.json', {'passed': True, 'smoke_receipt_sha256': file_hash(smoke / 'smoke_receipt.json')})
    original_smoke_hash = file_hash(smoke / 'smoke_receipt.json')
    grant_path = receipts / 'authorization.json'
    save(grant_path, {'authorized': True, 'working_cap': '2.50', 'hard_cap': '3.00', 'reserve': '0.50',
        'confirmation_source': 'explicit_user_confirmation', 'confirmation': 'Offline fixture', 'campaign_id': 'offline', 'runs': runs})
    monkeypatch.setattr(runner, 'canonical_load', lambda root, output: protocols[str(output)])
    monkeypatch.setattr(runner, 'canonical_export', lambda *args: {'valid': True})
    phases = []
    async def preflight(root, output, authorization): phases.append(('preflight', str(output)))
    async def execute(root, output, authorization): phases.append(('run', str(output)))
    monkeypatch.setattr(runner, 'canonical_preflight', preflight)
    monkeypatch.setattr(runner, 'canonical_run', execute)
    class Budget:
        def __init__(self, *args): pass
        def receipt(self): return {'charged_dollars': '.02'}
    monkeypatch.setattr(funding, 'RunBudget', Budget)
    result = asyncio.run(runner.canonical_campaign(root, full, grant_path))
    assert result['state'] == 'complete'
    assert phases == [('preflight', str(full)), ('run', str(full))]
    assert file_hash(smoke / 'smoke_receipt.json') == original_smoke_hash
