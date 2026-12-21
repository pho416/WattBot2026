"""Frozen-source replay, not independent answer accuracy or new inference."""
import csv
from pathlib import Path
import time

from wattbot.answer_serialization import serialize_answer
from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.evaluation import grade_rows
from wattbot.scientific_run import read
from wattbot.storage import save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent
MIGRATION = OUTPUT.parent


def run(label='serialization_replay'):
    target = OUTPUT / (label + '.json')
    if target.exists():
        raise RuntimeError('Preserve completed ablations')
    results = {}
    for cohort in ['production_development', 'production_serialized_development']:
        directory = MIGRATION / cohort
        frozen = read(directory / 'prediction_freeze.json')
        inputs = read(directory / 'inputs.json')
        before, after, source_hashes, times = {}, {}, {}, []
        for row in inputs:
            question = Question.from_dict(row)
            path = directory / 'questions' / (question.id + '.json')
            if file_hash(path) != frozen['predictions'][question.id]:
                raise RuntimeError('Historical frozen prediction changed')
            before[question.id] = read(path)
            start = time.perf_counter()
            after[question.id] = serialize_answer(question, before[question.id])
            times.append(time.perf_counter() - start)
            source_hashes[str(path)] = file_hash(path)
        freeze_path = OUTPUT / (label + '_' + cohort + '_freeze.json')
        save(freeze_path, {'source_hashes': source_hashes, 'predictions': after,
                         'kind': 'frozen_response_replay', 'paid_calls': 0})
        gold = []
        with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle):
                if row['id'] in before:
                    gold.append({key: row[key] for key in ['id', 'answer_value', 'answer_unit', 'ref_id']})
        scores = {label: grade_rows(ROOT, gold, [record['submission'] for record in records.values()], records)
                  for label, records in [('before', before), ('after', after)]}
        originals = {row['id']: row['value_correct'] for row in scores['before']['per_question']}
        regressions = [row['id'] for row in scores['after']['per_question']
                       if originals[row['id']] and not row['value_correct']]
        results[cohort] = {'scores': scores, 'regressions': regressions,
            'serializer_seconds': times, 'freeze_sha256': file_hash(freeze_path)}
    save(target, {'cohorts': results, 'measurement_kind': 'historical_replay_not_independent_accuracy',
                  'new_paid_calls': 0, 'budget': SharedBudget.for_workspace(ROOT).receipt()})
    for name, result in results.items():
        print(name, {label: {'correctness': score['answer_correctness'], 'score': score['official_score'],
                            'citation_f1': score['citation_f1']} for label, score in result['scores'].items()},
              'regressions', result['regressions'])


if __name__ == '__main__':
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else 'serialization_replay')
