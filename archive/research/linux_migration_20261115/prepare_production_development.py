"""Source-reviewed selection and label-free fresh development freeze; no inference."""
from dataclasses import asdict
from decimal import Decimal
import hashlib
from pathlib import Path
import zipfile

from wattbot.api_budget import SharedBudget
from wattbot.backbone_protocol import KOHAKU_COMMIT, reference_pin
from wattbot.benchmark import eligible, selected_inputs
from wattbot.common import digest, file_hash
from wattbot.corpus import Corpus
from wattbot.scientific_run import read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
comparison = root / 'outputs/research/backbone_duel_20261114/answer_contract/linux_full_prompt'
derived = comparison / 'categorical_scope_guard'
evaluation_path = derived / 'evaluation.json'
evaluation = read(evaluation_path)
assert evaluation['retention_correctness_gate'] is True and not evaluation['correctness_regressions']
corpus = Corpus.load(root)
checked = 0
for question_id, sha in read(derived / 'prediction_freeze.json')['predictions'].items():
    path = derived / 'questions' / (question_id + '.json')
    assert file_hash(path) == sha
    record = read(path)
    packets = {packet['id']: packet for packet in record['evidence']}
    for fact in record.get('facts', []):
        packet = packets[fact['evidence_id']]
        assert packet['text'][fact['source_start']:fact['source_end']] == fact['original_quote']
        assert fact['source_sha256'] == corpus.documents[fact['doc_id']]['source_sha256']
        checked += 1
review_path = migration / 'scientific_head_source_review.json'
save(review_path, {'reviewed_changed_ids': ['q083', 'q215', 'q301', 'q432', 'q154'],
    'source_spans_checked': checked, 'source_review_passed': True,
    'findings': {'q083': 'GPT-3 1287 MWh divided by full-run 103593 kWh; dimensions and scalar serialization preserved.',
        'q215': 'Original Asia-Pacific 1.65 and global 0.5 L/kWh preserved, serialized as a pair.',
        'q301': 'GPU manufacturing/embodied impacts supported by corroborating lifetime-amortization evidence, not absence alone.',
        'q432': 'Original diabetes-task passage explicitly names GPT-4 and Claude-3.5.',
        'q154': 'Broader idle-and-active phrase rejected; source-supported native minimal term preserved by general categorical guard.'},
    'limitations': 'Exposed source review, not independent accuracy. Semantic scope still model assessed; native fallback remains unverified. Figures are text/captions, not pixel-derived numbers.'})
policy_path = migration / 'production_selection.json'
save(policy_path, {'primary_backbone': 'kohaku_source_native', 'answer_head': 'source_bound_scientific',
    'provisional': True, 'retention_correctness_gate': True, 'source_review_passed': True,
    'evaluation_path': str(evaluation_path), 'evaluation_sha256': file_hash(evaluation_path),
    'source_review_path': str(review_path), 'source_review_sha256': file_hash(review_path),
    'source_hashes': {str(root / path): file_hash(root / path) for path in
        ['wattbot/scientific.py', 'wattbot/scientific_policy.py', 'wattbot/numeric.py', 'wattbot/kohaku_production.py']},
    'justification': '18-question confirmation ties native candidates; lower cost/latency favors Kohaku provisionally. Paid full-prompt 26-case head improves 14 to 17 but regresses one; deterministic scope guard restores that case (18/26, no regressions), pending fresh production measurement.',
    'target_90_percent_achieved': False})
allowed, _, _ = eligible(root)
exposed = set()
exposure_receipts = {}
for path in (root / 'outputs').rglob('inputs.json'):
    try:
        rows = read(path)
        if isinstance(rows, list):
            exposed.update(row['id'] for row in rows if isinstance(row, dict) and 'id' in row)
            exposure_receipts[str(path.relative_to(root))] = file_hash(path)
    except (ValueError, OSError):
        pass
