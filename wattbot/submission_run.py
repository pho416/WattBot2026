"""First-trial orchestration; unchanged production, separate dollars, exact CSV."""
import argparse
import asyncio
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import resource
import socket
import urllib.request

from .api_budget import ModelLimit, SharedBudget, execution_environment
from .backbone_protocol import KOHAKU_COMMIT, reference_pin
from .common import digest, file_hash, load_metadata
from .contracts import ContractError, Question
from .corpus import Corpus
from .kohaku_production import KohakuWattBot, NativeBudget, selected_head
from .production_run import configure_native_environment
from .scientific_run import ProofCompletion, read
from .storage import run_lock, save
from .submission_budget import ReplayBudgetView, SubmissionBudget
from .submission_csv import load_test, prediction_row, validate_rows, write_submission


class SubmissionNativeBudget(NativeBudget):
    """Preserve raw receipts, omitting an unsupported provider-only SDK extension."""

    def call(self, *arguments, **options):
        response = super().call(*arguments, **options)
        if response.get('service_tier') not in {None, 'auto', 'default', 'flex', 'scale', 'priority'}:
            response = dict(response)
            response.pop('service_tier')
        return response


class SubmissionProofCompletion(ProofCompletion):
    """Honor the existing two-query recovery bound without altering paid receipts."""

    def __call__(self, system, prompt):
        response = super().__call__(system, prompt)
        from .llm_io import json_object
        raw = json_object(response['content'])
        queries = raw.get('recovery_queries')
        if isinstance(queries, list) and len(queries) > 2:
            raw = dict(raw, recovery_queries=queries[:2])
            response = dict(response, content=json.dumps(raw, ensure_ascii=False))
            self.calls[-1]['recovery_query_bound_applied'] = True
            self.calls[-1]['original_recovery_query_count'] = len(queries)
        return response


class SubmissionKohakuWattBot(KohakuWattBot):
    async def refine_native(self, question, native, *, complete=None):
        if complete is None:
            complete = SubmissionProofCompletion(self.budget, self.limits, self.scientific_tag, question.id)
        return await super().refine_native(question, native, complete=complete)


def save_once(path, data):
    if path.exists():
        if read(path) != data:
            raise ContractError('Immutable submission receipt changed: ' + path.name)
    else:
        save(path, data)


def verify_sources(protocol):
    if any(file_hash(Path(path)) != sha for path, sha in protocol['source_hashes'].items()):
        raise ContractError('Frozen production/data/index/source changed; do not mix predictions')


def free_get(url, authenticated=False):
    headers = {'Authorization': 'Bearer ' + os.environ['OPENROUTER_API_KEY']} if authenticated else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers, method='GET'), timeout=30) as response:
        return json.load(response)


def current_worker_check():
    competing = []
    for directory in Path('/proc').glob('[0-9]*'):
        try:
            if directory.stat().st_uid != os.getuid() or int(directory.name) == os.getpid():
                continue
            arguments = (directory / 'cmdline').read_bytes().decode(errors='replace').split('\x00')
            if arguments and 'python' in Path(arguments[0]).name:
                command = ' '.join(arguments)
                if any(marker in command for marker in ('wattbot.submission_run', 'production-run',
                        'selection_ablation.py', 'scope_ablation.py', 'backbone-live', 'scientific-run',
                        'wattbot inference run', 'wattbot inference smoke', 'wattbot.openrouter_resume')):
                    competing.append({'pid': int(directory.name), 'executable': Path(arguments[0]).name})
        except (OSError, ValueError):
            continue
    if competing:
        raise ContractError('Competing WattBot workers: ' + json.dumps(competing))
    return {'hostname': socket.gethostname(), 'pid': os.getpid(), 'competing_workers': [],
            'checked_at': datetime.now(timezone.utc).isoformat(), 'windows_basis': 'explicit_user_confirmation'}


def prepare(root, output):
    output.mkdir(parents=True, exist_ok=True)
    fields, rows = load_test(root)
    policy_path = root / 'outputs/research/linux_migration_20261115/source_native_integration/production_selection.json'
    if selected_head(policy_path) != 'source_bound_scientific':
        raise ContractError('Verified production head not selected')
    policy = read(policy_path)
    if policy.get('evidence_complete_selection') is not False or policy.get('source_span_selection') is not True:
        raise ContractError('Use the verified smaller span head, not the regressing schema')
    protocol_path = output / 'protocol.json'
    if protocol_path.exists():
        protocol = read(protocol_path)
        verify_sources(protocol)
        return protocol
    reference = root / 'outputs/research/linux_migration_20261115/upstream/kohaku'
    reference_pin(reference, KOHAKU_COMMIT)
    index = root / 'outputs/research/backbone_duel_20261114/kohaku_index'
    native_manifest = read(index / 'manifest.json')
    if native_manifest['documents'] != 122 or native_manifest['upstream_commit'] != KOHAKU_COMMIT:
        raise ContractError('Preserved 122-PDF native index required')
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    corpus = Corpus.load(root)
    if set(metadata) != set(corpus.documents) or len(metadata) != 122:
        raise ContractError('Corpus/metadata document identifiers differ')
    source_hashes = dict(policy['source_hashes'])
    for directory in (root / 'wattbot', root / 'tests', reference / 'src/kohakurag'):
        for path in directory.glob('*.py'):
            source_hashes[str(path)] = file_hash(path)
    paths = [policy_path, root / 'Score.py', root / 'data/raw/test_Q.csv', root / 'data/raw/metadata.csv',
        root / 'data/raw/train_QA.csv', root / 'data/splits/retrieval_seed2026.json',
        root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json', root / 'data/processed/parse_manifest.json',
        root / 'indexes/bm25/chunks.jsonl', reference / 'scripts/wattbot_answer.py']
    paths.extend(path for path in index.rglob('*') if path.is_file() and not path.name.endswith('.lock'))
    for path in paths:
        source_hashes[str(path)] = file_hash(path)
    pdf_hashes = {}
    for identifier, document in corpus.documents.items():
        path = root / 'data/papers' / (identifier + '.pdf')
        pdf_hashes[identifier] = file_hash(path)
        if pdf_hashes[identifier] != document['source_sha256']:
            raise ContractError('Original PDF changed: ' + identifier)
        source_hashes[str(path)] = pdf_hashes[identifier]
    prior = read(root / 'outputs/research/linux_migration_20261115/source_native_integration/provider_contract.json')
    protocol = {'schema': 1, 'task': 'unlabeled_kaggle_submission', 'competition': 'WattBot2026',
        'question_ids': [row['id'] for row in rows], 'header': fields, 'questions': len(rows),
        'source_hashes': source_hashes, 'pdf_hashes': pdf_hashes, 'limits': prior['limits'],
        'reference': str(reference), 'upstream_commit': KOHAKU_COMMIT, 'index': str(index),
        'policy': str(policy_path), 'policy_sha256': file_hash(policy_path),
        'native_tag': 'kohaku_trial01_native', 'scientific_tag': 'kohaku_trial01_scientific',
        'maximum_physical_calls_per_question': 4, 'smoke_questions': 5,
        'native_parameters': {'top_k': 16, 'planner_max_queries': 3, 'rerank_strategy': 'frequency',
            'parent_depth': 1, 'child_depth': 0, 'bm25_top_k': 0, 'snippet_dedup': 'none'},
        'scientific_parameters': {'temperature': 0, 'maximum_attempts': 2,
            'source_span_selection': True, 'evidence_complete_selection': False,
            'blind_table_adapter': False, 'diagnosed_page_recovery': 'existing_selected_mechanism_only'},
        'provider_parameters': {'allow_fallbacks': False, 'require_parameters': True, 'request_price_cap': '0'},
        'hidden_labels_accessed': False, 'scorer_sha256': file_hash(root / 'Score.py'),
        'created_at': datetime.now(timezone.utc).isoformat()}
    save(protocol_path, protocol)
    save(output / 'inputs.json', [{field: row[field] for field in ('id', 'question', 'answer_unit')} for row in rows])
    print('Frozen 317 question-only inputs and unchanged production/index/PDF hashes', flush=True)
    return protocol


