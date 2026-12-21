"""Canonical lifecycle regressions. All model/transport responses are offline."""
from copy import deepcopy
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import asyncio
import json
from types import SimpleNamespace

import pytest

from wattbot.generation.api_budget import ModelLimit
from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError
from wattbot.storage import save
from wattbot.native.submission_run import canonical_checkpoint, canonical_save_checkpoint, canonical_forecast, canonical_profile, canonical_output, canonical_prepare, canonical_inputs, canonical_load, canonical_run, canonical_export, _historical_outstanding_liability
from wattbot.generation.run_budget import RunBudget
from test_submission import record, original, metadata, FIELDS

ROOT = Path(__file__).resolve().parents[2]


def test_all_profiles_use_one_class_and_exact_paid_dependencies():
    from wattbot.native.submission_run import SubmissionKohakuWattBot
    from wattbot.native.kohaku_production import KohakuWattBot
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


def test_answer_contract_candidate_is_opt_in_and_matches_frozen_dense_baseline():
    _, baseline, _ = canonical_profile(ROOT, 'baseline')
    _, challenger, _ = canonical_profile(ROOT, 'answer_contract_candidate')
    assert baseline['features'] == challenger['features']
    for key in ('model', 'provider', 'temperature', 'reasoning_enabled', 'limits',
                'native_max_output_tokens', 'native_attempts', 'proof_attempts',
                'evidence_ordering', 'question_requirement_planning',
                'semantic_evidence_chains_enabled', 'evidence_gap_recovery_enabled',
                'smoke_ids'):
        assert baseline[key] == challenger[key]
    assert challenger['native_question_prompt_version'] == 'answer_contract_clarity_v1'
    assert challenger['native_answer_contract_version'] == 'clarity_boolean_v1'
    assert baseline.get('native_question_prompt_version', 'baseline') == 'baseline'
    assert baseline.get('native_answer_contract_version', 'baseline') == 'baseline'


def test_proof_only_profile_is_separate_and_keeps_proof_rejection_enabled():
    _, proof, _ = canonical_profile(ROOT, 'proof_only')
    _, candidate, _ = canonical_profile(ROOT, 'candidate')
    _, semantic, _ = canonical_profile(ROOT, 'semantic_candidate')
    assert proof['profile'] == 'proof_only'
    assert proof['features']['source_operand_verification'] is False
    assert proof['reject_native_fallback'] is True
    assert proof['semantic_candidate_serializer'] is True
    assert proof['answer_head'] == candidate['answer_head'] == semantic['answer_head'] == 'source_bound_scientific'
    assert proof['model'] == candidate['model'] == semantic['model']
    assert proof['question_requirement_planning'] is False
    assert proof['semantic_evidence_chains_enabled'] is False
    assert proof['evidence_gap_recovery_enabled'] is False


def test_no_categorical_rewrite_profile_is_opt_in_and_keeps_original_profiles_frozen():
    _, no_rewrite, _ = canonical_profile(ROOT, 'proof_only_no_categorical_rewrite')
    _, proof, _ = canonical_profile(ROOT, 'proof_only')
    _, candidate, _ = canonical_profile(ROOT, 'candidate')
    _, semantic, _ = canonical_profile(ROOT, 'semantic_candidate')
    assert no_rewrite['answer_serialization_mode'] == 'proof_answer_value'
    assert no_rewrite['semantic_candidate_serializer'] is False
    assert no_rewrite['reject_native_fallback'] is True
    assert no_rewrite['features']['source_operand_verification'] is False
    assert no_rewrite['features']['table_geometry_adapter'] is False
    assert proof['semantic_candidate_serializer'] is True
    assert 'answer_serialization_mode' not in proof
    assert candidate['profile'] == 'candidate' and semantic['profile'] == 'semantic_candidate'
    assert 'answer_serialization_mode' not in candidate and 'answer_serialization_mode' not in semantic


