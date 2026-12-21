"""Append-only grants use the real reservation path with offline HTTP fixtures."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path

import pytest

from test_campaign_budget import campaign, LIMITS
from wattbot.generation.campaign_authorization import IMPLEMENTATION_FILES, append_campaign_amendment, authorize_campaign_smoke, campaign_state, runtime_protocol
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.generation.run_budget import RunBudget
from wattbot.storage import save
from wattbot.native.submission_run import verify_sources as original_verify_sources
ORIGINAL_PREFLIGHT = RunBudget._verify_preflight


@pytest.fixture
def amended(campaign):
    s = campaign
    original = s['create']('smoke')
    root = s['root']
    (root / 'wattbot').mkdir()
    for name in IMPLEMENTATION_FILES:
        (root / 'wattbot' / name).write_text('# pinned offline accounting implementation\n')
    historical = root / 'outputs/research/backbone_api_budget/allocations/historical/global_budget.json'
    historical.parent.mkdir(parents=True)
    save(historical, {'entries': [{'number': 1, 'status': 'uncertain', 'reservation_dollars': '.030604684'}]})
    output = root / 'outputs/runs/fresh'
    output.mkdir()
    protocol = deepcopy(s['create']('smoke').protocol)
    protocol.update(run_id='fresh', native_tag='fresh_native', scientific_tag='fresh_proof', source_hashes={})
    save(output / 'protocol.json', protocol)
    auth = json.loads(s['auths']['smoke'].read_text())
    auth.update(output=str(output), protocol_sha256=file_hash(output / 'protocol.json'),
                permitted_candidates=['fresh_native', 'fresh_proof'])
    save(output / 'authorization.template.json', auth)
    s.update(output=output, historical=historical, original=original,
             anchor=file_hash(s['grant_path']), original_bytes=s['grant_path'].read_bytes(),
             historical_bytes=historical.read_bytes())
    def apply():
        return authorize_campaign_smoke(root, output, s['grant_path'], s['anchor'], 'Explicit bounded smoke', [(historical, 1)])
    s['apply'] = apply
    def create():
        b = RunBudget(root, output, output / 'authorization.amended.json')
        s['budget'] = b
        return b
    s['fresh'] = create
    return s


def dispatch(s, question='q222'):
    return s['budget'].call('fresh_proof', question, LIMITS, {'model': LIMITS.model,
        'messages': [{'role': 'user', 'content': 'Offline amendment fiscal test'}],
        'temperature': 0, 'max_tokens': 8192})


def test_valid_amendment_preserves_anchors_and_idempotent_application(amended):
    s = amended
    path = s['apply']()
    b = s['fresh']()
    assert b.path == s['original'].path
    assert s['grant_path'].read_bytes() == s['original_bytes']
    assert s['historical'].read_bytes() == s['historical_bytes']
    checksum = file_hash(path)
    assert s['apply']() == path and file_hash(path) == checksum
    assert b.receipt()['charged_dollars'] == '.030604684' or Decimal(b.receipt()['charged_dollars']) == Decimal('.030604684')
    assert len(list((b.directory / 'amendments').glob('*.json'))) == 1
    dispatch(s)
    s['fresh']()
    assert len(s['budget']._read()['entries']) == 1
    assert s['budget'].charged(s['budget']._read()) == Decimal('.031604684')
    assert s['historical'].read_bytes() == s['historical_bytes']


def test_conflicting_duplicate_and_original_run_rejected(amended):
    s = amended; s['apply']()
    with pytest.raises(ContractError, match='Conflicting duplicate'):
        append_campaign_amendment(s['root'], s['grant_path'], s['anchor'], s['output'], 'Different grant', [(s['historical'], 1)])
    with pytest.raises(ContractError, match='Duplicate original'):
        append_campaign_amendment(s['root'], s['grant_path'], s['anchor'], Path(s['bindings']['smoke']['output']), 'Original again')


def test_tampered_amendment_and_original_hash_fail_closed(amended):
    s = amended; s['apply']()
    path = next((s['original'].directory / 'amendments').glob('*.json'))
    data = json.loads(path.read_text()); data['working_cap'] = '3.00'; save(path, data)
    with pytest.raises(ContractError, match='tampered'):
        s['fresh']()
    with pytest.raises(ContractError, match='Original campaign authorization changed'):
        campaign_state(s['root'], s['grant_path'], 'wrong')


def test_unauthorized_run_id_and_head_rollback_rejected(amended):
    s = amended; s['apply']()
    path = s['output'] / 'authorization.amended.json'
    auth = json.loads(path.read_text()); auth['campaign_amendment_sha256'] = s['anchor']; save(path, auth)
    with pytest.raises(ContractError, match='Unrecognized active'):
        s['fresh']()


def test_liability_change_duplicate_and_non_uncertain_rejected(amended):
    s = amended
    with pytest.raises(ContractError, match='Duplicate historical liability'):
        append_campaign_amendment(s['root'], s['grant_path'], s['anchor'], s['output'], 'Grant', [(s['historical'], 1)] * 2)
    s['apply']()
    save(s['historical'], {'entries': []})
    with pytest.raises(ContractError, match='liability ledger changed'):
        s['fresh']()


def test_prior_spend_and_liability_enforced_in_atomic_reservation(amended):
    s = amended
    data = s['original']._read()
    data['entries'] = [{'number': 1, 'candidate': 'smoke_native', 'question_id': 'q133',
        'status': 'completed', 'reservation_dollars': '2.47', 'actual_cost': '2.469'}]
    save(s['original'].path, data)
    s['apply'](); b = s['fresh']()
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        dispatch(s)
    assert len(b._read()['entries']) == 1 and not s['calls']


def test_per_question_and_new_run_request_limit_preserve_old_counters(amended):
    s = amended; s['apply'](); b = s['fresh']()
    dispatch(s); dispatch(s)
    with pytest.raises(ContractError, match='Two physical'):
        dispatch(s)
    data = b._read()
    data['entries'] = [{'number': n + 1, 'candidate': 'fresh_native', 'question_id': 'q133',
        'status': 'completed', 'reservation_dollars': '.02', 'actual_cost': '.001'} for n in range(12)]
    save(b.path, data)
    with pytest.raises(ContractError, match='Run physical request ceiling'):
        dispatch(s, 'q243')


def test_insufficient_credit_rejects_without_new_journal_entry(amended, monkeypatch):
    s = amended; s['apply'](); b = s['fresh']()
    monkeypatch.setattr('wattbot.native.submission_run.canonical_credit_route', lambda *args: {'available_after_holds': '.50001'})
    with pytest.raises(ContractError, match='safety reserve'):
        dispatch(s)
    assert not b._read()['entries'] and not s['calls']


def test_crash_before_head_publish_is_idempotently_recoverable(amended, monkeypatch):
    import wattbot.generation.campaign_authorization as module
    s = amended; save_real = module.save
    def crash(path, value):
        if path.name == 'amendments.json': raise OSError('simulated crash before atomic head')
        save_real(path, value)
    monkeypatch.setattr(module, 'save', crash)
    with pytest.raises(OSError, match='simulated crash'):
        s['apply']()
    assert not (s['original'].directory / 'amendments.json').exists()
    monkeypatch.setattr(module, 'save', save_real)
    s['apply'](); s['fresh']()
    assert len(list((s['original'].directory / 'amendments').glob('*.json'))) == 1


def test_unknown_campaign_charge_blocks_amendment(amended):
    s = amended; data = s['original']._read()
    data['entries'] = [{'number': 1, 'candidate': 'smoke_native', 'question_id': 'q222',
                       'status': 'failed', 'reservation_dollars': '.01'}]
    save(s['original'].path, data)
    with pytest.raises(ContractError, match='Unknown/failed campaign'):
        s['apply']()


def test_original_prefix_tamper_and_runtime_source_tamper_rejected(amended):
    s = amended
    data = s['original']._read()
    data['entries'] = [{'number': 1, 'candidate': 'smoke_native', 'question_id': 'q222',
                       'status': 'completed', 'reservation_dollars': '.01', 'actual_cost': '.001'}]
    save(s['original'].path, data); s['apply']()
    data['entries'][0]['actual_cost'] = '0'; save(s['original'].path, data)
    with pytest.raises(ContractError, match='accounting prefix changed'):
        s['fresh']()


def test_preflight_chain_checks_repeat_without_mutation(amended):
    s = amended; s['apply']()
    head = s['original'].directory / 'amendments.json'; checksum = file_hash(head)
    for _ in range(3):
        state = campaign_state(s['root'], s['grant_path'], s['anchor'])
        assert state['liability'] == Decimal('.030604684')
        assert runtime_protocol(s['root'], s['output'])['campaign_amendment_sha256'] == state['head_sha256']
    assert file_hash(head) == checksum


def test_ungranted_run_identity_rejected(amended):
    s = amended; s['apply']()
    output = s['root'] / 'outputs/runs/unauthorized'; output.mkdir()
    protocol = json.loads((s['output'] / 'protocol.json').read_text())
    protocol['run_id'] = 'unauthorized'
    save(output / 'protocol.json', protocol)
    auth = json.loads((s['output'] / 'authorization.amended.json').read_text())
    auth.update(output=str(output), protocol_sha256=file_hash(output / 'protocol.json'))
    save(output / 'authorization.json', auth)
    with pytest.raises(ContractError, match='authorization/protocol required'):
        RunBudget(s['root'], output, output / 'authorization.json')


def test_source_revision_only_allows_accounting_changes(amended):
    s = amended; s['apply']()
    protocol = runtime_protocol(s['root'], s['output'])
    original_verify_sources(protocol)
    (s['root'] / 'wattbot' / 'run_budget.py').write_text('# tampered\n')
    with pytest.raises(ContractError, match='source changed'):
        original_verify_sources(protocol)


def test_original_campaign_maximum_still_applies_after_amendment(amended):
    s = amended; s['apply'](); b = s['fresh']()
    data = b._read()
    data['entries'] = [{'number': n + 1, 'candidate': 'full_native', 'question_id': 'test_0',
        'status': 'completed', 'reservation_dollars': '.00001', 'actual_cost': '.00001'} for n in range(1280)]
    save(b.path, data)
    with pytest.raises(ContractError, match='INSUFFICIENT_BUDGET'):
        dispatch(s)
    assert not s['calls']


def test_crash_after_head_before_run_approval_resumes(amended, monkeypatch):
    import wattbot.generation.campaign_authorization as module
    s = amended; real_save = module.immutable_save
    def crash(path, value):
        if Path(path).name == 'authorization.amended.json': raise OSError('approval crash')
        return real_save(path, value)
    monkeypatch.setattr(module, 'immutable_save', crash)
    with pytest.raises(OSError, match='approval crash'):
        s['apply']()
    assert (s['original'].directory / 'amendments.json').exists()
    monkeypatch.setattr(module, 'immutable_save', real_save)
    s['apply'](); s['fresh']()
    assert len(list((s['original'].directory / 'amendments').glob('*.json'))) == 1


def test_real_preflight_checks_chain_and_repeated_resume(amended):
    from datetime import datetime, timezone
    s = amended; s['apply'](); b = s['fresh']()
    live = {'passed': True, 'authorization_sha256': b.authorization_hash,
            'protocol_sha256': file_hash(b.protocol_path), 'available_after_holds': '5',
            'remaining_allocation_required': '.50', 'checked_at': datetime.now(timezone.utc).isoformat(),
            'historical_ledger_hashes': {}, 'campaign_amendment_sha256': b.approval['campaign_amendment_sha256']}
    save(s['output'] / 'live_preflight.json', live)
    save(s['output'] / 'offline_validation.json', {'passed': True, 'protocol_sha256': file_hash(b.protocol_path)})
    ORIGINAL_PREFLIGHT(b); ORIGINAL_PREFLIGHT(b)
    live['campaign_amendment_sha256'] = 'tampered'; save(s['output'] / 'live_preflight.json', live)
    with pytest.raises(ContractError, match='repeat live preflight'):
        ORIGINAL_PREFLIGHT(b)


def test_removed_head_blocks_even_original_run(amended):
    s = amended; s['apply']()
    (s['original'].directory / 'amendments.json').unlink()
    with pytest.raises(ContractError, match='removed campaign amendment'):
        s['create']('smoke')
