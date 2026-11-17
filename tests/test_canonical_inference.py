"""Canonical lifecycle regressions. All model/transport responses are offline."""
from copy import deepcopy
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import asyncio
import json
from types import SimpleNamespace

import pytest

from wattbot.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError
from wattbot.storage import save
from wattbot.submission_run import (canonical_checkpoint, canonical_save_checkpoint,
    canonical_forecast, canonical_profile, canonical_output, canonical_prepare,
    canonical_load, canonical_run, canonical_export)
from wattbot.run_budget import RunBudget
from test_submission import record, original, metadata, FIELDS

ROOT = Path(__file__).resolve().parents[1]


def test_all_profiles_use_one_class_and_exact_paid_dependencies():
    from wattbot.submission_run import SubmissionKohakuWattBot
    from wattbot.kohaku_production import KohakuWattBot
    assert issubclass(SubmissionKohakuWattBot, KohakuWattBot)
    for name in ['baseline', 'control', 'candidate']:
        _, config, _ = canonical_profile(ROOT, name)
        assert not config['features']['scope_operand_selection']
        assert not config['features']['evidence_complete_selection']
        if name != 'baseline':
            paid = json.loads((ROOT / 'outputs/research/round2e2_paid_pilot' /
                               ('policy_CANDIDATE.json' if name == 'candidate' else 'policy_CONTROL.json')).read_text())
            assert all(paid.get(k, False) == v for k, v in config['features'].items())
        else:
            assert not config['features']['controlled_experiment']
            assert config['features']['source_span_selection']


def test_forecast_includes_native_proof_all_attempts_and_reserve():
    _, config, _ = canonical_profile(ROOT, 'candidate')
    f = canonical_forecast(config, 317)
    assert f['maximum_physical_requests'] == 1268
    assert f['native_requests_maximum'] == f['proof_requests_maximum'] == 634
    input_cost = Decimal(520192) * Decimal('.038') / 1000000
    assert Decimal(f['strict_cost_upper_bound']) == 634 * (2 * input_cost + Decimal(12288) * Decimal('.5') / 1000000)
    assert Decimal(f['required_working_cap']) >= Decimal(f['strict_cost_upper_bound'])
    assert Decimal(f['required_total_allocation']) - Decimal(f['required_working_cap']) == Decimal('.05')
    assert canonical_forecast(config, 3)['maximum_physical_requests'] == 12


@pytest.mark.parametrize('path', ['submission.csv', 'outputs/submission/trial_01',
                                  'outputs/research/pilot', 'outputs/runs'])
def test_canonical_output_cannot_target_baseline_or_historical_runs(path):
    with pytest.raises(ContractError, match='distinct directory'):
        canonical_output(ROOT, ROOT / path)


def lifecycle_fixture(tmp_path):
    out = tmp_path / 'outputs/runs/test'
    (out / 'questions').mkdir(parents=True)
    save(out / 'protocol.json', {'test': 'offline'})
    protocol = {'question_ids': ['test_one'], 'pdf_hashes': {'paper2026': 'a' * 64},
                'policy': str(out / 'policy.json')}
    return out, protocol


def test_checkpoint_crash_adoption_no_rewrite_or_inference(tmp_path):
    out, p = lifecycle_fixture(tmp_path)
    result = canonical_save_checkpoint(out, p, record())
    sha = file_hash(out / 'questions/test_one.json')
    assert result['submission']['answer_value'] == '2.1'
    assert canonical_checkpoint(out, p, 'test_one')['submission'] == result['submission']
    save(out / 'checkpoint_hashes.json', {})
    assert canonical_checkpoint(out, p, 'test_one')['id'] == 'test_one'
    assert file_hash(out / 'questions/test_one.json') == sha
    assert json.loads((out / 'checkpoint_hashes.json').read_text())['test_one'] == sha


