"""Freeze deterministic serialization on the completed eight-case production run."""
import shutil
from pathlib import Path
from wattbot.answer_serialization import serialize_answer
from wattbot.common import file_hash
from wattbot.contracts import Question
from wattbot.production_run import evaluate
from wattbot.scientific_run import read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
source = migration / 'production_development'
output = source / 'serialization_replay'
output.mkdir(exist_ok=False)
(output / 'questions').mkdir()
for name in ('selection.json', 'inputs.json', 'input_receipt.json'):
    shutil.copyfile(source / name, output / name)
protocol = read(source / 'protocol.json')
protocol['measurement_kind'] = 'deterministic_saved_response_replay'
protocol['parent_prediction_freeze_sha256'] = file_hash(source / 'prediction_freeze.json')
save(output / 'protocol.json', protocol)
frozen = read(source / 'prediction_freeze.json')
changed = []
for row in read(source / 'inputs.json'):
    question = Question.from_dict(row)
    source_path = source / 'questions' / (question.id + '.json')
    assert file_hash(source_path) == frozen['predictions'][question.id]
    record = read(source_path)
    serialized = serialize_answer(question, record)
    if serialized != record:
        changed.append(question.id)
    serialized['protocol_sha256'] = file_hash(output / 'protocol.json')
    save(output / 'questions' / (question.id + '.json'), serialized)
save(output / 'prediction_freeze.json', {'protocol_sha256': file_hash(output / 'protocol.json'),
    'predictions': {question_id: file_hash(output / 'questions' / (question_id + '.json')) for question_id in protocol['question_ids']},
    'new_paid_calls': 0, 'changed_ids': changed, 'policy_source_sha256': file_hash(root / 'wattbot/answer_serialization.py')})
result = evaluate(root, output)
print('REPLAY', result['scores']['production']['answer_correctness'], 'regressions', result['correctness_regressions'], 'changed', changed)
