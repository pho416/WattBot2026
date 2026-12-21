from __future__ import annotations

from datetime import datetime, timezone
import difflib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from wattbot.api_budget import SharedBudget, execution_environment
from wattbot.common import file_hash


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def command(*args):
    process = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    return {'exit_code': process.returncode, 'stdout': process.stdout, 'stderr': process.stderr}


def main():
    if (OUTPUT / 'final_integrity.json').exists():
        raise RuntimeError('Final preservation receipt exists; never overwrite it')
    os.umask(0o077)
    started = time.perf_counter()
    rows = json.loads((OUTPUT / 'file_manifest.before.json').read_text())
    changed, missing, protected_changes = [], [], []
    authenticated = 0
    for position, row in enumerate(rows):
        path = ROOT / row['path']
        if not path.is_file():
            missing.append(row['path'])
            continue
        if row.get('protected_content_not_read'):
            stat = path.stat()
            if (stat.st_size, stat.st_mtime_ns) != (row['bytes'], row['mtime_ns']):
                protected_changes.append(row['path'])
            continue
        current = file_hash(path)
        if current != row['sha256']:
            changed.append({'path': row['path'], 'before_sha256': row['sha256'],
                            'after_sha256': current})
        else:
            authenticated += 1
        if position % 2000 == 0:
            print(f'Preservation recheck: {position}/{len(rows)}', flush=True)
    expected_changes = {'wattbot/common.py', 'wattbot/api_budget.py', 'wattbot/kohaku_live.py',
                        'wattbot/generation.py', 'wattbot/paperqa_agent.py',
                        'wattbot/backbone_live.py', 'wattbot/dense.py', 'wattbot/neural_backend.py'}
    unexpected = [row for row in changed if row['path'] not in expected_changes]
    original_sources = {}
    with zipfile.ZipFile(OUTPUT / 'source_before.zip') as archive:
        original_sources = {name: archive.read(name) for name in archive.namelist()}
    source_paths = sorted({*(ROOT / name for name in original_sources),
                           ROOT / 'tests/test_migration.py'})
    implementation = []
    with zipfile.ZipFile(OUTPUT / 'source_after.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in source_paths:
            relative = path.relative_to(ROOT).as_posix()
            payload = path.read_bytes()
            if re.search(rb'sk-or-v1-[A-Za-z0-9]{32,}', payload):
                raise RuntimeError('Secret detected; refuse final source snapshot')
            archive.writestr(relative, payload)
            previous = original_sources.get(relative, b'')
            if previous != payload:
                implementation.extend(difflib.unified_diff(
                    previous.decode('utf-8').splitlines(keepends=True),
                    payload.decode('utf-8').splitlines(keepends=True),
                    fromfile='before/' + relative, tofile='after/' + relative))
    with (OUTPUT / 'implementation_delta.patch').open('x', encoding='utf-8', newline='') as stream:
        stream.writelines(implementation)
    with zipfile.ZipFile(OUTPUT / 'source_after.zip') as archive:
        assert archive.testzip() is None
    ledger = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    ledger_hash = file_hash(ledger)
    budget = SharedBudget.for_workspace(ROOT).receipt()
    assert file_hash(ledger) == ledger_hash
    environment = execution_environment()
    assert not environment['key_available'] and not environment['http_worker']['key_available']
    versions = {}
    for distribution in ('torch', 'transformers', 'sentence-transformers', 'tokenizers',
                         'faiss-cpu', 'kohakuvault', 'tantivy', 'paper-qa', 'paper-qa-pypdf',
                         'fhaviary', 'fhlmi', 'litellm', 'numpy', 'pymupdf4llm', 'pytest'):
        try:
            versions[distribution] = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            versions[distribution] = None
    upstream = {}
    for name in ('kohaku', 'paperqa'):
        reference = OUTPUT / 'upstream' / name
        upstream[name] = {'head': command('git', '-C', str(reference), 'rev-parse', 'HEAD'),
                          'tracked_diff': command('git', '-C', str(reference), 'diff', '--name-only')}
    freeze = command(str(ROOT / '.venv/bin/python'), '-m', 'pip', 'freeze')
    with (OUTPUT / 'runtime_freeze.txt').open('x', encoding='utf-8') as stream:
        stream.write(freeze['stdout'])
    save('final_environment.json', {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(), 'hostname': os.uname().nodename,
        'user': command('whoami')['stdout'].strip(), 'workspace': str(ROOT),
        'python': sys.version, 'versions': versions, 'execution_boundary': environment,
        'gpu_inventory': command('nvidia-smi', '--query-gpu=index,name,memory.total,memory.used,driver_version',
                                 '--format=csv,noheader'),
        'gpu_allocation_authorized': False, 'cuda_validation': 'CPU wheel only; no CUDA runtime test',
        'upstream': upstream, 'pip_check': command(str(ROOT / '.venv/bin/python'), '-m', 'pip', 'check'),
        'disk': command('df', '-h', str(ROOT)), 'budget': budget,
        'new_session_spending_dollars': '0', 'paid_api_calls_this_session': 0})
    save('final_integrity.json', {
        'initial_files': len(rows), 'unchanged_authenticated_files': authenticated,
        'changed_files': changed, 'unexpected_changes': unexpected,
        'missing_original_files': missing, 'protected_metadata_changes': protected_changes,
        'protected_contents_read': False, 'original_indexes_and_research_preserved': not unexpected and not missing,
        'scorer_sha256': file_hash(ROOT / 'Score.py'), 'canonical_budget_sha256': ledger_hash,
        'head': command('git', 'rev-parse', 'HEAD'), 'git_status': command('git', 'status', '--short'),
        'staged_diff': command('git', 'diff', '--cached', '--stat'),
        'whitespace_check': command('git', '-c', 'core.whitespace=cr-at-eol', 'diff', '--check'),
        'source_after_sha256': file_hash(OUTPUT / 'source_after.zip'),
        'source_after_files': len(source_paths), 'elapsed_seconds': time.perf_counter() - started,
        'paid_api_calls_this_session': 0, 'indexes_rebuilt': 0,
        'windows_live_parity': 'Unverified; server hashes checked against transferred checkpoints only'})
    print(json.dumps({'unexpected_changes': unexpected, 'missing_files': missing,
                      'protected_metadata_changes': protected_changes, 'budget': budget}), flush=True)
    if unexpected or missing or protected_changes:
        raise RuntimeError('Unexpected preservation difference requires investigation')


if __name__ == '__main__':
    main()
