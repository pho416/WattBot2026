"""Compare an archived protocol's ``source_hashes`` (recorded on Windows) with this checkout.

Archived hashes were computed over Windows working copies, where Git (core.autocrlf=true) checks many text files
out with CRLF line endings; a Linux checkout has LF. Each recorded file is therefore classified as
  MATCH                 identical bytes
  MATCH_EOL_ONLY        identical after CRLF<->LF conversion (content unchanged; platform line endings only)
  CHANGED               content differs (expected only for files changed after the run, e.g. portability fixes)
  MISSING               not present in this checkout
Usage: python archive/repro/migration/check_source_hashes.py [protocol.json ...]   (exit 1 if any MISSING, or CHANGED
outside --allow-changed)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
DEFAULT = ['outputs/research/native20_eval/native20c_9a3eef17_3f534b73/protocol.json']
ANCHORS = ('wattbot', 'repro', 'configs', 'data', 'outputs', 'tests', 'Score.py')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def relative(recorded):
    parts = recorded.replace('\\', '/').split('/')
    for i, p in enumerate(parts):
        if p in ANCHORS and i > 0 and parts[i - 1] in ('WattBot2026', ROOT.name):
            return '/'.join(parts[i:])
    return None


def classify(path, expected):
    if not path.is_file():
        return 'MISSING'
    b = path.read_bytes()
    if sha(b) == expected:
        return 'MATCH'
    lf = b.replace(b'\r\n', b'\n')
    if sha(lf) == expected or sha(lf.replace(b'\n', b'\r\n')) == expected:
        return 'MATCH_EOL_ONLY'
    return 'CHANGED'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('protocols', nargs='*', default=DEFAULT)
    ap.add_argument('--allow-changed', default='src/wattbot/corpus/extraction_cache.py',
                    help='comma-separated files expected to differ (documented portability fixes)')
    a = ap.parse_args()
    allowed = set(filter(None, a.allow_changed.split(',')))
    bad = 0
    for proto in a.protocols:
        data = json.loads((ROOT / proto).read_text(encoding='utf-8-sig'))
        print(f'== {proto}')
        for recorded, expected in sorted(data.get('source_hashes', {}).items()):
            rel = relative(recorded)
            status = classify(ROOT / rel, expected) if rel else 'UNMAPPED'
            if status in ('MISSING', 'UNMAPPED') or (status == 'CHANGED' and rel not in allowed):
                bad += 1
            print(f'{status:15s} {rel or recorded}')
    print('RESULT', 'PASS' if not bad else f'FAIL ({bad})')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
