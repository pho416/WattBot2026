"""Verify bundled MIT helpers or install exact copies into the required sibling layout."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true', help='Create missing sibling helper files, retaining existing files')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    helpers = json.loads((root / 'archive/repro/checkpoint_20261118/UPSTREAM_HELPERS.json').read_text())
    results = []
    for item in helpers:
        source = root / item['bundled_path']
        assert hashlib.sha256(source.read_bytes()).hexdigest() == item['sha256']
        target = root.parent / 'research_upstream' / item['name'] / item['file']
        if target.exists():
            assert hashlib.sha256(target.read_bytes()).hexdigest() == item['sha256'], 'Existing helper differs, preserved'
            state = 'EXISTING_MATCH'
        elif args.install:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                output.write(source.read_bytes())
            license_source = root / 'repro/third_party' / item['name'] / 'LICENSE'
            license_target = root.parent / 'research_upstream' / item['name'] / 'LICENSE'
            if not license_target.exists():
                with license_target.open('xb') as output:
                    output.write(license_source.read_bytes())
            state = 'INSTALLED_MISSING_FILE'
        else:
            state = 'RESTORATION_REQUIRED'
        results.append({'name': item['name'], 'state': state})
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
