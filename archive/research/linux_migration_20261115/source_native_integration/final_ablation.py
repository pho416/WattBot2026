"""Lossless entity serialization on the frozen scope recovery; zero new calls."""
import csv
from pathlib import Path

from wattbot.answer_serialization import serialize_answer
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.evaluation import grade_rows
from wattbot.scientific_run import read
from wattbot.storage import save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def run():
    source = OUTPUT / 'scope_ablation'
    questions = load_inputs(ROOT, source)
    frozen = read(source / 'prediction_freeze.json')
    output = OUTPUT / 'scope_serialization_replay'
    output.mkdir(exist_ok=False)
    before, after, hashes = {}, {}, {}
    for question in questions:
        path = source / 'questions' / (question.id + '.json')
        assert file_hash(path) == frozen['predictions'][question.id]
        before[question.id] = read(path)
        after[question.id] = serialize_answer(question, before[question.id])
        hashes[str(path)] = file_hash(path)
    save(output / 'prediction_freeze.json', {'source_hashes': hashes, 'predictions': after,
        'measurement_kind': 'exposed_scope_proof_entity_serialization_replay', 'new_paid_calls': 0})
    gold = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in after:
                gold.append({key: row[key] for key in ['id', 'answer_value', 'answer_unit', 'ref_id']})
    scores = {label: grade_rows(ROOT, gold, [record['submission'] for record in records.values()], records)
              for label, records in [('before', before), ('after', after)]}
    originals = {row['id']: row['value_correct'] for row in scores['before']['per_question']}
    regressions = [row['id'] for row in scores['after']['per_question'] if originals[row['id']] and not row['value_correct']]
    result = {'scores': scores, 'correctness_regressions': regressions,
        'retention_correctness_gate': not regressions and scores['after']['answer_correctness'] > scores['before']['answer_correctness'],
        'independent_accuracy_measurement': False, 'new_paid_calls': 0,
        'scope_recovery_genuinely_new_inference': read(source / 'evaluation.json')['new_physical_calls'],
        'measurement_kind': 'One new source-scope recovery proof, then offline lossless identifier serialization; other seven raw responses reused'}
    save(output / 'evaluation.json', result)
    fresh = read(OUTPUT / 'fresh_production/evaluation.json')
    rows = []
    for question in questions:
        row = {'id': question.id, 'final_value': after[question.id]['submission']['answer_value']}
        for label, score in [('native', fresh['scores']['native_control']), ('fresh_production', fresh['scores']['production']),
                             ('scope_raw', scores['before']), ('scope_serialized', scores['after'])]:
            outcome = next(outcome for outcome in score['per_question'] if outcome['id'] == question.id)
            row[label + '_correct'] = outcome['value_correct']
            row[label + '_citation_f1'] = outcome['citation_f1']
        rows.append(row)
    with (OUTPUT / 'per_question_results.csv').open('x', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print({label: (score['answer_correctness'], score['official_score'], score['citation_f1']) for label, score in scores.items()}, 'regressions', regressions)


if __name__ == '__main__':
    run()