def test_stage2_scope_fallback_profile_is_separate_fail_closed_opt_in():
    _, scope_free, _ = canonical_profile(ROOT, 'proof_only_no_rewrite_no_scope_fallback')
    _, stage1, _ = canonical_profile(ROOT, 'proof_only_no_categorical_rewrite')
    _, proof, _ = canonical_profile(ROOT, 'proof_only')
    assert scope_free['preserve_categorical_scope_fallback'] is False
    assert scope_free['answer_serialization_mode'] == 'proof_answer_value'
    assert scope_free['reject_native_fallback'] is True
    assert scope_free['semantic_candidate_serializer'] is False
    assert scope_free['features']['source_operand_verification'] is False
    assert stage1.get('preserve_categorical_scope_fallback', True) is True
    assert proof.get('preserve_categorical_scope_fallback', True) is True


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


def test_semantic_candidate_is_canonical_and_forecast_reserves_all_adapter_calls():
    config = json.loads((ROOT / 'configs/inference/semantic_candidate.json').read_text())
    assert config['model'] == 'deepseek/deepseek-v4.1-flash-1017'
    assert config['provider'] == 'Wafer'
    assert config['question_requirement_planning']
    assert config['semantic_evidence_chains_enabled']
    assert config['evidence_gap_recovery_enabled']
    assert config['semantic_architecture_version'] == 'baseline_first_optional_recovery_v2'
    assert config['optional_semantic_recovery_enabled'] is True
    assert config['step1_native_query_expansion_enabled'] is False
    assert config['semantic_proof_integration_enabled'] is False
    forecast = canonical_forecast(config, 3)
    assert forecast['maximum_physical_calls_per_question'] == 8
    assert forecast['maximum_physical_requests'] == 24
    assert forecast['proof_requests_maximum'] == 9
    assert forecast['enhanced_answer_retry_requests_maximum'] == 3
    assert forecast['semantic_planner_requests_maximum'] == 3
    assert forecast['semantic_assessor_requests_maximum'] == 6
    assert Decimal(forecast['required_total_allocation']) - Decimal(forecast['required_working_cap']) == Decimal('.05')
    assert Decimal(forecast['strict_cost_upper_bound']) == Decimal('0.389491104')
    full = canonical_forecast(config, 317)
    assert full['maximum_physical_requests'] == 2536
    assert full['required_working_cap'] == '41.16'
    assert full['required_total_allocation'] == '41.21'
    assert canonical_forecast(config, 25)['required_total_allocation'] == '3.30'
    candidate = canonical_forecast(canonical_profile(ROOT, 'candidate')[1], 3)
    assert Decimal(candidate['strict_cost_upper_bound']) == Decimal('0.274071552')
    assert Decimal(forecast['strict_cost_upper_bound']) + Decimal(candidate['strict_cost_upper_bound']) == Decimal('0.663562656')


@pytest.mark.parametrize(('status', 'actual', 'expected'), [
    ('reserved', None, Decimal('.001526892')),
    ('failed', '.0005', Decimal('.001026892')),
    ('uncertain', None, Decimal('.001526892')),
    ('legacy_unknown_state', None, Decimal('.001526892')),
    ('completed', '.0012', Decimal(0)),
])
def test_historical_allocation_keeps_unknown_exposure_as_fresh_run_hold(status, actual, expected):
    entry = {'number': 1, 'candidate': 'canonical_prior_planner', 'question_id': 'q243',
             'status': status, 'reservation_dollars': '.001526892'}
    if actual is not None:
        entry['actual_cost'] = actual
    journal = {'schema': 1, 'entries': [entry], 'legacy': []}
    assert _historical_outstanding_liability(journal) == expected


@pytest.mark.parametrize('journal', [
    {'schema': 2, 'entries': [], 'legacy': []},
    {'schema': 1, 'entries': [{'number': 2, 'status': 'reserved', 'reservation_dollars': '.1'}], 'legacy': []},
    {'schema': 1, 'entries': [{'number': 1, 'status': 'reserved'}], 'legacy': []},
])
def test_historical_allocation_hold_validation_fails_closed(journal):
    with pytest.raises((ContractError, KeyError)):
        _historical_outstanding_liability(journal)


