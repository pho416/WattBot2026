"""Freeze a deterministic policy ablation on complete paid responses before scoring."""
from pathlib import Path
import json
from wattbot.common import file_hash
from wattbot.scientific_policy import preserve_categorical_scope
from wattbot.scientific_run import controls, evaluate, read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
source = root / 'outputs/research/backbone_duel_20261114/answer_contract/linux_full_prompt'
output = source / 'categorical_scope_guard'
output.mkdir(exist_ok=False)
(output / 'questions').mkdir()
protocol, questions, native, _ = controls(root, source)
frozen = read(source / 'prediction_freeze.json')
assert set(frozen['predictions']) == set(protocol['question_ids'])
assert all(file_hash(source / 'questions' / (question_id + '.json')) == sha
           for question_id, sha in frozen['predictions'].items())
changed = []
for question in questions:
    record = read(source / 'questions' / (question.id + '.json'))
    guarded = preserve_categorical_scope(record, native[question.id])
    if guarded != record:
        changed.append(question.id)
    save(output / 'questions' / (question.id + '.json'), guarded)
save(output / 'prediction_freeze.json', {'protocol_sha256': file_hash(source / 'protocol.json'),
    'predictions': {question.id: file_hash(output / 'questions' / (question.id + '.json')) for question in questions},
    'parent_prediction_freeze_sha256': file_hash(source / 'prediction_freeze.json'),
    'policy_source_sha256': file_hash(root / 'wattbot/scientific_policy.py'),
    'new_paid_calls': 0, 'measurement': 'Deterministic saved-response policy ablation; exposed data, not independent accuracy',
    'changed_ids': changed})
result = evaluate(root, source, output)
print(json.dumps({'metrics': {name: {key: value for key, value in scores.items() if key != 'per_question'}
      for name, scores in result['scores'].items()}, 'regressions': result['correctness_regressions'],
      'retention_gate': result['retention_correctness_gate'], 'changed_ids': changed}, indent=2))
