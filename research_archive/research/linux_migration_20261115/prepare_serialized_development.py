"""Fresh production confirmation of lossless serialization; no label inspection."""
import hashlib
from pathlib import Path
import zipfile
from wattbot.api_budget import SharedBudget
from wattbot.benchmark import eligible, selected_inputs
from wattbot.common import digest, file_hash
from wattbot.scientific_run import read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
prior = migration / 'production_development'
replay = read(prior / 'serialization_replay/evaluation.json')
assert replay['fresh_development_measurement'] is False and not replay['correctness_regressions']
policy = read(migration / 'production_selection.json')
policy['source_hashes'] = {path: file_hash(Path(path)) for path in policy['source_hashes']}
serializer = root / 'wattbot/answer_serialization.py'
policy['source_hashes'][str(serializer)] = file_hash(serializer)
policy['serialization_evaluation_path'] = str(prior / 'serialization_replay/evaluation.json')
policy['serialization_evaluation_sha256'] = file_hash(prior / 'serialization_replay/evaluation.json')
policy['serialization_review'] = 'Explicit native True/False is losslessly encoded 1/0. Matching parenthetical initialisms are omitted only when the expanded original source term meets the question noun-phrase limit. No new scientific judgment.'
policy_path = migration / 'production_selection_serialized.json'
assert not policy_path.exists()
save(policy_path, policy)
allowed, _, _ = eligible(root)
exposed = set()
for path in (root / 'outputs').rglob('inputs.json'):
    rows = read(path)
    if isinstance(rows, list):
        exposed.update(row['id'] for row in rows if isinstance(row, dict) and 'id' in row)
budget = SharedBudget.for_workspace(root)
exposed.update(entry['question_id'] for entry in budget._read()['entries'])
seed = 'wattbot-production-serialization-linux-20261115'
ids = sorted(allowed - exposed, key=lambda question_id: hashlib.sha256((seed + ':' + question_id).encode()).hexdigest())[:8]
assert len(ids) == 8
output = migration / 'production_serialized_development'
output.mkdir(exist_ok=False)
selection = {'schema': 1, 'seed': seed, 'question_ids': ids, 'size': len(ids),
    'selection': 'Eligible development hash order excluding all saved question-only input IDs and canonical paid-journal IDs; no labels or reference hints.',
    'split_sha256': file_hash(root / 'data/splits/retrieval_seed2026.json'),
    'lock_sha256': file_hash(root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
    'freshness_limit': 'Undocumented historical exposure cannot be certified.', 'locked_and_frozen_questions_excluded': True}
save(output / 'selection.json', selection)
rows = selected_inputs(root, ids)
save(output / 'inputs.json', rows)
save(output / 'input_receipt.json', {'selection_sha256': file_hash(output / 'selection.json'),
    'inputs_sha256': file_hash(output / 'inputs.json'), 'inputs_digest': digest(rows)})
protocol = read(prior / 'protocol.json')
protocol.update(question_ids=ids, policy=str(policy_path), native_tag='kohaku_serialized_native',
    scientific_tag='kohaku_serialized_scientific', measurement_kind='fresh_development', budget_before=budget.receipt())
save(output / 'protocol.json', protocol)
auth = read(prior / 'live_authorization_runtime.json')
auth['protocol_sha256'] = file_hash(output / 'protocol.json')
auth['permitted_candidates'] = [protocol['native_tag'], protocol['scientific_tag']]
source_paths = [Path(path) for path in auth['source_hashes'] if not str(path).startswith(str(prior))]
source_paths += list((root / 'wattbot').glob('*.py')) + list((root / 'tests').glob('*.py'))
source_paths += [Path(__file__).resolve(), policy_path, serializer, output / 'selection.json',
                 output / 'inputs.json', output / 'input_receipt.json']
auth['source_hashes'] = {str(path): file_hash(path) for path in source_paths}
auth['runtime_amendment'] = 'Same pinned native retrieval, model and source-bound head; explicit lossless task serialization. Eight different label-free frozen permitted development questions. PDF table adapter remains off until its separate ablation passes.'
authorization = output / 'live_authorization.json'
save(authorization, auth)
with zipfile.ZipFile(output / 'source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(set(source_paths)):
        archive.write(path, path.relative_to(root))
budget.authorize_fidelity(authorization, output / 'protocol.json')
budget.authorize_single_writer(migration / 'windows_single_writer_confirmation.json')
print('READY', len(ids), budget.receipt()['remaining_working_dollars'])
