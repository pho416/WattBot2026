"""Offline parser ablation on frozen raw responses; no new model accuracy claim."""
import csv
from dataclasses import fields
from functools import partial
import json
from pathlib import Path

from wattbot.answer_serialization import serialize_answer
from wattbot.benchmark import load_inputs
from wattbot.common import file_hash
from wattbot.contracts import EvidencePacket, SourceSpan
from wattbot.evaluation import grade_rows
from wattbot.scientific import evaluate_proof, refine
from wattbot.scientific_policy import preserve_categorical_scope
from wattbot.scientific_run import read
from wattbot.source_selection import evaluate_source_bound
from wattbot.storage import save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


def packets(record):
    names = {field.name for field in fields(EvidencePacket)}
    result = []
    for item in record['evidence']:
        raw = {name: item[name] for name in names if name in item}
        raw['spans'] = [SourceSpan(**span) for span in raw['spans']]
        result.append(EvidencePacket(**raw))
    return result


def run():
    directory = OUTPUT / 'selection_ablation'
    frozen = read(directory / 'prediction_freeze.json')
    questions = load_inputs(ROOT, directory)
    candidates = {'plain_source_contract': {}, 'native_span_contract': {}}
    source_hashes = {}
    for question in questions:
        path = directory / 'questions' / (question.id + '.json')
        assert file_hash(path) == frozen['predictions'][question.id]
        source_hashes[str(path)] = file_hash(path)
        record = read(path)
        native = {'submission': record['native_control'],
            'status': 'abstain' if record['native_control']['answer_value'] == 'is_blank' else 'answer'}
        original = packets(record)
        for label, evaluator in [('plain_source_contract', evaluate_proof),
                                  ('native_span_contract', partial(evaluate_source_bound, ROOT))]:
            position = [0]
            def complete(*unused):
                attempt = record['proof_attempts'][position[0]]
                position[0] += 1
                return {'content': json.dumps(attempt['raw_proof']), 'response_id': attempt['response_id']}
            def verify(raw, question, ignored_packets):
                selected_ids = set(record['proof_attempts'][position[0] - 1]['evidence_ids'])
                return evaluator(raw, question, [packet for packet in original if packet.id in selected_ids])
            result = refine(question, native, original, complete,
                max_attempts=len(record['proof_attempts']), proof_evaluator=verify)
            candidates[label][question.id] = serialize_answer(question, preserve_categorical_scope(result, native))
    freeze_path = OUTPUT / 'span_replay_freeze.json'
    save(freeze_path, {'source_hashes': source_hashes, 'predictions': candidates,
                      'measurement_kind': 'raw_response_parser_replay', 'new_paid_calls': 0})
    gold = []
    with (ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in candidates['plain_source_contract']:
                gold.append({key: row[key] for key in ['id', 'answer_value', 'answer_unit', 'ref_id']})
    scores = {label: grade_rows(ROOT, gold, [record['submission'] for record in records.values()], records)
              for label, records in candidates.items()}
    before = {row['id']: row['value_correct'] for row in scores['plain_source_contract']['per_question']}
    regressions = [row['id'] for row in scores['native_span_contract']['per_question']
                   if before[row['id']] and not row['value_correct']]
    result = {'scores': scores, 'correctness_regressions': regressions, 'new_paid_calls': 0,
              'measurement_kind': 'raw_response_parser_replay_not_independent_accuracy',
              'retention_correctness_gate': not regressions and
              scores['native_span_contract']['answer_correctness'] > scores['plain_source_contract']['answer_correctness'],
              'freeze_sha256': file_hash(freeze_path)}
    save(OUTPUT / 'span_replay_evaluation.json', result)
    print({label: (score['answer_correctness'], score['official_score'], score['citation_f1']) for label, score in scores.items()}, 'regressions:', regressions)


if __name__ == '__main__':
    if (OUTPUT / 'span_replay_evaluation.json').exists():
        raise RuntimeError('Preserve completed ablation')
    run()
