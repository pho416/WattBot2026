"""Hold the saved first proof fixed; charge only a genuinely new recovery proof."""
import asyncio
import csv
from decimal import Decimal
from functools import partial
import json
from pathlib import Path
import time

from wattbot.answer_serialization import serialize_answer
from wattbot.api_budget import ModelLimit, SharedBudget, safe_json
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.evaluation import grade_rows
from wattbot.kohaku_production import KohakuWattBot
from wattbot.production_run import configure_native_environment
from wattbot.scientific import native_packets, refine
from wattbot.scientific_policy import preserve_categorical_scope
from wattbot.scientific_run import ProofCompletion, read
from wattbot.source_selection import evaluate_source_bound
from wattbot.storage import run_lock, save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent / 'scope_ablation'


class SeededCompletion:
    def __init__(self, seed, complete):
        self.seed, self.complete, self.count, self.calls = seed, complete, 0, []

    def __call__(self, system, prompt):
        self.count += 1
        if self.count == 1:
            attempt = self.seed['proof_attempts'][0]
            original = self.seed['scientific_calls'][0]
            self.calls.append(dict(original, actual_dollars='0', api_seconds=0, replayed=True,
                replay_kind='Fixed original first proof for controlled validator/recovery ablation; not a prediction under the new prompt',
                original_actual_dollars=original['actual_dollars']))
            return {'content': json.dumps(attempt['raw_proof']), 'response_id': attempt['response_id']}
        if self.count != 2:
            raise RuntimeError('Only one genuinely new recovery proof permitted')
        result = self.complete(system, prompt)
        self.calls.append(self.complete.calls[-1])
        return result


async def run():
    configure_native_environment(ROOT)
    questions = load_inputs(ROOT, OUTPUT)
    protocol = read(OUTPUT / 'protocol.json')
    budget = SharedBudget.for_workspace(ROOT)
    budget.authorize_fidelity(OUTPUT / 'live_authorization.json', OUTPUT / 'protocol.json')
    budget.authorize_single_writer(OUTPUT.parent.parent / 'windows_single_writer_confirmation.json')
    bot = KohakuWattBot(ROOT, Path(protocol['reference']), Path(protocol['index']), budget,
        ModelLimit(**protocol['limits']), Path(protocol['policy']),
        native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'])
    with run_lock(OUTPUT):
        (OUTPUT / 'questions').mkdir(exist_ok=True)
        manifest = read(OUTPUT / 'checkpoint_hashes.json') if (OUTPUT / 'checkpoint_hashes.json').exists() else {}
        for question in questions:
            target = OUTPUT / 'questions' / (question.id + '.json')
            if target.exists():
                if manifest.get(question.id) != file_hash(target):
                    raise RuntimeError('Scope checkpoint changed')
                continue
            control = protocol['controls'][question.id]
            path = Path(control['path'])
            if file_hash(path) != control['sha256']:
                raise RuntimeError('Original fresh prediction changed')
            seed = read(path)
            native = dict(seed, evidence=seed['native_evidence'], submission=seed['native_submission'],
                          status='abstain' if seed['native_submission']['answer_value'] == 'is_blank' else 'answer')
            start = time.perf_counter()
            if question.id in protocol['charged_question_ids']:
                complete = SeededCompletion(seed, ProofCompletion(budget, bot.limits, protocol['scientific_tag'], question.id))
                result, calls = await bot.refine_native(question, native, complete=complete)
                new_calls = [call for call in calls if 'replay_kind' not in call]
            else:
                attempts = iter(seed['proof_attempts'])
                result = refine(question, native, native_packets(native, bot.corpus),
                    lambda *unused: {'content': json.dumps(next(attempts)['raw_proof'])},
                    max_attempts=len(seed['proof_attempts']), proof_evaluator=partial(evaluate_source_bound, ROOT))
                result = preserve_categorical_scope(result, native)
                calls, new_calls = [], []
            result = serialize_answer(question, result)
            result.update(baseline=seed, calls=calls, new_calls=new_calls,
                new_actual_dollars=str(sum((Decimal(call['actual_dollars']) for call in new_calls), Decimal(0))),
                ablation_seconds=time.perf_counter() - start, original_prediction_sha256=file_hash(path))
            save(target, safe_json(result))
            manifest[question.id] = file_hash(target)
            save(OUTPUT / 'checkpoint_hashes.json', manifest)
            print(question.id, result['status'], 'new calls', len(new_calls), flush=True)
        if not (OUTPUT / 'prediction_freeze.json').exists():
            save(OUTPUT / 'prediction_freeze.json', {'predictions': manifest,
                'protocol_sha256': file_hash(OUTPUT / 'protocol.json'), 'budget': budget.receipt(),
                'measurement_kind': 'exposed_scope_recovery_ablation_with_fixed_first_responses'})
    return evaluate()


def evaluate():
    if (OUTPUT / 'evaluation.json').exists():
        return read(OUTPUT / 'evaluation.json')
    frozen = read(OUTPUT / 'prediction_freeze.json')
    questions = load_inputs(ROOT, OUTPUT)
    if (set(frozen['predictions']) != {question.id for question in questions} or
            frozen['protocol_sha256'] != file_hash(OUTPUT / 'protocol.json') or any(
                file_hash(OUTPUT / 'questions' / (identifier + '.json')) != sha for identifier, sha in frozen['predictions'].items())):
        raise RuntimeError('Freeze all scope predictions before scoring')
    records = {question.id: read(OUTPUT / 'questions' / (question.id + '.json')) for question in questions}
    before = {identifier: record['baseline'] for identifier, record in records.items()}
    gold = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in records:
                gold.append({key: row[key] for key in ['id', 'answer_value', 'answer_unit', 'ref_id']})
    scores = {name: grade_rows(ROOT, gold, [record['submission'] for record in candidate.values()], candidate)
              for name, candidate in [('baseline_fresh', before), ('source_scope_recovery', records)]}
    originals = {row['id']: row['value_correct'] for row in scores['baseline_fresh']['per_question']}
    regressions = [row['id'] for row in scores['source_scope_recovery']['per_question'] if originals[row['id']] and not row['value_correct']]
    result = {'scores': scores, 'correctness_regressions': regressions,
        'retention_correctness_gate': not regressions and scores['source_scope_recovery']['answer_correctness'] > scores['baseline_fresh']['answer_correctness'],
        'independent_accuracy_measurement': False,
        'measurement_kind': 'Exposed mechanism ablation; original first proof fixed, seven cases raw-response replay, only failed rate-scope recovery has new inference',
        'new_actual_dollars': str(sum((Decimal(record['new_actual_dollars']) for record in records.values()), Decimal(0))),
        'new_physical_calls': sum(len(record['new_calls']) for record in records.values()),
        'budget': SharedBudget.for_workspace(ROOT).receipt()}
    save(OUTPUT / 'evaluation.json', result)
    print({candidate: (score['answer_correctness'], score['official_score'], score['citation_f1']) for candidate, score in scores.items()})
    return result


if __name__ == '__main__':
    asyncio.run(run())