@pytest.mark.parametrize('corruption', ['data', 'protocol', 'receipt', 'missing', 'outside'])
def test_checkpoint_provenance_corruption_blocks_resume(tmp_path, corruption):
    out, p = lifecycle_fixture(tmp_path)
    canonical_save_checkpoint(out, p, record())
    if corruption == 'data':
        data = json.loads((out / 'questions/test_one.json').read_text())
        data['submission']['answer_value'] = '999'
        save(out / 'questions/test_one.json', data)
    elif corruption == 'protocol': save(out / 'protocol.json', {'changed': True})
    elif corruption == 'receipt':
        save(out / 'checkpoint_hashes.json', {})
        save(out / 'questions/test_one.receipt.json', {})
    elif corruption == 'missing': (out / 'questions/test_one.json').unlink()
    else:
        with pytest.raises(ContractError, match='outside run'):
            canonical_checkpoint(out, p, 'not_authorized')
        return
    with pytest.raises(ContractError):
        canonical_checkpoint(out, p, 'test_one')


def test_full_resume_skips_real_checkpoint_and_exports_only_within_run(tmp_path, monkeypatch):
    import wattbot.submission_run as runner
    import wattbot.run_budget as funding
    import wattbot.openrouter_resume as route
    out, p = lifecycle_fixture(tmp_path)
    db = tmp_path / 'native.db'
    db.write_bytes(b'original frozen index')
    p.update(profile='baseline', cohort='full', index=str(tmp_path), reference=str(tmp_path),
             native_tag='native', scientific_tag='scientific',
             limits=asdict(ModelLimit('vendor/model', '.038', '.5', 1048576, 8192, 512000)))
    r = canonical_save_checkpoint(out, p, record())
    monkeypatch.setattr(runner, 'canonical_load', lambda *args: p)
    monkeypatch.setattr(runner, 'canonical_profile', lambda *args: (None, {}, None))
    monkeypatch.setattr(runner, 'canonical_inputs', lambda *args: (FIELDS, [original()]))
    monkeypatch.setattr(runner, 'load_metadata', lambda *args: list(metadata().values()))
    monkeypatch.setattr(runner, 'current_worker_check', lambda: {})
    monkeypatch.setattr(runner, 'configure_native_environment', lambda *args: {})
    monkeypatch.setattr(route, 'load_openrouter', lambda *args: None)
    class Budget:
        def __init__(self, *args): pass
        def receipt(self): return {'physical_requests': 0}
    monkeypatch.setattr(funding, 'RunBudget', Budget)
    class Bot:
        def __init__(self, *args, **kwargs): pass
        async def answer(self, question): raise AssertionError('checkpoint must skip inference')
    monkeypatch.setattr(runner, 'SubmissionKohakuWattBot', Bot)
    result = asyncio.run(canonical_run(tmp_path, out, tmp_path / 'authorization.json'))
    assert result['valid']
    assert (out / 'submission.csv').is_file()
    assert not (tmp_path / 'submission.csv').exists()
    assert not (tmp_path / 'outputs/submission').exists()
    assert db.read_bytes() == b'original frozen index'