budget = SharedBudget.for_workspace(root)
ledger = budget._read()
exposed.update(entry['question_id'] for entry in ledger['entries'])
seed = 'wattbot-production-linux-20261115'
ids = sorted(allowed - exposed, key=lambda question_id: hashlib.sha256((seed + ':' + question_id).encode()).hexdigest())[:8]
assert len(ids) == 8
output = migration / 'production_development'
output.mkdir(exist_ok=False)
selection = {'schema': 1, 'seed': seed, 'question_ids': ids, 'size': len(ids),
    'selection': 'Hash order of eligible development IDs excluding all saved question-only input IDs and canonical paid-journal IDs; no labels or gold hints.',
    'split_sha256': file_hash(root / 'data/splits/retrieval_seed2026.json'),
    'lock_sha256': file_hash(root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json'),
    'exposure_receipts': exposure_receipts, 'freshness_limit': 'Undocumented historical exposure cannot be certified.',
    'locked_and_frozen_questions_excluded': True}
save(output / 'selection.json', selection)
inputs = selected_inputs(root, ids)
save(output / 'inputs.json', inputs)
save(output / 'input_receipt.json', {'selection_sha256': file_hash(output / 'selection.json'),
    'inputs_sha256': file_hash(output / 'inputs.json'), 'inputs_digest': digest(inputs)})
limits = read(comparison / 'protocol.json')['limits']
reference = migration / 'upstream/kohaku'
assert reference_pin(reference, KOHAKU_COMMIT)
index = root / 'outputs/research/backbone_duel_20261114/kohaku_index'
assert (index / 'native.db').is_file()
maximum = ((Decimal(limits['max_request_bytes'] + 8192) * Decimal(limits['input_per_million']) +
    Decimal(limits['max_output_tokens']) * Decimal(limits['output_per_million'])) / 1000000)
assert maximum * 4 * len(ids) < Decimal(budget.receipt()['remaining_working_dollars'])
protocol = {'question_ids': ids, 'limits': limits, 'reference': str(reference), 'upstream_commit': KOHAKU_COMMIT,
    'index': str(index), 'policy': str(policy_path), 'native_tag': 'kohaku_production_native',
    'scientific_tag': 'kohaku_production_scientific', 'maximum_physical_calls_per_question': 4,
    'maximum_physical_calls': 4 * len(ids), 'worst_full_quota_dollars': str(maximum * 4 * len(ids)),
    'table_adapter': False, 'targeted_recovery': False,
    'native_semantics': 'Unmodified upstream planner -> Jina -> native frequency ranking/parent expansion -> native synthesis; bounded proof head and scoped native fallback after synthesis.',
    'scorer_sha256': file_hash(root / 'Score.py'), 'budget_before': budget.receipt()}
save(output / 'protocol.json', protocol)
provider_path = comparison / 'provider_contract.json'
tests = migration / 'pytest_production_selected.log'
assert 'passed' in tests.read_text() and 'failed' not in tests.read_text()
source_paths = list((root / 'wattbot').glob('*.py')) + list((root / 'tests').glob('*.py'))
source_paths += list((reference / 'src/kohakurag').rglob('*.py'))
source_paths += [reference / 'scripts/wattbot_answer.py', Path(__file__).resolve(), policy_path, review_path,
    evaluation_path, provider_path, tests, root / 'Score.py', output / 'selection.json', output / 'inputs.json',
    output / 'input_receipt.json', root / 'data/splits/retrieval_seed2026.json',
    root / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json']
provider_auth = read(comparison / 'live_authorization.json')
source_paths += [Path(path) for path in provider_auth['source_hashes'] if 'evaluation_provider_' in path]
authorization = output / 'live_authorization.json'
save(authorization, {'policy': 'current-backbone-comparison', 'comparison_ready': True,
    'adapter_checks_passed': True, 'blocking_issues': [],
    'authorization': 'User instruction 2026-11-14: compare current candidates with disclosed figure/equation limitations',
    'latest_user_scope': 'Steps 7-8 implementation and permitted official-scored production development evaluation; Linux-only single writer.',
    'permitted_candidates': [protocol['native_tag'], protocol['scientific_tag']],
    'protocol_sha256': file_hash(output / 'protocol.json'),
    'source_hashes': {str(path): file_hash(path) for path in source_paths},
    'provider_receipt': str(provider_path), 'provider_receipt_sha256': file_hash(provider_path),
    'fidelity_limitations': ['No chart pixel numerical reading', 'No general equation structure extraction',
        'Model-assessed semantic scope; native fallback not a checked scientific proof']})
with zipfile.ZipFile(output / 'source_snapshot.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
    for path in source_paths:
        archive.write(path, path.relative_to(root))
budget.authorize_fidelity(authorization, output / 'protocol.json')
budget.authorize_single_writer(migration / 'windows_single_writer_confirmation.json')
print('READY', len(ids), 'fresh development inputs; worst quota', protocol['worst_full_quota_dollars'])
