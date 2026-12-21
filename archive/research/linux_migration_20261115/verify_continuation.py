"""Verify transferred references and frozen checkpoints without paid inference."""
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash
from wattbot.contracts import SubmissionAnswer


def run():
    output = Path(__file__).parent
    receipt = output / 'continuation_verification.json'
    snapshot = output / 'source_before_step7.zip'
    if receipt.exists() or snapshot.exists():
        raise RuntimeError('Refusing to replace an existing verification/snapshot')
    status = subprocess.check_output(['git', 'status', '--short'], cwd=ROOT, text=True)
    with zipfile.ZipFile(snapshot, 'x', zipfile.ZIP_DEFLATED) as archive:
        for directory in ('wattbot', 'tests'):
            for path in sorted((ROOT / directory).rglob('*')):
                if path.is_file() and '__pycache__' not in path.parts:
                    archive.write(path, path.relative_to(ROOT))
        for name in ('README.md', 'pyproject.toml', 'requirements.txt', 'THIRD_PARTY_NOTICES.md'):
            path = ROOT / name
            if path.exists():
                archive.write(path, name)
    manifest = json.loads((ROOT.parent / 'wattbot_ref_repos_manifest.json').read_text(encoding='utf-8-sig'))
    reference_root = ROOT.parent / 'ref_repos'
    references = []
    pinned = {'KohakuRAG': 'kohaku', 'paper-qa': 'paperqa'}
    for record in manifest:
        directory = reference_root / record['name']
        files = sorted(path for path in directory.rglob('*') if path.is_file() and '.git' not in path.parts)
        result = {'name': record['name'], 'recorded_commit': record['head'],
                  'exists': directory.is_dir(), 'actual_files': len(files),
                  'manifest_files': record['file_count'], 'git_history_present': (directory / '.git').exists(),
                  'provenance_is_not_cryptographic_proof': True}
        if record['name'] in pinned:
            checkout = output / 'upstream' / pinned[record['name']]
            head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=checkout, text=True).strip()
            if head != record['head']:
                raise RuntimeError('Pinned reference commit mismatch')
            packed = subprocess.check_output(['git', 'archive', 'HEAD'], cwd=checkout)
            exact, newline_only, mismatches, missing = [], [], [], []
            with tarfile.open(fileobj=BytesIO(packed)) as archive:
                for member in archive:
                    if not member.isfile():
                        continue
                    path = directory / member.name
                    if not path.is_file():
                        missing.append(member.name)
                        continue
                    original = archive.extractfile(member).read()
                    transferred = path.read_bytes()
                    if original == transferred:
                        exact.append(member.name)
                    elif original.replace(b'\r\n', b'\n') == transferred.replace(b'\r\n', b'\n'):
                        newline_only.append(member.name)
                    else:
                        mismatches.append(member.name)
            result['pinned_content_comparison'] = {'exact': len(exact), 'newline_only': newline_only,
                                                   'mismatches': mismatches, 'missing': missing}
        references.append(result)
    duel = ROOT / 'outputs/research/backbone_duel_20261114'
    checkpoints = []
    for directory in (duel, duel / 'confirmation'):
        freeze = json.loads((directory / 'prediction_freeze.json').read_text())
        counts = {}
        for candidate, predictions in freeze['predictions'].items():
            counts[candidate] = len(predictions)
            for name, expected in predictions.items():
                path = directory / name.replace('\\', '/')
                if file_hash(path) != expected:
                    raise RuntimeError(f'Frozen prediction changed: {path}')
                record = json.loads(path.read_text())
                SubmissionAnswer(**record['submission'])
                if record.get('mock_inference') is not False:
                    raise RuntimeError('Expected a real saved prediction')
        checkpoints.append({'directory': str(directory.relative_to(ROOT)), 'counts': counts,
                            'all_predictions_authenticated': True,
                            'score_sha256': file_hash(directory / 'paired_evaluation.json')})
    ledger = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    before_hash = file_hash(ledger)
    budget = SharedBudget.for_workspace(ROOT).receipt()
    if file_hash(ledger) != before_hash:
        raise RuntimeError('Budget verification changed the ledger')
    result = {'checked_at': datetime.now(timezone.utc).isoformat(), 'git_status_before_step7': status,
              'snapshot_sha256': file_hash(snapshot), 'references': references,
              'checkpoints': checkpoints, 'budget': budget, 'ledger_sha256': before_hash,
              'api_key_available_in_parent': bool(__import__('os').environ.get('OPENROUTER_API_KEY')),
              'new_paid_calls': 0, 'windows_worker_state': 'unverified; paid work blocked',
              'gpu_allocation': 'unverified; CPU only'}
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    run()
