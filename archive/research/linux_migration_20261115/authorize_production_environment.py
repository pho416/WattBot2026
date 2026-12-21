"""Narrow source receipt amendment after a zero-paid-call local cache failure."""
from pathlib import Path
import zipfile
from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.scientific_run import read
from wattbot.storage import save

root = Path(__file__).resolve().parents[3]
migration = Path(__file__).resolve().parent
output = migration / 'production_development'
budget = SharedBudget.for_workspace(root)
assert not [entry for entry in budget._read()['entries'] if entry['candidate'].startswith('kohaku_production_')]
original = output / 'live_authorization.json'
authorization = read(original)
tests = migration / 'pytest_production_native_environment.log'
assert '7 passed' in tests.read_text() and 'failed' not in tests.read_text()
authorization['supersedes_sha256'] = file_hash(original)
authorization['runtime_amendment'] = 'Explicit existing HF_HOME/HF_HUB_CACHE/HF_MODULES_CACHE and CPU/offline environment. No question, native algorithm, model weights, prompt, source evidence or index changes. Original startup failed before all paid calls.'
authorization['source_hashes'] = {path: file_hash(Path(path)) for path in authorization['source_hashes']}
for path in [root / 'tests/test_production_environment.py', tests, Path(__file__).resolve()]:
    authorization['source_hashes'][str(path)] = file_hash(path)
target = output / 'live_authorization_runtime.json'
assert not target.exists()
save(target, authorization)
index_path = root / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
save(output / 'index_before_production.json', {'path': str(index_path), 'sha256': file_hash(index_path),
    'bytes': index_path.stat().st_size, 'rebuild': False})
with zipfile.ZipFile(output / 'source_snapshot_runtime.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
    for path in (root / 'wattbot').glob('*.py'):
        archive.write(path, path.relative_to(root))
    for path in (root / 'tests').glob('*.py'):
        archive.write(path, path.relative_to(root))
budget.authorize_fidelity(target, output / 'protocol.json')
budget.authorize_single_writer(migration / 'windows_single_writer_confirmation.json')
print('RUNTIME_AUTHORIZED', budget.receipt()['remaining_working_dollars'])
