"""Controlled native PDF-table augmentation; exact paid-response reuse, never retries."""
import argparse
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import time

from wattbot.answer_serialization import serialize_answer
from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, EvidencePacket, SourceSpan
from wattbot.scientific import refine
from wattbot.scientific_policy import preserve_categorical_scope
from wattbot.scientific_run import controls, frozen_system, read
from wattbot.storage import run_lock, save

ROOT = Path(__file__).resolve().parents[3]
MIGRATION = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs/research/backbone_duel_20261114/answer_contract/linux_full_prompt'
OUTPUT = MIGRATION / 'pdf_table_ablation'
TAG = 'kohaku_scientific_pdf_tables'


def packets(question_id, receipt):
    path = OUTPUT / 'packets' / (question_id + '.json')
    if file_hash(path) != receipt['questions'][question_id]['packets_sha256']:
        raise ContractError('Frozen original-PDF table packets changed')
    restored = []
    for row in read(path):
        row['spans'] = [SourceSpan(**span) for span in row['spans']]
        restored.append(EvidencePacket(**row))
    return restored


def authorize():
    preflight = read(OUTPUT / 'offline_preflight.json')
    original, questions, _, _ = controls(ROOT, SOURCE)
    assert preflight['question_ids'] == original['question_ids']
    assert preflight['source_protocol_sha256'] == file_hash(SOURCE / 'protocol.json')
    assert '217 passed' in (MIGRATION / 'pytest_serialized_production.log').read_text()
    budget = SharedBudget.for_workspace(ROOT)
    limits = ModelLimit(**preflight['limits'])
    limits.validate()
    maximum = (Decimal(limits.max_request_bytes + 8192) * Decimal(limits.input_per_million) +
               Decimal(limits.max_output_tokens) * Decimal(limits.output_per_million)) / 1000000
    assert maximum * 52 < Decimal(budget.receipt()['remaining_working_dollars'])
    protocol = {'question_ids': original['question_ids'], 'limits': preflight['limits'],
        'candidate': TAG, 'maximum_physical_calls': 52, 'max_attempts_per_question': 2,
        'worst_full_quota_dollars': str(maximum * 52), 'budget_before': budget.receipt(),
        'comparison': 'Same saved native retrieval and entire original system prompt, same scoped fallback and serialization on both sides. Only source-hashed original-PDF table packets are added; no gold-guided page choice.',
        'byte_guard': '400000-byte admission cap only; all first requests fit without any context truncation. Model, temperature, output tokens, token prices and numerical logic unchanged.',
        'exact_response_reuse_from': 'kohaku_scientific_contract_full_prompt',
        'retention': 'Require correctness improvement without regressions relative to the existing scientific head, followed by original-source review. Otherwise keep PDF tables experimental/off.',
        'scorer_sha256': original['scorer_sha256'], 'independent_validation': False}
    assert not (OUTPUT / 'protocol.json').exists()
    save(OUTPUT / 'protocol.json', protocol)
    provider = read(SOURCE / 'provider_contract.json')
    provider['limits'] = preflight['limits']
    provider_path = OUTPUT / 'provider_contract.json'
    save(provider_path, provider)
    base = SOURCE / 'categorical_scope_guard'
    base_freeze = read(base / 'prediction_freeze.json')
    baseline = {}
    for question in questions:
        path = base / 'questions' / (question.id + '.json')
        assert file_hash(path) == base_freeze['predictions'][question.id]
        baseline[question.id] = serialize_answer(question, read(path))
    save(OUTPUT / 'baseline.json', baseline)
    old_auth = read(SOURCE / 'live_authorization.json')
    source_paths = list((ROOT / 'wattbot').glob('*.py')) + list((ROOT / 'tests').glob('*.py'))
    source_paths += [Path(__file__).resolve(), MIGRATION / 'prepare_table_ablation.py',
        MIGRATION / 'pytest_serialized_production.log', OUTPUT / 'offline_preflight.json',
        OUTPUT / 'baseline.json', provider_path, SOURCE / 'source_snapshot.zip', SOURCE / 'inputs.json',
        ROOT / 'Score.py', ROOT / 'data/splits/retrieval_seed2026.json',
        ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json']
    source_paths += list((OUTPUT / 'packets').glob('*.json'))
    source_paths += [Path(path) for path in old_auth['source_hashes'] if 'evaluation_provider_' in path]
    auth = {'policy': 'current-backbone-comparison', 'comparison_ready': True,
        'adapter_checks_passed': True, 'blocking_issues': [],
        'authorization': 'User instruction 2026-11-14: compare current candidates with disclosed figure/equation limitations',
        'permitted_candidates': [TAG], 'protocol_sha256': file_hash(OUTPUT / 'protocol.json'),
        'source_hashes': {str(path): file_hash(path) for path in source_paths},
        'provider_receipt': str(provider_path), 'provider_receipt_sha256': file_hash(provider_path),
        'fidelity_limitations': ['Native inferred table geometry is not independently pixel-verified',
            'Semantic row/header/scope selection remains model assessed', 'No chart numerical reading or full equation extraction']}
    auth_path = OUTPUT / 'live_authorization.json'
    save(auth_path, auth)
    budget.authorize_fidelity(auth_path, OUTPUT / 'protocol.json')
    budget.authorize_single_writer(MIGRATION / 'windows_single_writer_confirmation.json')
    print('TABLE_ABLATION_AUTHORIZED', protocol['worst_full_quota_dollars'])


def run():
    _, questions, native, _ = controls(ROOT, SOURCE)
    protocol = read(OUTPUT / 'protocol.json')
    receipt = read(OUTPUT / 'offline_preflight.json')
    limits = ModelLimit(**protocol['limits'])
    budget = SharedBudget.for_workspace(ROOT)
    budget.authorize_fidelity(OUTPUT / 'live_authorization.json', OUTPUT / 'protocol.json')
    budget.authorize_single_writer(MIGRATION / 'windows_single_writer_confirmation.json')
    (OUTPUT / 'questions').mkdir(exist_ok=True)
    with run_lock(OUTPUT):
        for index, question in enumerate(questions, 1):
            target = OUTPUT / 'questions' / (question.id + '.json')
            if target.exists():
                continue
            count = 0
            calls = []
            def complete(system, prompt):
                nonlocal count
                count += 1
                if count > 2:
                    raise ContractError('Table proof attempt bound exceeded')
                kwargs = {'model': limits.model, 'messages': [{'role': 'system', 'content': system},
                    {'role': 'user', 'content': prompt}], 'temperature': 0, 'max_tokens': 8192,
                    'response_format': {'type': 'json_object'}, 'provider': {'max_price': {'request': '0'}}}
                body, _ = limits.request(kwargs)
                journal = budget._read()['entries']
                own = [entry for entry in journal if entry['candidate'] == TAG and entry['question_id'] == question.id]
                if len(own) > 2 or any(entry['status'] != 'completed' for entry in own):
                    raise ContractError('Uncertain table charge; no retry')
                matches = [entry for entry in own if entry['request_hash'] == digest(body)]
                if not matches:
                    matches = [entry for entry in journal if entry['candidate'] == protocol['exact_response_reuse_from'] and
                        entry['question_id'] == question.id and entry['status'] == 'completed' and entry['request_hash'] == digest(body)]
                entry = matches[0] if matches else None
                reused = bool(entry)
                if entry is None and (len(own) >= 2 or count <= len(own)):
                    raise ContractError('Table resume request changed; no extra paid attempt')
                if entry is not None:
                    if digest(read(budget.directory / f'request-{entry["number"]:04d}.json')) != digest(body):
                        raise ContractError('Saved request body changed')
                    raw = read(budget.directory / f'response-{entry["number"]:04d}.json')
                    if raw.get('usage') != entry['usage']:
                        raise ContractError('Saved response cost changed')
                else:
                    raw = budget.call(TAG, question.id, limits, kwargs, pricing_verified=True)
                    entry = budget._read()['entries'][-1]
                calls.append({'number': entry['number'], 'replayed': reused, 'response_id': raw['id'],
                    'actual_dollars': entry['actual_cost'], 'api_seconds': entry['seconds'],
                    'provider': raw.get('provider'), 'model': raw.get('model')})
                return {'content': raw['choices'][0]['message']['content'], 'response_id': raw['id']}
            save(OUTPUT / 'progress.json', {'state': 'running', 'id': question.id, 'question': index, 'total': 26})
            start = time.perf_counter()
            result = refine(question, native[question.id], packets(question.id, receipt), complete,
                            max_attempts=2, system=frozen_system(SOURCE))
            result = serialize_answer(question, preserve_categorical_scope(result, native[question.id]))
            result.update(calls=calls, elapsed_seconds=time.perf_counter() - start,
                          protocol_sha256=file_hash(OUTPUT / 'protocol.json'))
            save(target, result)
            print(f'[{index}/26] {question.id}: {result["status"]}', flush=True)
        save(OUTPUT / 'prediction_freeze.json', {'protocol_sha256': file_hash(OUTPUT / 'protocol.json'),
            'predictions': {question.id: file_hash(OUTPUT / 'questions' / (question.id + '.json')) for question in questions},
            'budget': budget.receipt()})


def evaluate():
    from wattbot.evaluation import grade_rows
    _, questions, _, _ = controls(ROOT, SOURCE)
    frozen = read(OUTPUT / 'prediction_freeze.json')
    assert frozen['protocol_sha256'] == file_hash(OUTPUT / 'protocol.json')
    assert set(frozen['predictions']) == {question.id for question in questions}
    assert all(file_hash(OUTPUT / 'questions' / (question_id + '.json')) == sha for question_id, sha in frozen['predictions'].items())
    predictions = {question.id: read(OUTPUT / 'questions' / (question.id + '.json')) for question in questions}
    baseline = read(OUTPUT / 'baseline.json')
    import csv
    gold = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in predictions:
                gold.append({key: row[key] for key in ('id', 'answer_value', 'answer_unit', 'ref_id')})
    scores = {name: grade_rows(ROOT, gold, [record['submission'] for record in records.values()], records)
              for name, records in [('scientific_control', baseline), ('pdf_tables', predictions)]}
    before = {row['id']: row for row in scores['scientific_control']['per_question']}
    regressions = [row['id'] for row in scores['pdf_tables']['per_question'] if before[row['id']]['value_correct'] and not row['value_correct']]
    budget = SharedBudget.for_workspace(ROOT)
    paid = [entry for entry in budget._read()['entries'] if entry['candidate'] == TAG]
    result = {'scores': scores, 'correctness_regressions': regressions,
        'retention_correctness_gate': not regressions and scores['pdf_tables']['answer_correctness'] > scores['scientific_control']['answer_correctness'],
        'new_paid_calls': len(paid), 'new_actual_dollars': str(sum((Decimal(entry['actual_cost']) for entry in paid), Decimal(0))),
        'independent_validation': False, 'source_review_required_before_promotion': True,
        'budget': budget.receipt()}
    assert not (OUTPUT / 'evaluation.json').exists()
    save(OUTPUT / 'evaluation.json', result)
    print({name: scores[name]['answer_correctness'] for name in scores}, 'regressions', regressions, 'new cost', result['new_actual_dollars'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['authorize', 'run', 'evaluate'])
    args = parser.parse_args()
    {'authorize': authorize, 'run': run, 'evaluate': evaluate}[args.action]()