def test_canonical_real_loop_records_source_rejection_as_explicit_abstention(tmp_path, monkeypatch):
    import wattbot.submission_run as runner
    import wattbot.run_budget as funding
    import wattbot.openrouter_resume as route
    out, p = lifecycle_fixture(tmp_path)
    db = tmp_path / 'native.db'
    db.write_bytes(b'original frozen index')
    p.update(profile='candidate', cohort='smoke', index=str(tmp_path), reference=str(tmp_path),
             native_tag='native', scientific_tag='scientific', compatibility_digest='source',
             limits=asdict(ModelLimit('vendor/model', '.038', '.5', 1048576, 8192, 512000)))
    monkeypatch.setattr(runner, 'canonical_load', lambda *args: p)
    monkeypatch.setattr(runner, 'canonical_profile', lambda *args: (None, {}, None))
    monkeypatch.setattr(runner, 'canonical_inputs', lambda *args: (FIELDS, [original()]))
    monkeypatch.setattr(runner, 'load_metadata', lambda *args: list(metadata().values()))
    monkeypatch.setattr(runner, 'current_worker_check', lambda: {})
    monkeypatch.setattr(runner, 'configure_native_environment', lambda *args: {})
    monkeypatch.setattr(route, 'load_openrouter', lambda *args: None)
    class Budget:
        def __init__(self, *args): pass
        def receipt(self): return {'physical_requests': 0}
        def _read(self): return {'entries': []}
    monkeypatch.setattr(funding, 'RunBudget', Budget)
    class Bot:
        def __init__(self, *args, **kwargs): pass
        async def answer(self, question):
            error = EvidenceError('missing_evidence', 'Cannot prove metric')
            error.proof_attempts = [{'issues': ['source rejected']}]
            error.native_control = record()['submission']
            raise error
    monkeypatch.setattr(runner, 'SubmissionKohakuWattBot', Bot)
    result = asyncio.run(canonical_run(tmp_path, out, tmp_path / 'authorization.json'))
    assert result['valid']
    saved = json.loads((out / 'questions/test_one.json').read_text())
    assert saved['status'] == 'abstain'
    assert saved['submission']['answer_value'] == 'is_blank'
    assert saved['verification'] == 'unresolved_source_bound_proof'
    assert json.loads((out / 'smoke_receipt.json').read_text())['passed'] is False


def test_draft_authorization_rejected_before_journal_creation(tmp_path):
    out = tmp_path / 'outputs/runs/draft'
    out.mkdir(parents=True)
    save(out / 'protocol.json', {'forecast': {}, 'question_ids': []})
    auth = out / 'authorization.json'
    save(auth, {'authorized': False})
    with pytest.raises(ContractError, match='Explicit run-specific authorization'):
        RunBudget(tmp_path, out, auth)
    assert not (tmp_path / 'outputs/research/backbone_api_budget').exists()


def test_run_budget_uses_existing_durable_transport_and_blocks_transport_override():
    budget = RunBudget.__new__(RunBudget)
    with pytest.raises(ContractError, match='replacement HTTP transport'):
        budget.call('test', 'q', None, {}, transport=lambda *args: {})


def test_live_journal_unknown_liabilities_and_scope_are_not_reclassified(tmp_path):
    budget = RunBudget.__new__(RunBudget)
    budget.path = tmp_path / 'journal.json'
    budget.hard_cap, budget.cap, budget.max_calls = Decimal('1'), Decimal('.95'), 4
    budget.authorization_hash = 'pinned'
    budget.approval = {'permitted_candidates': ['native', 'proof']}
    budget.protocol = {'question_ids': ['q']}
    entry = {'number': 1, 'candidate': 'native', 'question_id': 'q', 'status': 'failed', 'reservation_dollars': '.02'}
    data = {'schema': 1, 'hard_cap': '1', 'working_cap': '.95', 'max_calls': 4,
            'authorization_sha256': 'pinned', 'legacy': [], 'entries': [entry]}
    save(budget.path, data)
    assert budget.charged(budget._read()) == Decimal('.02')
    entry['question_id'] = 'unauthorized'
    save(budget.path, data)
    with pytest.raises(ContractError, match='Invalid run-scoped journal'):
        budget._read()


def test_stable_cli_does_not_call_legacy_trial_export(monkeypatch, tmp_path):
    import wattbot.submission_run as runner
    from wattbot.cli import main
    seen = []
    monkeypatch.setattr(runner, 'canonical_main', lambda root, args: seen.append((args.action, args.profile, args.cohort)) or {'offline': True})
    monkeypatch.setattr(runner, 'export', lambda *args: (_ for _ in ()).throw(AssertionError('legacy export forbidden')))
    main(['inference', 'prepare', '--profile', 'candidate', '--cohort', 'full', '--output', str(tmp_path)])
    assert seen == [('prepare', 'candidate', 'full')]