async def preflight(root, output):
    environment = configure_native_environment(root)
    protocol = prepare(root, output)
    tests = read(output / 'test_receipt.json')
    if tests.get('passed') is not True or tests['source_digest'] != digest(protocol['source_hashes']):
        raise ContractError('Run relevant automated tests against the frozen sources first')
    worker = current_worker_check()
    save(output / 'worker_preflight.json', worker)
    if not os.environ.get('OPENROUTER_API_KEY'):
        raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
    account = free_get('https://openrouter.ai/api/v1/key', True)['data']
    credits = free_get('https://openrouter.ai/api/v1/credits', True)['data']
    balance = Decimal(str(credits['total_credits'])) - Decimal(str(credits['total_usage']))
    key_remaining = account.get('limit_remaining')
    if key_remaining is not None:
        balance = min(balance, Decimal(str(key_remaining)))
    development = SharedBudget.for_workspace(root).receipt()
    uncertain = Decimal('.162631')
    held_reserve = Decimal('.20')
    credit = {'authenticated': True, 'account_credit_balance': str(balance),
        'account_usage': str(credits['total_usage']), 'held_development_reserve': str(held_reserve),
        'held_historical_uncertainty': str(uncertain),
        'available_for_submission': str(balance - held_reserve - uncertain),
        'development': development, 'unused_development_authorization_is_not_account_credit': True,
        'checked_at': datetime.now(timezone.utc).isoformat(), 'paid_calls': 0}
    if Decimal(credit['available_for_submission']) < Decimal('3.60'):
        raise ContractError('Actual account credit cannot cover $3.60 trial ceiling after holds')
    credit_path = output / 'credit_reconciliation.json'
    if credit_path.exists():
        credit = read(credit_path)
    else:
        save(credit_path, credit)
    limits = ModelLimit(**protocol['limits'])
    endpoints = free_get('https://openrouter.ai/api/v1/models/' + limits.model + '/endpoints')
    eligible = []
    for endpoint in endpoints['data']['endpoints']:
        price = endpoint.get('pricing', {})
        if (Decimal(price.get('prompt', 'Infinity')) * 1000000 <= Decimal(limits.input_per_million) and
                Decimal(price.get('completion', 'Infinity')) * 1000000 <= Decimal(limits.output_per_million) and
                endpoint.get('context_length', 0) >= limits.context_tokens and
                endpoint.get('max_completion_tokens', 0) >= limits.max_output_tokens):
            eligible.append({field: endpoint.get(field) for field in ('provider_name', 'tag', 'pricing', 'quantization')})
    if not eligible:
        raise ContractError('Selected model unavailable within original provider ceilings')
    provider = {'verified': True, 'limits': protocol['limits'], 'zero_request_fee_cap': '0',
        'eligible_endpoints': eligible, 'checked_at': datetime.now(timezone.utc).isoformat(), 'paid_calls': 0}
    provider_path = output / 'provider_contract.json'
    if not provider_path.exists():
        save(provider_path, provider)
    allocation = {'allocation': 'submission_trial_01', 'task': protocol['task'], 'competition': 'WattBot2026',
        'workspace': str(root), 'hard_cap': '4.00', 'working_cap': '3.60', 'maximum_kaggle_submissions': 1,
        'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'User attachment FINAL: separate $4 maximum for first Kaggle trial including smoke, full inference and retries; ONE Kaggle submission; development allocation unchanged.',
        'question_ids': protocol['question_ids'], 'model': limits.model,
        'permitted_candidates': [protocol['native_tag'], protocol['scientific_tag']],
        'credit_receipt': str(credit_path), 'credit_receipt_sha256': file_hash(credit_path),
        'development_ledger_sha256': file_hash(root / 'outputs/research/backbone_api_budget/global_budget.json')}
    allocation_path = output / 'allocation_authorization.json'
    save_once(allocation_path, allocation)
    budget = SubmissionBudget(root, allocation_path)
    ownership = root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json'
    budget.authorize_single_writer(ownership)
    class OfflineBudget:
        def call(self, *arguments, **options):
            raise ContractError('Offline native preflight may not dispatch model requests')
    from .kohaku_live import pipeline
    from .kohaku_recovery import recover_native
    module, native = pipeline(root, Path(protocol['reference']), Path(protocol['index']),
        OfflineBudget(), replace(limits, max_output_tokens=4096), 'offline_preflight')
    packets, trace = await recover_native(native, Question('offline_preflight',
        'Scientific AI energy measurement', 'is_blank'), Corpus.load(root), ['AI energy carbon emissions'])
    if not packets or any(packet.doc_id not in protocol['pdf_hashes'] for packet in packets):
        raise ContractError('Fresh-process native retrieval/source mapping failed')
    save(output / 'native_preflight.json', {'passed': True, 'trace': trace, 'paid_calls': 0,
        'fresh_process': True, 'gpu_used': False, 'peak_memory_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024})
    gate = {'policy': 'verified-production-submission', 'preflight_passed': True,
        'protocol_sha256': file_hash(output / 'protocol.json'),
        'allocation_authorization_sha256': file_hash(allocation_path),
        'permitted_candidates': allocation['permitted_candidates'], 'source_hashes': protocol['source_hashes'],
        'provider_receipt': str(provider_path), 'provider_receipt_sha256': file_hash(provider_path),
        'fidelity_limitations': ['Source-bound head retains disclosed native fallbacks',
            'No chart-pixel numerical reading or general equation recognition'],
        'test_receipt_sha256': file_hash(output / 'test_receipt.json'),
        'native_preflight_sha256': file_hash(output / 'native_preflight.json'),
        'native_cache_environment': environment}
    save_once(output / 'live_authorization.json', gate)
    print('Preflight passed: CPU native retrieval; separate submission credit and provider verified', flush=True)
    return budget.receipt()


def forecast(records, limits, questions=317):
    costs = [Decimal(record['actual_dollars']) for record in records]
    mean = sum(costs, Decimal(0)) / len(costs)
    historical_mean = Decimal('.023805394') / 8
    maximum_reservation = (Decimal(limits.max_request_bytes + 8192) * Decimal(limits.input_per_million) +
        Decimal(limits.max_output_tokens) * Decimal(limits.output_per_million)) / 1000000
    projected = max(mean, historical_mean) * questions * Decimal('1.75') + maximum_reservation * 16
    return {'observed_questions': len(records), 'observed_cost': str(sum(costs, Decimal(0))),
        'observed_mean_per_question': str(mean), 'observed_max_per_question': str(max(costs)),
        'conservative_inference_forecast': str(projected), 'submission_ceiling': '3.60', 'safety_margin': '.40',
        'method': 'Max(smoke mean, prior same-architecture mean) x317 x1.75 plus16 full-ceiling retry reservations; $0.40 excluded margin',
        'forecast_runtime_seconds': sum(record['elapsed_seconds'] for record in records) / len(records) * questions,
        'forecast_is_not_a_prepaid_full_worst_case_quota': True}


async def run(root, output, smoke_only=False):
    configure_native_environment(root)
    protocol = read(output / 'protocol.json')
    verify_sources(protocol)
    current_worker_check()
    fields, originals = load_test(root)
    questions = [Question.from_dict({field: row[field] for field in ('id', 'question', 'answer_unit')}) for row in originals]
    if [question.id for question in questions] != protocol['question_ids']:
        raise ContractError('Official question order changed')
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    budget = SubmissionBudget(root, output / 'allocation_authorization.json')
    budget.authorize_fidelity(output / 'live_authorization.json', output / 'protocol.json')
    budget.authorize_single_writer(root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')
    gate = read(output / 'live_authorization.json')
    provider = read(Path(gate['provider_receipt']))
    if (file_hash(Path(gate['provider_receipt'])) != gate['provider_receipt_sha256'] or
            provider['limits'] != protocol['limits'] or provider.get('verified') is not True):
        raise ContractError('Verified trial provider receipt changed')
    limits = ModelLimit(**protocol['limits'])
    replay_budget = ReplayBudgetView(budget)
    bot = SubmissionKohakuWattBot(root, Path(protocol['reference']), Path(protocol['index']), replay_budget, limits,
        Path(protocol['policy']), native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'])
    bot.native_budget = SubmissionNativeBudget(replay_budget, protocol['native_tag'])
    records = []
    with run_lock(output):
        save(output / 'execution_environment.json', execution_environment())
        (output / 'questions').mkdir(exist_ok=True)
        hashes_path = output / 'checkpoint_hashes.json'
        hashes = read(hashes_path) if hashes_path.exists() else {}
        try:
            for number, (question, original) in enumerate(zip(questions, originals), 1):
                target = output / 'questions' / (question.id + '.json')
                if target.exists():
                    if question.id in hashes and hashes[question.id] != file_hash(target):
                        raise ContractError('Completed submission prediction changed')
                    result = read(target)
                    compatible_protocols = [file_hash(output / 'protocol.json')] + protocol.get('compatible_prior_protocols', [])
                    if result.get('protocol_sha256') not in compatible_protocols:
                        raise ContractError('Existing prediction belongs to another frozen run')
                else:
                    save(output / 'progress.json', {'state': 'running', 'question': number,
                        'id': question.id, 'completed': len(records), 'total': len(questions), 'budget': budget.receipt()})
                    result = await bot.answer(question)
                    result['protocol_sha256'] = file_hash(output / 'protocol.json')
                    result['uncertain_requests'] = [entry for entry in budget._read()['entries']
                        if entry['question_id'] == question.id and entry['status'] == 'uncertain']
                    result['rate_limited_requests'] = [entry for entry in budget._read()['entries']
                        if entry['question_id'] == question.id and entry['status'] == 'rate_limited']
                    save(target, result)
                row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
                validate_rows(fields, [row], [original], metadata, expected_rows=1)
                hashes[question.id] = file_hash(target)
                save(hashes_path, hashes)
                records.append(result)
                print(f'[{number}/317] {question.id}: {result["status"]}; calls={len(result["native_calls"])+len(result["scientific_calls"])}; ${result["actual_dollars"]}', flush=True)
                if number == protocol['smoke_questions']:
                    estimate = forecast(records, limits)
                    save_once(output / 'smoke_forecast.json', estimate)
                    smoke_receipt = {'operationally_valid': True,
                        'question_ids': protocol['question_ids'][:number], 'predictions': {identifier: hashes[identifier]
                            for identifier in protocol['question_ids'][:number]}, 'budget': budget.receipt(),
                        'peak_memory_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                        'hidden_test_correctness_measured': False}
                    if not (output / 'smoke_results.json').exists():
                        save(output / 'smoke_results.json', smoke_receipt)
                    elif read(output / 'smoke_results.json')['predictions'] != smoke_receipt['predictions']:
                        raise ContractError('Frozen smoke predictions changed')
                    if Decimal(estimate['conservative_inference_forecast']) > budget.cap:
                        raise ContractError('Conservative smoke forecast exceeds submission authorization; full run not launched')
                    if smoke_only:
                        save(output / 'progress.json', {'state': 'smoke_complete', 'completed': number, 'total': 317})
                        return budget.receipt()
            save_once(output / 'prediction_freeze.json', {'protocol_sha256': file_hash(output / 'protocol.json'),
                'predictions': hashes, 'budget': budget.receipt()})
            save(output / 'progress.json', {'state': 'complete', 'completed': len(records), 'total': 317})
        except BaseException as error:
            save(output / 'progress.json', {'state': 'blocked', 'completed': len(records), 'total': 317,
                'error_type': type(error).__name__, 'error': str(error), 'resumable_completed_predictions': True})
            raise
    return export(root, output)


def export(root, output):
    protocol = read(output / 'protocol.json')
    verify_sources(protocol)
    fields, originals = load_test(root)
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    frozen = read(output / 'prediction_freeze.json')
    if frozen['protocol_sha256'] != file_hash(output / 'protocol.json') or set(frozen['predictions']) != set(protocol['question_ids']):
        raise ContractError('All 317 genuine predictions must be frozen before export')
    rows = []
    for original in originals:
        target = output / 'questions' / (original['id'] + '.json')
        if file_hash(target) != frozen['predictions'][original['id']]:
            raise ContractError('Frozen submission prediction hash changed')
        rows.append(prediction_row(original, read(target), metadata, protocol['pdf_hashes']))
    validation = validate_rows(fields, rows, originals, metadata)
    checksums = {}
    for path in (root / 'outputs/submission/wattbot_trial_01.csv', root / 'submission.csv'):
        checksums[str(path)] = write_submission(path, fields, rows)
    validation.update(files=checksums, source_provenance='Original source-coordinate quotes/native retrieved contexts; semantic correctness is not locally measurable',
        protocol_sha256=file_hash(output / 'protocol.json'), dataset_sha256=file_hash(root / 'data/raw/test_Q.csv'),
        budget=SubmissionBudget(root, output / 'allocation_authorization.json').receipt(),
        abstentions=sum(row['answer_value'] == 'is_blank' for row in rows),
        kaggle_status='ready_for_manual_upload_only')
    save_once(root / 'outputs/submission/validation_trial_01.json', validation)
    print('Validated submission.csv: 317 rows; SHA256 ' + checksums[str(root / 'submission.csv')], flush=True)
    return validation


# Stable canonical lifecycle. Legacy trial_01 functions above remain available
# for historical receipts; the public `wattbot inference` CLI uses only this path.

def canonical_output(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    allowed = root / 'outputs/runs'
    if not output.is_relative_to(allowed) or output == allowed:
        raise ContractError('Canonical runs require a distinct directory under outputs/runs/')
    return output


def canonical_profile(root, name):
    if name not in {'baseline', 'control', 'candidate', 'semantic_step4'}:
        raise ContractError('Unknown frozen inference profile')
    path = Path(root) / 'configs/inference' / (name + '.json')
    config = read(path)
    original = read(Path(root) / 'outputs/submission/trial_01/protocol.json')
    expected = dict(controlled_experiment=name != 'baseline', source_span_selection=True,
        evidence_complete_selection=False, question_page_recovery=name != 'baseline',
        operand_query_fallback=name != 'baseline', scope_operand_selection=False,
        source_operand_verification=name == 'candidate', table_geometry_adapter=name == 'candidate')
    if (config['features'] != expected or any(type(v) is not bool for v in config['features'].values()) or
            type(config.get('evidence_ordering')) is not bool or
            (config['evidence_ordering'] and (name == 'baseline' or not config['features']['controlled_experiment'])) or
            type(config.get('question_requirement_planning')) is not bool or
            (config['question_requirement_planning'] and (name == 'baseline' or not config['features']['controlled_experiment'])) or
            type(config.get('semantic_evidence_chains_enabled')) is not bool or
            (config['semantic_evidence_chains_enabled'] and (name == 'baseline' or not config['features']['controlled_experiment'])) or
            type(config.get('evidence_gap_recovery_enabled')) is not bool or
            (config['evidence_gap_recovery_enabled'] and (name == 'baseline' or
                not config['features']['controlled_experiment'] or
                not config['question_requirement_planning'] or
                not config['semantic_evidence_chains_enabled'])) or
            type(config.get('semantic_proof_integration_enabled', False)) is not bool or
            (config.get('semantic_proof_integration_enabled', False) and (
                name == 'baseline' or not config['features']['controlled_experiment'] or
                not config['question_requirement_planning'] or
                not config['semantic_evidence_chains_enabled'])) or
            config.get('schema') != 1 or config.get('profile') != name or
            config.get('primary_backbone') != 'kohaku_source_native' or
            config.get('answer_head') != 'source_bound_scientific' or
            config.get('limits') != original['limits'] or config.get('provider') != 'Wafer' or
            config.get('model') != original['limits']['model'] or config.get('temperature') != 0 or
            config.get('reasoning_enabled') is not False or config.get('native_max_output_tokens') != 4096 or
            config.get('native_attempts') != 2 or config.get('proof_attempts') != 2 or
            config.get('smoke_ids') != ['q222', 'q243', 'q133']):
        raise ContractError('Frozen profile/model/feature/request contract changed')
    ModelLimit(**config['limits']).validate()
    return path, config, original


def canonical_forecast(config, count):
    """Strict quota at byte/output ceilings; cache discounts are never assumed."""
    from decimal import ROUND_CEILING
    limits = config['limits']
    input_cost = Decimal(limits['max_request_bytes'] + 8192) * Decimal(limits['input_per_million']) / 1000000
    native = input_cost + Decimal(config['native_max_output_tokens']) * Decimal(limits['output_per_million']) / 1000000
    proof = input_cost + Decimal(limits['max_output_tokens']) * Decimal(limits['output_per_million']) / 1000000
    bound = Decimal(count) * (2 * native + 2 * proof)
    cap = bound.quantize(Decimal('.01'), rounding=ROUND_CEILING)
    return {'questions': count, 'native_requests_maximum': 2 * count, 'proof_requests_maximum': 2 * count,
        'maximum_physical_requests': 4 * count, 'native_request_cost_bound': str(native),
        'proof_request_cost_bound': str(proof), 'strict_cost_upper_bound': str(bound),
        'required_working_cap': str(cap), 'reserve': '0.05', 'required_total_allocation': str(cap + Decimal('.05')),
        'retry_policy': 'At most two native and two proof physical attempts per question; no automatic transport/unknown-charge retry.',
        'cache_discounts_assumed': False, 'guaranteed_completion': False,
        'note': 'Successful full completion is not guaranteed: unknown charges, unresolved source contracts or oversized requests halt/reject. Hard limits cannot be exceeded.'}


def canonical_inputs(root, cohort, config):
    fields, originals = load_test(root)
    if cohort == 'full':
        return fields, originals
    if cohort != 'smoke':
        raise ContractError('Only full317 or fixed exposed-development smoke is supported')
    from .benchmark import selected_inputs
    questions = selected_inputs(root, config['smoke_ids'])
    # Use official submission schema with supplied development question-only
    # fields. Never put development labels in the inference protocol.
    return fields, [dict.fromkeys(fields, '') | question for question in questions]


def canonical_prepare(root, output, profile='candidate', cohort='full'):
    from dataclasses import asdict
    root = Path(root).resolve()
    output = canonical_output(root, output)
    path, config, historical = canonical_profile(root, profile)
    fields, originals = canonical_inputs(root, cohort, config)
    if (output / 'protocol.json').exists():
        protocol = canonical_load(root, output)
        if protocol['profile'] != profile or protocol['cohort'] != cohort:
            raise ContractError('Existing run profile/cohort differs; choose a fresh run directory')
        return protocol
    if output.exists() and any(output.iterdir()):
        raise ContractError('Unrecognized nonempty run directory; preserve it')
    output.mkdir(parents=True, exist_ok=True)
    base_policy = read(Path(historical['policy']))
    if file_hash(Path(historical['policy'])) != historical['policy_sha256']:
        raise ContractError('Historical production policy changed')
    policy = dict(base_policy, **config['features'])
    policy['evidence_ordering'] = config['evidence_ordering']
    policy['question_requirement_planning'] = config['question_requirement_planning']
    policy['semantic_evidence_chains_enabled'] = config['semantic_evidence_chains_enabled']
    policy['evidence_gap_recovery_enabled'] = config['evidence_gap_recovery_enabled']
    if config.get('semantic_proof_integration_enabled', False):
        policy['semantic_proof_integration_enabled'] = True
    # Pin current shared code without rewriting any historical selection receipt.
    policy['source_hashes'] = {str(p): file_hash(p) for p in (root / 'wattbot').glob('*.py')}
    policy['profile_origin'] = str(path)
    save(output / 'policy.json', policy)
    inputs = [{k: row[k] for k in ('id', 'question', 'answer_unit')} for row in originals]
    save(output / 'inputs.json', inputs)
    hashes = dict(policy['source_hashes'])
    for p in [path, output / 'policy.json', output / 'inputs.json', root / 'Score.py',
              root / 'data/raw/test_Q.csv', root / 'data/raw/metadata.csv',
              root / 'data/splits/retrieval_seed2026.json', root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json',
              root / 'data/processed/parse_manifest.json', root / 'indexes/bm25/chunks.jsonl',
              root / 'outputs/submission/trial_01/protocol.json', Path(historical['policy']),
              Path(historical['index']) / 'native.db', root / 'outputs/research/round2e2_paid_pilot/authorization.json',
              root / 'outputs/research/round2e2_paid_pilot/prediction_freeze.json',
              root / 'outputs/research/round2e2_paid_pilot/policy_CANDIDATE.json',
              root / 'outputs/research/round2e2_paid_pilot/policy_CONTROL.json',
              root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json']:
        hashes[str(p)] = file_hash(p)
    reference = Path(historical['reference'])
    reference_pin(reference, KOHAKU_COMMIT)
    for p in reference.rglob('*.py'):
        hashes[str(p)] = file_hash(p)
    corpus = Corpus.load(root)
    pdf_hashes = {}
    for identifier, document in corpus.documents.items():
        p = root / 'data/papers' / (identifier + '.pdf')
        sha = file_hash(p)
        if sha != document['source_sha256']:
            raise ContractError('Source PDF differs from the frozen index')
        hashes[str(p)] = pdf_hashes[identifier] = sha
    paid = read(root / 'outputs/research/round2e2_paid_pilot/policy_CANDIDATE.json')
    control = read(root / 'outputs/research/round2e2_paid_pilot/policy_CONTROL.json')
    if profile != 'baseline':
        comparison = paid if profile == 'candidate' else control
        if any(config['features'][f] != comparison.get(f, False) for f in config['features']):
            raise ContractError('Feature dependencies differ from the actual paid pilot')
    compatibility = digest({'shared_sources': policy['source_hashes'], 'profile_sha256': file_hash(path),
        'index_sha256': hashes[str(Path(historical['index']) / 'native.db')], 'pdf_hashes': pdf_hashes,
        'limits': config['limits'], 'upstream_commit': KOHAKU_COMMIT})
    run_id = digest([str(output), profile, cohort, inputs, compatibility])[:20]
    protocol = {'schema': 2, 'runner': 'wattbot.submission_run', 'run_id': run_id, 'profile': profile,
        'cohort': cohort, 'question_ids': [r['id'] for r in originals], 'questions': len(originals),
        'header': fields, 'limits': config['limits'], 'native_max_output_tokens': config['native_max_output_tokens'],
        'reference': str(reference), 'index': historical['index'], 'policy': str(output / 'policy.json'),
        'policy_sha256': file_hash(output / 'policy.json'), 'profile_sha256': file_hash(path),
        'source_hashes': hashes, 'pdf_hashes': pdf_hashes, 'compatibility_digest': compatibility,
        'native_tag': 'canonical_' + run_id + '_native', 'scientific_tag': 'canonical_' + run_id + '_scientific',
        'forecast': canonical_forecast(config, len(originals)), 'historical_runner': 'wattbot.submission_run',
        'completed_original_entrypoint': 'wattbot.openrouter_resume',
        'native_parameters': historical['native_parameters'], 'upstream_commit': KOHAKU_COMMIT,
        'hidden_labels_accessed': False, 'maximum_physical_calls_per_question': 4,
        'submission_output': str(output / 'submission.csv')}
    save(output / 'protocol.json', protocol)
    auth = {'schema': 1, 'authorized': False, 'confirmation_source': 'DRAFT_NOT_AUTHORIZED',
        'confirmation': '', 'workspace': str(root), 'output': str(output), 'protocol_sha256': file_hash(output / 'protocol.json'),
        'question_ids': protocol['question_ids'], 'limits': protocol['limits'], 'provider': 'Wafer',
        'permitted_candidates': [protocol['native_tag'], protocol['scientific_tag']],
        'maximum_physical_requests': protocol['forecast']['maximum_physical_requests'],
        'working_cap': protocol['forecast']['required_working_cap'],
        'hard_cap': protocol['forecast']['required_total_allocation'], 'reserve': '0.05',
        'smoke_receipt': '', 'smoke_receipt_sha256': '',
        'note': 'Draft only. No paid calls authorized. Full candidate additionally requires a successful matching real E2E smoke.'}
    save(output / 'authorization.template.json', auth)
    # Validate exactly the same WattBot constructor for every profile.
    from .openrouter_resume import WaferLimit
    SubmissionKohakuWattBot(root, reference, Path(protocol['index']), None,
                            WaferLimit(**protocol['limits']), output / 'policy.json')
    return protocol


def canonical_load(root, output):
    output = canonical_output(root, output)
    from .campaign_authorization import runtime_protocol
    protocol = runtime_protocol(root, output)
    if protocol.get('schema') != 2 or protocol.get('runner') != 'wattbot.submission_run':
        raise ContractError('Canonical protocol required; historical runs are read-only')
    verify_sources(protocol)
    expected_policy = output / ('policy.accounting-revision.json' if protocol.get('campaign_amendment_sha256') else 'policy.json')
    if protocol['policy'] != str(expected_policy) or protocol['submission_output'] != str(output / 'submission.csv'):
        raise ContractError('Run-specific output boundary changed')
    _, config, _ = canonical_profile(root, protocol['profile'])
    if protocol['limits'] != config['limits'] or protocol['native_max_output_tokens'] != 4096:
        raise ContractError('Frozen model/context/output limits changed')
    fields, originals = canonical_inputs(root, protocol['cohort'], config)
    if (fields != protocol['header'] or [r['id'] for r in originals] != protocol['question_ids'] or
            read(output / 'inputs.json') != [{k: r[k] for k in ('id', 'question', 'answer_unit')} for r in originals]):
        raise ContractError('Input IDs/order/question/unit changed')
    if protocol['forecast'] != canonical_forecast(config, len(originals)):
        raise ContractError('Frozen request/cost forecast changed')
    return protocol


def canonical_checkpoint(output, protocol, identifier):
    """Adopt a checkpoint saved before a crash between data/manifest fsyncs."""
    output = Path(output)
    if identifier not in protocol['question_ids']:
        raise ContractError('Checkpoint ID outside run')
    target = output / 'questions' / (identifier + '.json')
    manifest_path = output / 'checkpoint_hashes.json'
    manifest = read(manifest_path) if manifest_path.exists() else {}
    if set(manifest) - set(protocol['question_ids']):
        raise ContractError('Unknown checkpoint in manifest')
    if not target.exists():
        if identifier in manifest:
            raise ContractError('Manifest checkpoint is missing')
        return None
    result = read(target)
    if (result.get('id') != identifier or result.get('protocol_sha256') != file_hash(output / 'protocol.json') or
            result.get('mock_inference') is not False or result.get('primary_backbone') != 'kohaku_source_native' or
            result.get('answer_head') != 'source_bound_scientific'):
        raise ContractError('Checkpoint belongs to another run or is not genuine inference')
    if protocol.get('campaign_amendment_sha256') and result.get('campaign_amendment_sha256') != protocol['campaign_amendment_sha256']:
        raise ContractError('Checkpoint amendment provenance changed')
    sha = file_hash(target)
    if identifier in manifest and manifest[identifier] != sha:
        raise ContractError('Completed checkpoint changed')
    if identifier not in manifest:
        # Integrity sidecar is written atomically with the checkpoint and pins
        # crash recovery. Missing metadata is never inferred from file contents.
        receipt = read(target.with_suffix('.receipt.json'))
        if receipt != {'sha256': sha, 'protocol_sha256': file_hash(output / 'protocol.json')}:
            raise ContractError('Unjournaled checkpoint has no valid integrity receipt')
        manifest[identifier] = sha
        save(manifest_path, manifest)
    return result


def canonical_save_checkpoint(output, protocol, result):
    from .api_budget import safe_json
    identifier = result['id']
    if identifier not in protocol['question_ids']:
        raise ContractError('Checkpoint ID outside run')
    target = Path(output) / 'questions' / (identifier + '.json')
    if target.exists():
        return canonical_checkpoint(output, protocol, identifier)
    result = dict(result, protocol_sha256=file_hash(Path(output) / 'protocol.json'))
    if protocol.get('campaign_amendment_sha256'):
        result['campaign_amendment_sha256'] = protocol['campaign_amendment_sha256']
    result = safe_json(result)
    # The receipt is written first so a crash after the data save can be adopted.
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    import hashlib
    receipt = {'sha256': hashlib.sha256(encoded.encode()).hexdigest(),
               'protocol_sha256': result['protocol_sha256']}
    save(target.with_suffix('.receipt.json'), receipt)
    save(target, result)
    return canonical_checkpoint(output, protocol, identifier)


def canonical_export(root, output):
    output = canonical_output(root, output)
    protocol = canonical_load(root, output)
    fields, originals = canonical_inputs(root, protocol['cohort'], canonical_profile(root, protocol['profile'])[1])
    metadata = {r['id']: r for r in load_metadata(root / 'data/raw/metadata.csv')}
    rows = []
    hashes = {}
    for original in originals:
        result = canonical_checkpoint(output, protocol, original['id'])
        if result is None:
            raise ContractError('All run checkpoints must complete before export')
        rows.append(prediction_row(original, result, metadata, protocol['pdf_hashes']))
        hashes[original['id']] = file_hash(output / 'questions' / (original['id'] + '.json'))
    validation = validate_rows(fields, rows, originals, metadata, expected_rows=len(originals))
    checksum = write_submission(output / 'submission.csv', fields, rows)
    save_once(output / 'prediction_freeze.json', {'protocol_sha256': file_hash(output / 'protocol.json'),
              'checkpoint_hashes': hashes, 'submission_sha256': checksum})
    validation.update(submission=str(output / 'submission.csv'), submission_sha256=checksum)
    save(output / 'submission_validation.json', validation)
    return validation


async def canonical_dry_run(root, output, *, native_retrieval=True):
    """Zero network/LLM calls. Validate real prior receipts, not fake test answers."""
    import tempfile
    from .openrouter_resume import WaferLimit
    from .source_selection import source_prompt, SPAN_SYSTEM, evaluate_source_bound
    from .contracts import EvidencePacket, SourceSpan
    from .operand_verification import verify_operand_bindings
    from .scientific import native_packets
    output = canonical_output(root, output)
    protocol = canonical_load(root, output)
    fields, test_rows = load_test(root)
    metadata = {r['id']: r for r in load_metadata(root / 'data/raw/metadata.csv')}
    originals = read(root / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    serialized = []
    for original in test_rows:
        identifier = original['id']
        path = root / 'outputs/submission/trial_01/questions' / (identifier + '.json')
        if file_hash(path) != originals['checkpoint_hashes'][identifier]:
            raise ContractError('Original baseline checkpoint hash changed')
        serialized.append(prediction_row(original, read(path), metadata, protocol['pdf_hashes']))
    schema = validate_rows(fields, serialized, test_rows, metadata)
    limits = WaferLimit(**protocol['limits'])
    paid = root / 'outputs/research/round2e2_paid_pilot'
    freeze = read(paid / 'prediction_freeze.json')
    checks = {}
    for qraw in read(paid / 'inputs.json'):
        question = Question.from_dict(qraw)
        saved = paid / 'predictions/CANDIDATE' / (question.id + '.json')
        if file_hash(saved) != freeze['predictions'][question.id + '/CANDIDATE']:
            raise ContractError('Frozen paid-pilot model proof changed')
        record = read(saved)
        packets = []
        for item in record['evidence']:
            data = dict(item)
            data['spans'] = [SourceSpan(**span) for span in data['spans']]
            packets.append(EvidencePacket(**data))
        proof = evaluate_source_bound(root, record['proof_attempts'][-1]['raw_proof'], question, packets)
        assessment = verify_operand_bindings(question, proof, packets)
        rendered = source_prompt(root, question, packets)
        request, reservation = limits.request({'model': limits.model, 'messages': [
            {'role': 'system', 'content': SPAN_SYSTEM}, {'role': 'user', 'content': rendered}],
            'temperature': 0, 'max_tokens': limits.max_output_tokens,
            'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}})
        checks[question.id] = {'saved_real_proof_accepts': proof is not None, 'operand_status': assessment['status'],
            'request_bytes': len(json.dumps(request, ensure_ascii=False).encode()),
            'request_guard_passed': True, 'reservation_bound': str(reservation), 'new_model_calls': 0}
    # Exercise crash-adoption and resume without importing baseline checkpoints
    # into the new run or claiming that a model was called in the dry-run.
    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        (scratch / 'questions').mkdir()
        save(scratch / 'protocol.json', {'offline_synthetic_checkpoint_contract_test': True})
        sample = read(paid / 'predictions/CANDIDATE/q243.json')
        sample.update(mock_inference=False, primary_backbone='kohaku_source_native', answer_head='source_bound_scientific')
        small = {'question_ids': ['q243']}
        canonical_save_checkpoint(scratch, small, sample)
        first = file_hash(scratch / 'questions/q243.json')
        assert canonical_checkpoint(scratch, small, 'q243')['id'] == 'q243'
        # Simulate the missing manifest at the exact recoverable crash boundary.
        save(scratch / 'checkpoint_hashes.json', {})
        assert canonical_checkpoint(scratch, small, 'q243')['id'] == 'q243'
        assert first == file_hash(scratch / 'questions/q243.json')
    retrieval = {'executed': False}
    if native_retrieval:
        configure_native_environment(root)
        from .kohaku_live import pipeline
        from .kohaku_recovery import recover_native
        class OfflineBudget:
            def call(self, *args, **kwargs):
                raise ContractError('Offline dry-run forbids API dispatch')
        # Build runtime on a temporary *copy*; native KVault may write metadata.
        import shutil
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary)
            shutil.copyfile(Path(protocol['index']) / 'native.db', copied / 'native.db')
            previous = os.environ.get('OPENROUTER_API_KEY')
            os.environ['OPENROUTER_API_KEY'] = 'offline-placeholder-no-dispatch'
            try:
                module, native = pipeline(root, Path(protocol['reference']), copied, OfflineBudget(),
                    replace(limits, max_output_tokens=4096), 'offline_dry_run')
                # Local query embedding/search only, using the existing recovery
                # primitive with a deterministic question-only query and no planner.
                packets, trace = await recover_native(native, Question('offline_dry_run',
                    'Reported training energy and carbon emissions', 'is_blank'), Corpus.load(root),
                    ['training energy carbon emissions'])
                if not packets:
                    raise ContractError('Real frozen-index offline retrieval produced no evidence')
                retrieval = {'executed': True, 'packets': len(packets), 'trace': trace,
                             'working_index': 'temporary authenticated copy', 'paid_calls': 0}
            finally:
                if previous is None:
                    os.environ.pop('OPENROUTER_API_KEY', None)
                else:
                    os.environ['OPENROUTER_API_KEY'] = previous
    result = {'passed': True, 'protocol_sha256': file_hash(output / 'protocol.json'), 'new_api_calls': 0,
        'all_317_ids_order_units': True, 'original_checkpoint_hashes_verified': 317,
        'schema_and_citation_validation': schema, 'saved_real_proof_context_checks': checks,
        'checkpoint_resume_and_crash_adoption': True, 'native_retrieval': retrieval,
        'full_forecast': protocol['forecast'], 'actual_end_to_end_model_inference': False}
    save(output / 'offline_validation.json', result)
    return result


def canonical_credit_route(root, protocol, approval, own):
    """Fresh free credit/price/route check shared by preflight and campaign POSTs."""
    limits = ModelLimit(**protocol['limits'])
    amendment = None
    if approval.get('budget_mode') == 'progressive_campaign':
        from .campaign_authorization import campaign_state, run_binding
        amendment = campaign_state(root, approval['campaign_authorization'], approval['campaign_authorization_sha256'])
        if amendment['effective']['runs'].get(protocol['run_id']) != run_binding(approval['output'], protocol):
            raise ContractError('Unauthorized campaign run identity')
        if protocol['run_id'] in amendment['grants'] and approval.get('campaign_amendment_sha256') != amendment['head_sha256']:
            raise ContractError('Amended campaign authorization changed')
    worker = current_worker_check()
    # Authenticate legacy canonical records, including original carried-ledger hashes.
    development = SharedBudget.for_workspace(root)
    development._read()
    account = free_get('https://openrouter.ai/api/v1/key', True)['data']
    credits = free_get('https://openrouter.ai/api/v1/credits', True)['data']
    endpoints = free_get('https://openrouter.ai/api/v1/models/' + limits.model + '/endpoints')['data']
    eligible = [e for e in endpoints['endpoints'] if e.get('provider_name') == 'Wafer' and e.get('status') == 0
        and e.get('context_length', 0) >= limits.context_tokens and e.get('max_completion_tokens', 0) >= limits.max_output_tokens
        and Decimal(e['pricing']['prompt']) * 1000000 <= Decimal(limits.input_per_million)
        and Decimal(e['pricing']['completion']) * 1000000 <= Decimal(limits.output_per_million)
        and Decimal(e['pricing'].get('request', '0')) == 0
        and {'response_format', 'max_tokens', 'temperature'} <= set(e.get('supported_parameters', []))]
    if not eligible:
        raise ContractError('Exact model/Wafer price/context/parameter contract unavailable')
    balance = Decimal(str(credits['total_credits'])) - Decimal(str(credits['total_usage']))
    if account.get('limit_remaining') is not None:
        balance = min(balance, Decimal(str(account['limit_remaining'])))
    canonical = root / 'outputs/research/backbone_api_budget'
    histories = [canonical / 'global_budget.json', *sorted((canonical / 'allocations').glob('*/global_budget.json'))]
    historical_hashes, holds = {}, Decimal(0)
    for path in histories:
        if path == own:
            continue
        data = read(path)
        if any(e['status'] in {'reserved', 'failed'} for e in data['entries']):
            raise ContractError('Unresolved historical dispatch; reconcile first')
        charged = SharedBudget.charged(data)
        billed = sum((Decimal(str(e.get('actual_cost', 0))) for e in data['entries']), Decimal(0))
        billed += sum((Decimal(str(e['charged_dollars'])) for e in data.get('legacy', [])), Decimal(0))
        holds += max(Decimal(0), charged - billed)
        historical_hashes[str(path)] = file_hash(path)
    available = balance - holds - Decimal('.162631') - Decimal('.60')
    already_billed = Decimal(0)
    campaign_mode = approval.get('budget_mode') == 'progressive_campaign'
    if own.exists():
        prior = read(own)
        expected = approval['campaign_authorization_sha256'] if campaign_mode else file_hash(Path(approval['_authorization_path']))
        if (prior.get('authorization_sha256') != expected or any(e['status'] != 'completed' for e in prior['entries'])):
            raise ContractError('Existing allocation has unknown charges or different authorization')
        already_billed = sum((Decimal(str(e['actual_cost'])) for e in prior['entries']), Decimal(0))
    # A progressive campaign needs the reserve backed by real credit now. Each
    # POST independently verifies its additional maximum liability before reserve.
    required_now = Decimal(approval['reserve']) if campaign_mode else max(Decimal(0), Decimal(approval['hard_cap']) - already_billed)
    if available < required_now:
        raise ContractError('Verified credit cannot cover the required reserve after historical holds')
    return {'passed': True, 'checked_at': datetime.now(timezone.utc).isoformat(),
        'campaign_amendment_sha256': amendment['head_sha256'] if amendment else None,
        'accepted_historical_liability': str(amendment['liability']) if amendment else '0',
        'account_balance': str(balance), 'historical_holds': str(holds), 'historical_uncertainty': '.162631',
        'existing_reserves_held': '.60', 'available_after_holds': str(available),
        'remaining_allocation_required': str(required_now), 'progressive_reservations': campaign_mode,
        'historical_ledger_hashes': historical_hashes, 'endpoint': eligible[0], 'limits': protocol['limits'],
        'worker': worker, 'paid_calls': 0}


async def canonical_preflight(root, output, authorization):
    """Free GETs only; requires new explicit allocation, never the old pilot grant."""
    from .openrouter_resume import load_openrouter
    from .run_budget import RunBudget
    output = canonical_output(root, output)
    protocol = canonical_load(root, output)
    authorization = Path(authorization).resolve()
    approval = read(authorization)
    if (approval.get('authorized') is not True or approval.get('confirmation_source') != 'explicit_user_confirmation' or
            not approval.get('confirmation') or approval.get('protocol_sha256') != file_hash(output / 'protocol.json')):
        raise ContractError('New explicit run authorization required before live preflight')
    offline = read(output / 'offline_validation.json')
    if offline.get('passed') is not True or offline['protocol_sha256'] != file_hash(output / 'protocol.json'):
        raise ContractError('Successful canonical dry-run required')
    load_openrouter(root)
    own = root / 'outputs/research/backbone_api_budget/allocations' / ('canonical_' + protocol['run_id']) / 'global_budget.json'
    if approval.get('budget_mode') == 'progressive_campaign':
        own = own.parent.parent / ('campaign_' + approval['campaign_id']) / 'global_budget.json'
    check = dict(approval, _authorization_path=str(authorization))
    receipt = canonical_credit_route(root, protocol, check, own)
    receipt.update(authorization_sha256=file_hash(authorization), protocol_sha256=file_hash(output / 'protocol.json'))
    save(output / 'live_preflight.json', receipt)
    return RunBudget(root, output, authorization).receipt()


async def canonical_run(root, output, authorization, *, requirement_planner=None,
                        semantic_relation_assessor=None, evidence_gap_recovery_controller=None,
                        evidence_gap_retriever=None, evidence_gap_local_recoverer=None):
    """Reuse original native+proof implementation, journals and submission codec."""
    from .openrouter_resume import load_openrouter, WaferLimit
    from .run_budget import RunBudget
    from .contracts import EvidenceError
    import shutil
    output = canonical_output(root, output)
    protocol = canonical_load(root, output)
    current_worker_check()
    configure_native_environment(root)
    load_openrouter(root)
    budget = RunBudget(root, output, authorization)
    limits = WaferLimit(**protocol['limits'])
    fields, originals = canonical_inputs(root, protocol['cohort'], canonical_profile(root, protocol['profile'])[1])
    metadata = {r['id']: r for r in load_metadata(root / 'data/raw/metadata.csv')}
    with run_lock(output):
        # New process-local copy on each resume: never open the frozen index in
        # the writable upstream store, never reuse possibly modified metadata.
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix='wattbot-native-') as temporary:
            working = Path(temporary)
            shutil.copyfile(Path(protocol['index']) / 'native.db', working / 'native.db')
            if file_hash(working / 'native.db') != file_hash(Path(protocol['index']) / 'native.db'):
                raise ContractError('Working index copy integrity failed')
            bot = SubmissionKohakuWattBot(root, Path(protocol['reference']), working, budget, limits,
                Path(protocol['policy']), native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'],
                requirement_planner=requirement_planner,
                semantic_relation_assessor=semantic_relation_assessor,
                evidence_gap_recovery_controller=evidence_gap_recovery_controller,
                evidence_gap_retriever=evidence_gap_retriever,
                evidence_gap_local_recoverer=evidence_gap_local_recoverer)
            bot.native_budget = SubmissionNativeBudget(budget, protocol['native_tag'])
            (output / 'questions').mkdir(exist_ok=True)
            try:
                for original in originals:
                    identifier = original['id']
                    result = canonical_checkpoint(output, protocol, identifier)
                    if result is None:
                        question = Question.from_dict({k: original[k] for k in ('id', 'question', 'answer_unit')})
                        try:
                            result = await bot.answer(question)
                        except EvidenceError as exc:
                            if not getattr(exc, 'proof_attempts', None) or not getattr(exc, 'native_control', None):
                                raise
                            # Source verification failed after real inference.
                            # Record explicit abstention, never a guessed fallback.
                            entries = [e for e in budget._read()['entries'] if e['question_id'] == identifier]
                            result = {'id': identifier, 'status': 'abstain', 'answer_type': 'scalar',
                                'submission': {'id': identifier, 'answer_value': 'is_blank', 'answer_unit': question.answer_unit,
                                'ref_id': 'is_blank', 'explanation': 'Generated proof remains unresolved under source verification.'},
                                'proof_attempts': exc.proof_attempts, 'rejection': str(exc),
                                'recovery_trace': getattr(exc, 'recovery_trace', None),
                                'verification': 'unresolved_source_bound_proof', 'native_control': exc.native_control,
                                'evidence': [], 'mock_inference': False, 'primary_backbone': 'kohaku_source_native',
                                'answer_head': 'source_bound_scientific', 'native_calls': bot.native_budget.calls,
                                'scientific_calls': [{'number': e['number'], 'response_id': read(budget.directory / f'response-{e["number"]:04d}.json')['id'],
                                    'actual_dollars': e['actual_cost']} for e in entries if e['candidate'] == protocol['scientific_tag']],
                                'actual_dollars': str(sum((Decimal(e['actual_cost']) for e in entries), Decimal(0)))}
                        prediction_row(original, result, metadata, protocol['pdf_hashes'])
                        result = canonical_save_checkpoint(output, protocol, result)
                    print(identifier, result['status'], flush=True)
                    save(output / 'progress.json', {'state': 'running', 'last_completed': identifier,
                        'completed': len(read(output / 'checkpoint_hashes.json')), 'total': len(originals),
                        'budget': budget.receipt()})
                validation = canonical_export(root, output)
                if protocol['cohort'] == 'smoke':
                    checkpoints = read(output / 'checkpoint_hashes.json')
                    results = [read(output / 'questions' / (i + '.json')) for i in protocol['question_ids']]
                    passed = all(r.get('verification') not in {'unresolved_source_bound_proof', 'unverified_native_fallback'}
                                 and r['status'] == 'answer' for r in results)
                    save(output / 'smoke_receipt.json', {'passed': passed, 'actual_end_to_end_inference': True,
                        'question_ids': protocol['question_ids'], 'checkpoint_hashes': checkpoints,
                        'protocol_sha256': file_hash(output / 'protocol.json'),
                        'compatibility_digest': protocol['compatibility_digest'],
                        'independent_validation': False, 'correctness_measured': False, 'budget': budget.receipt()})
                save(output / 'progress.json', {'state': 'complete', 'completed': len(originals), 'budget': budget.receipt()})
                return validation
            except BaseException as exc:
                save(output / 'progress.json', {'state': 'blocked', 'reason': str(exc),
                    'completed_checkpoints': read(output / 'checkpoint_hashes.json') if (output / 'checkpoint_hashes.json').exists() else {},
                    'resume_same_command': True, 'unknown_charges_never_retried': True})
                raise


def canonical_smoke_review(root, output):
    """Grade only the explicitly authorized exposed diagnostics, after inference."""
    import csv
    import importlib.util
    from .run_budget import RunBudget
    output = canonical_output(root, output)
    protocol = canonical_load(root, output)
    ids = ['q222', 'q243', 'q133']
    if protocol['cohort'] != 'smoke' or protocol['question_ids'] != ids:
        raise ContractError('Only the authorized fixed smoke diagnostics may be graded')
    original_receipt = read(output / 'smoke_receipt.json')
    if not original_receipt['actual_end_to_end_inference']:
        raise ContractError('Actual native/retrieval/proof smoke required')
    labels = {}
    with (root / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['id'] not in ids:
                continue
            labels[row['id']] = {k: row[k] for k in ('id', 'answer_value', 'answer_unit', 'ref_id')}
    if set(labels) != set(ids):
        raise ContractError('Permitted diagnostic labels unavailable')
    spec = importlib.util.spec_from_file_location('canonical_diagnostic_scorer', root / 'Score.py')
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    outcomes = {}
    for identifier in ids:
        result = canonical_checkpoint(output, protocol, identifier)
        if result is None:
            raise ContractError('Smoke incomplete; no full dispatch')
        sub = result['submission']
        value_correct = bool(scorer.row_bits(labels[identifier], sub)['val'])
        precision, recall, f1 = scorer.ref_prf(labels[identifier]['ref_id'], sub['ref_id'])
        assessment = result.get('operand_binding_verification', {})
        verified = assessment.get('status') in {'source_constraints_checked', 'not_applicable_categorical'}
        no_fallback = result['status'] == 'answer' and result.get('verification') not in {
            'unresolved_source_bound_proof', 'unverified_native_fallback', 'rejected_model_proof'}
        geometry = True
        if identifier == 'q222':
            geometry_ids = {p['id'] for p in result.get('evidence', []) if p.get('source_kind') == 'original_pdf_geometry_table'}
            geometry = (len(result.get('facts', [])) >= 2 and
                all(f['evidence_id'] in geometry_ids for f in result['facts'] if 'value' in f))
        outcomes[identifier] = {'answer_value': sub['answer_value'], 'ref_id': sub['ref_id'],
            'value_correct': value_correct, 'citation_precision': precision, 'citation_recall': recall,
            'citation_f1': f1, 'source_verification': verified, 'no_unexpected_fallback': no_fallback,
            'required_geometry': geometry, 'passed': value_correct and f1 == 1 and verified and no_fallback and geometry}
    canonical_export(root, output)  # Revalidate IDs/units/citations and provenance.
    review = {'passed': original_receipt['passed'] and all(v['passed'] for v in outcomes.values()),
        'question_ids': ids, 'outcomes': outcomes, 'independent_validation': False,
        'labels_accessed': 'Only explicitly authorized exposed q222/q243/q133, after prediction freeze',
        'smoke_receipt_sha256': file_hash(output / 'smoke_receipt.json'),
        'protocol_sha256': file_hash(output / 'protocol.json')}
    save(output / 'smoke_review.json', review)
    return review


async def canonical_campaign(root, output, campaign_authorization):
    """Supervise the existing preflight/run commands under one progressive grant."""
    from .run_budget import RunBudget
    output = canonical_output(root, output)
    campaign_authorization = Path(campaign_authorization).resolve()
    campaign = read(campaign_authorization)
    if (campaign.get('authorized') is not True or campaign.get('working_cap') != '2.50' or
            campaign.get('hard_cap') != '3.00' or campaign.get('reserve') != '0.50' or
            campaign.get('confirmation_source') != 'explicit_user_confirmation' or not campaign.get('confirmation')):
        raise ContractError('Explicit $3 smoke-plus-full campaign authorization required')
    runs = list(campaign['runs'].items())
    smoke_id, smoke = next((i, r) for i, r in runs if r['cohort'] == 'smoke')
    full_id, full = next((i, r) for i, r in runs if r['cohort'] == 'full')
    if Path(full['output']).resolve() != output:
        raise ContractError('Campaign full output boundary differs')
    campaign_dir = campaign_authorization.parent
    with run_lock(campaign_dir):
        try:
            review = None
            for run_id, run in [(smoke_id, smoke), (full_id, full)]:
                run_output = Path(run['output'])
                protocol = canonical_load(root, run_output)
                if file_hash(run_output / 'protocol.json') != run['protocol_sha256']:
                    raise ContractError('Authorized campaign protocol changed')
                auth_path = run_output / 'authorization.json'
                approval = read(run_output / 'authorization.template.json')
                approval.update(authorized=True, confirmation_source='explicit_user_confirmation',
                    confirmation=campaign['confirmation'], working_cap='2.50', hard_cap='3.00', reserve='0.50',
                    budget_mode='progressive_campaign', campaign_id=campaign['campaign_id'],
                    campaign_authorization=str(campaign_authorization),
                    campaign_authorization_sha256=file_hash(campaign_authorization))
                if run['cohort'] == 'full':
                    if not review or not review['passed']:
                        raise ContractError('Smoke failed; full campaign phase blocked')
                    smoke_output = Path(smoke['output'])
                    approval.update(smoke_receipt=str(smoke_output / 'smoke_receipt.json'),
                        smoke_receipt_sha256=file_hash(smoke_output / 'smoke_receipt.json'),
                        smoke_review=str(smoke_output / 'smoke_review.json'),
                        smoke_review_sha256=file_hash(smoke_output / 'smoke_review.json'))
                save_once(auth_path, approval)
                if run['cohort'] == 'smoke' and (run_output / 'smoke_review.json').exists():
                    # Preserve the passed smoke receipt/auth binding on resume;
                    # later full-phase spending must not rewrite its budget snapshot.
                    review = read(run_output / 'smoke_review.json')
                    if review['smoke_receipt_sha256'] != file_hash(run_output / 'smoke_receipt.json'):
                        raise ContractError('Frozen smoke review/receipt changed')
                    canonical_export(root, run_output)
                    if not review['passed']:
                        raise ContractError('Previously failed smoke blocks the full campaign')
                    continue
                save(campaign_dir / 'status.json', {'state': 'preflight', 'phase': run['cohort'], 'output': str(run_output)})
                await canonical_preflight(root, run_output, auth_path)
                save(campaign_dir / 'status.json', {'state': 'running', 'phase': run['cohort'], 'output': str(run_output)})
                await canonical_run(root, run_output, auth_path)
                if run['cohort'] == 'smoke':
                    review = canonical_smoke_review(root, run_output)
                    if not review['passed']:
                        raise ContractError('End-to-end smoke answer/citation/source gate failed; full run not started')
            final = {'state': 'complete', 'smoke_passed': True, 'full_completed': 317,
                'full_output': full['output'], 'budget': RunBudget(root, output, output / 'authorization.json').receipt()}
            save(campaign_dir / 'status.json', final)
            return final
        except BaseException as exc:
            existing = read(campaign_dir / 'status.json') if (campaign_dir / 'status.json').exists() else {}
            existing.update(state='stopped', reason=str(exc), error_type=type(exc).__name__,
                full_completed=len(read(output / 'checkpoint_hashes.json')) if (output / 'checkpoint_hashes.json').exists() else 0,
                full_csv_ready=False)
            save(campaign_dir / 'status.json', existing)
            raise


def canonical_main(root, options):
    output = canonical_output(root, options.output)
    action = options.action
    if action == 'campaign':
        if not options.authorization:
            raise ContractError('Explicit shared campaign authorization required')
        return asyncio.run(canonical_campaign(root, output, options.authorization))
    if action in {'prepare', 'dry-run'}:
        protocol = canonical_prepare(root, output, options.profile, options.cohort)
        if action == 'prepare':
            return {'protocol': str(output / 'protocol.json'), 'forecast': protocol['forecast'],
                    'authorization': 'DRAFT_ONLY_NO_PAID_CALLS'}
        return asyncio.run(canonical_dry_run(root, output))
    frozen = canonical_load(root, output)
    if frozen['profile'] != options.profile:
        raise ContractError('CLI profile differs from the frozen run; resume with the original profile')
    if action == 'export':
        return canonical_export(root, output)
    if not options.authorization:
        raise ContractError('Explicit new authorization file required; preparation does not grant spending')
    if action == 'preflight':
        return asyncio.run(canonical_preflight(root, output, options.authorization))
    protocol = canonical_load(root, output)
    if (action == 'smoke') != (protocol['cohort'] == 'smoke'):
        raise ContractError('Smoke/full action must match the frozen cohort')
    return asyncio.run(canonical_run(root, output, options.authorization))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'preflight', 'smoke', 'run', 'export'])
    parser.add_argument('--root', type=Path, default=Path.cwd())
    options = parser.parse_args()
    root = options.root.resolve()
    output = root / 'outputs/submission/trial_01'
    if options.action == 'prepare':
        prepare(root, output)
    elif options.action == 'export':
        export(root, output)
    elif options.action == 'preflight':
        asyncio.run(preflight(root, output))
    else:
        asyncio.run(run(root, output, smoke_only=options.action == 'smoke'))


if __name__ == '__main__':
    main()