def test_canonical_development_singleton_is_allowlisted_and_question_only():
    config = json.loads((ROOT / 'configs/inference/semantic_candidate.json').read_text())
    fields, rows = canonical_inputs(ROOT, 'development-singleton:q338', config)
    assert len(rows) == 1
    assert rows[0]['id'] == 'q338'
    assert rows[0]['question']
    assert rows[0]['answer_unit'] == 'is_blank'
    assert rows[0]['answer_value'] == rows[0]['ref_id'] == rows[0]['explanation'] == ''
    assert fields == FIELDS
    with pytest.raises(ContractError, match='Reserved, known exposed or nondevelopment'):
        canonical_inputs(ROOT, 'development-singleton:q001', config)
    for invalid in ('development-singleton:', 'development-singleton:q338:other',
                    'development-singleton: q338'):
        with pytest.raises(ContractError):
            canonical_inputs(ROOT, invalid, config)


def test_canonical_profile_rebases_only_hash_verified_workspace_artifacts():
    _, _, historical = canonical_profile(ROOT, 'semantic_candidate')
    assert Path(historical['policy']).is_relative_to(ROOT)
    assert file_hash(Path(historical['policy'])) == historical['policy_sha256']
    assert Path(historical['index']).is_relative_to(ROOT)
    assert Path(historical['reference']).is_relative_to(ROOT)


def test_development_manifest_cohort_is_question_only_and_scoped(monkeypatch, tmp_path):
    import wattbot.native.submission_run as runner
    from wattbot.contracts import Question
    manifest = tmp_path / 'outputs/research/pilot'
    manifest.mkdir(parents=True)
    for name in ('selection.json', 'input_receipt.json', 'inputs.json'):
        (manifest / name).write_text('{}')
    questions = [Question(f'q{i:03d}', f'Question {i}?', 'is_blank') for i in range(20)]
    monkeypatch.setattr('wattbot.native.benchmark.load_inputs', lambda root, path: questions)
    monkeypatch.setattr(runner, 'load_test', lambda root: (FIELDS, []))
    fields, rows = runner.canonical_inputs(tmp_path, 'development-manifest:outputs/research/pilot', {})
    assert fields == FIELDS and len(rows) == 20
    assert all(row['answer_value'] == row['ref_id'] == row['explanation'] == '' for row in rows)
    with pytest.raises(ContractError, match='under outputs/research'):
        runner._development_manifest_directory(tmp_path, 'development-manifest:outputs/runs/pilot')
    with pytest.raises(ContractError, match='Invalid development pilot manifest'):
        runner._development_manifest_directory(tmp_path, 'development-manifest:outputs/research/../runs/pilot')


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
    import wattbot.native.submission_run as runner
    import wattbot.generation.run_budget as funding
    import wattbot.generation.openrouter_resume as route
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
    import wattbot.native.submission_run as runner
    import wattbot.generation.run_budget as funding
    import wattbot.generation.openrouter_resume as route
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
    import wattbot.native.submission_run as runner
    from wattbot_research.cli import main
    seen = []
    monkeypatch.setattr(runner, 'canonical_main', lambda root, args: seen.append((args.action, args.profile, args.cohort)) or {'offline': True})
    monkeypatch.setattr(runner, 'export', lambda *args: (_ for _ in ()).throw(AssertionError('legacy export forbidden')))
    main(['inference', 'prepare', '--profile', 'candidate', '--cohort', 'full', '--output', str(tmp_path)])
    assert seen == [('prepare', 'candidate', 'full')]


def test_cli_exposes_opt_in_semantic_q243_singleton(monkeypatch, tmp_path):
    from wattbot_research.cli import main
    seen = []
    monkeypatch.setattr('wattbot.native.submission_run.canonical_main',
        lambda root, args: seen.append((args.action, args.profile, args.cohort, args.output)) or {'offline': True})
    main(['inference', 'prepare', '--profile', 'semantic_candidate',
          '--cohort', 'development-singleton:q243', '--output', str(tmp_path)])
    assert seen == [('prepare', 'semantic_candidate', 'development-singleton:q243', tmp_path)]


def test_semantic_runtime_scope_covers_full_smoke_and_authorized_development_cohorts():
    from wattbot_research.cli import _semantic_development_cohort
    for cohort in ('full', 'smoke', 'development-manifest:outputs/research/pilot', 'development-singleton:q222',
                   'development-singleton:q243', 'development-singleton:q133'):
        assert _semantic_development_cohort(cohort)
    for cohort in ('development-manifest:outputs/runs/pilot', 'development-manifest:../bad',
                   'development-singleton:', 'development-singleton:q243:other',
                   'submission', 'smoke:q243'):
        assert not _semantic_development_cohort(cohort)


