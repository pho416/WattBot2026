"""Controlled changed-head inference on frozen native evidence, not a holdout."""
import asyncio
import csv
from decimal import Decimal
from pathlib import Path
import time

from wattbot.answer_serialization import serialize_answer
from wattbot.api_budget import ModelLimit, SharedBudget, safe_json
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.evaluation import grade_rows
from wattbot.kohaku_production import KohakuWattBot
from wattbot.production_run import configure_native_environment
from wattbot.scientific_run import read
from wattbot.storage import run_lock, save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent / 'selection_ablation'


async def run():
    configure_native_environment(ROOT)
    protocol = read(OUTPUT / 'protocol.json')
    questions = load_inputs(ROOT, OUTPUT)
    budget = SharedBudget.for_workspace(ROOT)
    budget.authorize_fidelity(OUTPUT / 'live_authorization.json', OUTPUT / 'protocol.json')
    budget.authorize_single_writer(OUTPUT.parent.parent / 'windows_single_writer_confirmation.json')
    provider = read(OUTPUT.parent / 'provider_contract.json')
    if not provider.get('verified') or provider['limits'] != protocol['limits']:
        raise RuntimeError('Changed provider contract')
    limits = ModelLimit(**protocol['limits'])
    previous = [entry for entry in budget._read()['entries'] if entry['candidate'] == protocol['scientific_tag']]
    remaining = protocol['maximum_physical_calls'] - len(previous)
    worst = (Decimal(limits.max_request_bytes + 8192) * Decimal(limits.input_per_million) +
             Decimal(limits.max_output_tokens) * Decimal(limits.output_per_million)) / 1000000
    if worst * remaining > Decimal(budget.receipt()['remaining_working_dollars']):
        raise RuntimeError('Full remaining ablation quota exceeds the global budget')
    bot = KohakuWattBot(ROOT, Path(protocol['reference']), Path(protocol['index']), budget, limits,
        Path(protocol['policy']), native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'])
    with run_lock(OUTPUT):
        (OUTPUT / 'questions').mkdir(exist_ok=True)
        manifest_path = OUTPUT / 'checkpoint_hashes.json'
        manifest = read(manifest_path) if manifest_path.exists() else {}
        for question in questions:
            path = OUTPUT / 'questions' / (question.id + '.json')
            if path.exists():
                if manifest.get(question.id) != file_hash(path):
                    raise RuntimeError('Ablation checkpoint changed')
                continue
            original_path = Path(protocol['controls'][question.id]['path'])
            if file_hash(original_path) != protocol['controls'][question.id]['sha256']:
                raise RuntimeError('Frozen native evidence/control changed')
            original = read(original_path)
            native = dict(original, submission=original['native_submission'],
                          evidence=original['native_evidence'])
            native['status'] = 'abstain' if native['submission']['answer_value'] == 'is_blank' else 'answer'
            start = time.perf_counter()
            result, calls = await bot.refine_native(question, native)
            result = serialize_answer(question, result)
            result.update(scientific_calls=calls, elapsed_seconds=time.perf_counter() - start,
                actual_dollars=str(sum((Decimal(call['actual_dollars']) for call in calls), Decimal(0))),
                baseline=serialize_answer(question, original), source_control_sha256=file_hash(original_path))
            save(path, safe_json(result))
            manifest[question.id] = file_hash(path)
            save(manifest_path, manifest)
            print(question.id, result['status'], 'completed', flush=True)
        freeze_path = OUTPUT / 'prediction_freeze.json'
        if not freeze_path.exists():
            save(freeze_path, {'predictions': manifest, 'protocol_sha256': file_hash(OUTPUT / 'protocol.json'),
                              'budget': budget.receipt(), 'measurement_kind': 'changed_head_on_exposed_frozen_evidence'})
    return evaluate()


def evaluate():
    target = OUTPUT / 'evaluation.json'
    if target.exists():
        return read(target)
    frozen = read(OUTPUT / 'prediction_freeze.json')
    questions = load_inputs(ROOT, OUTPUT)
    if (frozen['protocol_sha256'] != file_hash(OUTPUT / 'protocol.json') or
            set(frozen['predictions']) != {question.id for question in questions} or any(
            file_hash(OUTPUT / 'questions' / (identifier + '.json')) != sha for identifier, sha in frozen['predictions'].items())):
        raise RuntimeError('Freeze all ablation predictions before reading selected gold')
    records = {question.id: read(OUTPUT / 'questions' / (question.id + '.json')) for question in questions}
    before = {identifier: record['baseline'] for identifier, record in records.items()}
    gold = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in records:
                gold.append({key: row[key] for key in ['id', 'answer_value', 'answer_unit', 'ref_id']})
    scores = {label: grade_rows(ROOT, gold, [record['submission'] for record in candidate.values()], candidate)
              for label, candidate in [('baseline', before), ('evidence_selection', records)]}
    correct = {row['id']: row['value_correct'] for row in scores['baseline']['per_question']}
    regressions = [row['id'] for row in scores['evidence_selection']['per_question'] if
                   correct[row['id']] and not row['value_correct']]
    gain = scores['evidence_selection']['answer_correctness'] > scores['baseline']['answer_correctness']
    result = {'scores': scores, 'correctness_regressions': regressions,
        'retention_correctness_gate': gain and not regressions,
        'measurement_kind': 'paid_changed_head_ablation_on_exposed_frozen_native_evidence',
        'independent_accuracy_measurement': False, 'baseline_has_new_predicate_serializer': True,
        'evidence_completeness_verified_count': sum(bool(record.get('evidence_completeness')) for record in records.values()),
        'operand_semantic_correctness_independently_measured': False,
        'actual_dollars': str(sum((Decimal(record['actual_dollars']) for record in records.values()), Decimal(0))),
        'new_physical_calls': sum(len(record['scientific_calls']) for record in records.values()),
        'budget': SharedBudget.for_workspace(ROOT).receipt()}
    save(target, result)
    return result


if __name__ == '__main__':
    result = asyncio.run(run())
    print({label: {'correctness': score['answer_correctness'], 'score': score['official_score'],
                  'citation_f1': score['citation_f1']} for label, score in result['scores'].items()})
