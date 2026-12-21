"""Check included byte identities and syntax, with explicit external hashing opt-in."""
import argparse
import ast
import hashlib
import json
from pathlib import Path


def digest(path):
    hasher = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external', action='store_true', help='Explicitly hash restored external assets, potentially large')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    manifest = json.loads((root / 'archive/repro/checkpoint_20261118/ARTIFACTS_MANIFEST.json').read_text())
    errors = []
    checked = 0
    for item in manifest['files']:
        path = root / item['path']
        if not path.is_file() or path.is_symlink():
            errors.append({'path': item['path'], 'issue': 'missing or symlink'})
            continue
        if digest(path) != item['sha256']:
            errors.append({'path': item['path'], 'issue': 'SHA-256 mismatch'})
        if path.suffix == '.json':
            json.loads(path.read_text())
        elif path.suffix == '.py':
            ast.parse(path.read_text(encoding='utf-8-sig'), filename=item['path'])
        checked += 1
    external = []
    if args.external:
        assets = json.loads((root / 'archive/repro/checkpoint_20261118/EXTERNAL_ASSETS.json').read_text())['assets']
        for item in assets:
            expected = item.get('sha256', 'UNVERIFIED')
            if expected == 'UNVERIFIED':
                expected = item.get('historically_recorded_sha256', 'UNVERIFIED')
            if expected == 'UNVERIFIED':
                continue
            path = root / item['restore_to']
            good = path.is_file() and digest(path) == expected
            external.append({'path': item['restore_to'], 'matched': good})
            if not good:
                errors.append({'path': item['restore_to'], 'issue': 'external source absent or hash mismatch'})
    print(json.dumps({'included_files_checked': checked, 'external_checks': external, 'errors': errors}, indent=2))
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
