"""Fresh question-only development validation through the selected production pipeline."""
from decimal import Decimal
import os
from pathlib import Path
import sys

from wattbot.generation.api_budget import ModelLimit, SharedBudget, execution_environment, safe_json
from wattbot.native.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.native.kohaku_production import KohakuWattBot
from wattbot.native.scientific_run import read
from wattbot.storage import run_lock, save


def configure_native_environment(root):
    cache = root / 'data/phase2/models/hf_native'
    if not (cache / 'hub').is_dir() or not (cache / 'modules').is_dir():
        raise ContractError('Preserved native Jina caches unavailable; no implicit download')
    settings = {'HF_HOME': str(cache), 'HF_HUB_CACHE': str(cache / 'hub'),
        'HF_MODULES_CACHE': str(cache / 'modules'), 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1',
        'CUDA_VISIBLE_DEVICES': '', 'LITELLM_LOCAL_MODEL_COST_MAP': 'True',
        'OMP_NUM_THREADS': '4', 'MKL_NUM_THREADS': '4', 'TOKENIZERS_PARALLELISM': 'false'}
    if 'transformers' in sys.modules and any(os.environ.get(key) != value for key, value in
            settings.items() if key.startswith('HF_')):
        raise ContractError('Transformers imported with another cache; start a fresh CLI process')
    os.environ.update(settings)
    return settings


async def run(root, output, authorization, ownership, *, requirement_planner=None,
              semantic_relation_assessor=None, evidence_gap_recovery_controller=None,
              evidence_gap_retriever=None, evidence_gap_local_recoverer=None):
    environment_settings = configure_native_environment(root)
    protocol = read(output / 'protocol.json')
    questions = load_inputs(root, output)
    if [question.id for question in questions] != protocol['question_ids']:
        raise ContractError('Production question-only protocol changed')
    budget = SharedBudget.for_workspace(root)
    budget.authorize_fidelity(authorization, output / 'protocol.json')
    budget.authorize_single_writer(ownership)
    limits = ModelLimit(**protocol['limits'])
    auth = read(authorization)
    provider_path = Path(auth['provider_receipt'])
    provider = read(provider_path)
    if (file_hash(provider_path) != auth['provider_receipt_sha256'] or
            provider.get('verified') is not True or provider['limits'] != protocol['limits'] or
            provider.get('zero_request_fee_cap') != '0'):
        raise ContractError('Production provider contract changed')
    bot = KohakuWattBot(root, Path(protocol['reference']), Path(protocol['index']), budget, limits,
        Path(protocol['policy']), native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'],
        requirement_planner=requirement_planner,
        semantic_relation_assessor=semantic_relation_assessor,
        evidence_gap_recovery_controller=evidence_gap_recovery_controller,
        evidence_gap_retriever=evidence_gap_retriever,
        evidence_gap_local_recoverer=evidence_gap_local_recoverer)
    with run_lock(output):
        environment = execution_environment()
        environment['native_cache_environment'] = environment_settings
        save(output / 'execution_environment.json', environment)
        if not environment['key_available'] or not environment['http_worker']['key_available']:
            raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
        (output / 'questions').mkdir(exist_ok=True)
        manifest_path = output / 'checkpoint_hashes.json'
        manifest = read(manifest_path) if manifest_path.exists() else {}
        for index, question in enumerate(questions, 1):
            target = output / 'questions' / (question.id + '.json')
            if target.exists():
                if manifest.get(question.id) != file_hash(target):
                    raise ContractError('Production checkpoint changed')
                continue
            save(output / 'progress.json', {'state': 'running', 'id': question.id, 'question': index,
                'total': len(questions), 'budget': budget.receipt()})
            result = await bot.answer(question)
            result['protocol_sha256'] = file_hash(output / 'protocol.json')
            save(target, safe_json(result))
            manifest[question.id] = file_hash(target)
            save(manifest_path, manifest)
            print(f'[{index}/{len(questions)}] {question.id}: {result["status"]}', flush=True)
        freeze = output / 'prediction_freeze.json'
        if not freeze.exists():
            save(freeze, {'protocol_sha256': file_hash(output / 'protocol.json'), 'predictions': manifest,
                'budget': budget.receipt(), 'authorization_sha256': file_hash(authorization)})
        save(output / 'progress.json', {'state': 'complete', 'predictions': len(questions)})
    return budget.receipt()


def evaluate(root, output):
    protocol = read(output / 'protocol.json')
    questions = load_inputs(root, output)
    frozen = read(output / 'prediction_freeze.json')
    if (frozen['protocol_sha256'] != file_hash(output / 'protocol.json') or
            set(frozen['predictions']) != {question.id for question in questions} or any(
                file_hash(output / 'questions' / (question_id + '.json')) != sha
                for question_id, sha in frozen['predictions'].items())):
        raise ContractError('Freeze every production prediction before grading')
    records = {question.id: read(output / 'questions' / (question.id + '.json')) for question in questions}
    import csv
    from wattbot.evaluation import grade_rows
    gold = []
    with (root / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in records:
                gold.append({key: row[key] for key in ('id', 'answer_value', 'answer_unit', 'ref_id')})
    native = {question_id: dict(record, submission=record['native_submission'], evidence=record['native_evidence'])
              for question_id, record in records.items()}
    scores = {name: grade_rows(root, gold, [record['submission'] for record in candidate.values()], candidate)
              for name, candidate in [('native_control', native), ('production', records)]}
    if all('raw_response_plain_contract_submission' in record for record in records.values()):
        plain = {identifier: dict(record, submission=record['raw_response_plain_contract_submission'])
                 for identifier, record in records.items()}
        scores['raw_response_plain_contract'] = grade_rows(root, gold,
            [record['submission'] for record in plain.values()], plain)
    before = {row['id']: row for row in scores['native_control']['per_question']}
    regressions = [row['id'] for row in scores['production']['per_question'] if
                   before[row['id']]['value_correct'] and not row['value_correct']]
    result = {'scores': scores, 'correctness_regressions': regressions,
        'fresh_development_measurement': protocol.get('measurement_kind', 'fresh_development') == 'fresh_development',
        'locked_or_frozen_validation_used': False,
        'target_90_percent_achieved_on_this_sample': scores['production']['answer_correctness'] >= .9,
        'general_90_percent_claim_supported': False,
        'actual_dollars': str(sum((Decimal(record['actual_dollars']) for record in records.values()), Decimal(0))),
        'budget': SharedBudget.for_workspace(root).receipt()}
    target = output / 'evaluation.json'
    if target.exists():
        return read(target)
    save(target, result)
    return result