def test_semantic_smoke_cli_connects_existing_cache_adapter_and_guard(monkeypatch, tmp_path):
    from contextlib import contextmanager
    from wattbot_research.cli import main
    seen = []

    @contextmanager
    def activate(root, output, *, step01_guard=False, deny_network=False):
        seen.append(('activate', output, step01_guard, deny_network))
        yield tmp_path / 'runtime3_cache'

    monkeypatch.setattr('wattbot_research.native_cache_adapter.activate', activate)
    monkeypatch.setattr('wattbot.native.submission_run.canonical_main',
        lambda root, args: seen.append(('canonical', args.action, args.profile, args.cohort)) or {'offline': True})
    main(['inference', 'smoke', '--profile', 'semantic_candidate', '--cohort', 'smoke',
          '--output', str(tmp_path), '--authorization', str(tmp_path / 'authorization.json'),
          '--runtime3-cache-adapter', '--step01-actionable-guard'])
    assert seen == [
        ('activate', tmp_path, True, False),
        ('canonical', 'smoke', 'semantic_candidate', 'smoke'),
    ]


def test_semantic_full_cli_connects_existing_cache_adapter_and_guard(monkeypatch, tmp_path):
    from contextlib import contextmanager
    from wattbot_research.cli import main
    seen = []

    @contextmanager
    def activate(root, output, *, step01_guard=False, deny_network=False):
        seen.append(('activate', output, step01_guard, deny_network))
        yield tmp_path / 'runtime3_cache'

    monkeypatch.setattr('wattbot_research.native_cache_adapter.activate', activate)
    monkeypatch.setattr('wattbot.native.submission_run.canonical_main',
        lambda root, args: seen.append(('canonical', args.action, args.profile, args.cohort)) or {'offline': True})
    main(['inference', 'run', '--profile', 'semantic_candidate', '--cohort', 'full',
          '--output', str(tmp_path), '--authorization', str(tmp_path / 'authorization.json'),
          '--runtime3-cache-adapter', '--step01-actionable-guard'])
    assert seen == [
        ('activate', tmp_path, True, False),
        ('canonical', 'run', 'semantic_candidate', 'full'),
    ]


def test_candidate_cli_can_opt_into_cache_adapter_without_semantic_guard(monkeypatch, tmp_path):
    from contextlib import contextmanager
    from wattbot_research.cli import main
    seen = []

    @contextmanager
    def activate(root, output, *, step01_guard=False, deny_network=False):
        seen.append(('activate', output, step01_guard, deny_network))
        yield tmp_path / 'runtime3_cache'

    monkeypatch.setattr('wattbot_research.native_cache_adapter.activate', activate)
    monkeypatch.setattr('wattbot.native.submission_run.canonical_main',
        lambda root, args: seen.append(('canonical', args.action, args.profile, args.cohort)) or {'offline': True})
    main(['inference', 'dry-run', '--profile', 'candidate', '--cohort', 'smoke',
          '--output', str(tmp_path), '--runtime3-cache-adapter'])
    assert seen == [
        ('activate', tmp_path, False, True),
        ('canonical', 'dry-run', 'candidate', 'smoke'),
    ]


def test_semantic_smoke_run_requires_cache_and_step01_guard(monkeypatch, tmp_path):
    from wattbot_research.cli import main
    with pytest.raises(SystemExit):
        main(['inference', 'smoke', '--profile', 'semantic_candidate', '--cohort', 'smoke',
              '--output', str(tmp_path), '--authorization', str(tmp_path / 'authorization.json'),
              '--runtime3-cache-adapter'])
    with pytest.raises(SystemExit):
        main(['inference', 'smoke', '--profile', 'semantic_candidate', '--cohort', 'smoke',
              '--output', str(tmp_path), '--authorization', str(tmp_path / 'authorization.json'),
              '--step01-actionable-guard'])


def test_cli_defaults_remain_feature_off_candidate(monkeypatch, tmp_path):
    from wattbot_research.cli import main
    seen = []
    monkeypatch.setattr('wattbot.native.submission_run.canonical_main',
        lambda root, args: seen.append((args.profile, args.cohort)) or {'offline': True})
    main(['inference', 'prepare', '--output', str(tmp_path)])
    assert seen == [('candidate', 'full')]
