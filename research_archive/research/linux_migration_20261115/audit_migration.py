from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).resolve().parent


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def save(name, value):
    with (OUTPUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def git(*arguments):
    return subprocess.check_output(['git', '-C', str(ROOT), *arguments])


def protected(relative):
    return ('locked' in relative.lower() or 'frozen' in relative.lower()
            or relative.startswith('data/splits/')
            or (relative.startswith('data/raw/') and relative != 'data/raw/metadata.csv'))


def main():
    if (OUTPUT / 'preservation.json').exists():
        raise RuntimeError('Preservation checkpoint already exists; never overwrite it')
    os.umask(0o077)
    status = git('status', '--short', '--untracked-files=all')
    (OUTPUT / 'git_status.before.txt').write_bytes(status)
    patches = {'working_tree.patch': git('diff', '--binary'),
               'staged.patch': git('diff', '--cached', '--binary')}
    source_paths = [path for directory in ('wattbot', 'tests')
                    for path in (ROOT / directory).rglob('*')
                    if path.is_file() and '__pycache__' not in path.parts]
    source_paths.extend(ROOT / name for name in (
        '.gitignore', 'README.md', 'pyproject.toml', 'requirements.txt',
        'THIRD_PARTY_NOTICES.md', 'WATTBOT_CODEX_MISSION.md', 'Score.py'))
    source_paths = sorted(set(path for path in source_paths if path.is_file()))
    key = os.environ.get('OPENROUTER_API_KEY', '').encode()
    secret_pattern = re.compile(rb'sk-or-v1-[A-Za-z0-9]{32,}')
    for payload in [*patches.values(), *(path.read_bytes() for path in source_paths)]:
        if secret_pattern.search(payload) or (len(key) >= 16 and key in payload):
            raise RuntimeError('Secret detected; source snapshot needs explicit exclusion')
    for name, payload in patches.items():
        (OUTPUT / name).write_bytes(payload)
    archive_path = OUTPUT / 'source_before.zip'
    with zipfile.ZipFile(archive_path, 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in source_paths:
            archive.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Source snapshot CRC verification failed')
    rows, archives, incomplete = [], [], []
    for directory, directories, filenames in os.walk(ROOT):
        directories[:] = sorted(name for name in directories
            if name not in {'.git', '.agents', '.codex', '__pycache__', '.pytest_cache', '.venv'}
            and Path(directory, name) != OUTPUT)
        for filename in sorted(filenames):
            path = Path(directory, filename)
            relative = path.relative_to(ROOT).as_posix()
            if filename.startswith('.env') or path.is_symlink():
                continue
            stat = path.stat()
            row = {'path': relative, 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns}
            if protected(relative):
                row['sha256'] = None
                row['protected_content_not_read'] = True
            else:
                row['sha256'] = sha256(path)
                if path.suffix == '.zip':
                    try:
                        with zipfile.ZipFile(path) as archive:
                            failed = archive.testzip()
                            archives.append({'path': relative, 'members': len(archive.infolist()),
                                             'crc_ok': failed is None, 'failed_member': failed})
                    except Exception as error:
                        archives.append({'path': relative, 'error_type': type(error).__name__})
                if path.suffix in {'.part', '.partial', '.tmp', '.crdownload'}:
                    incomplete.append(relative)
            after = path.stat()
            row['stable_during_hash'] = (stat.st_size, stat.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
            rows.append(row)
    save('file_manifest.before.json', rows)
    save('archive_integrity.json', archives)
    pdfs = {path.stem: sha256(path) for path in sorted((ROOT / 'data/papers').glob('*.pdf'))}
    manifest = json.loads((ROOT / 'data/processed/parse_manifest.json').read_text())
    documents = {row['doc_id']: row for row in manifest['documents'] if row['status'] == 'ok'}
    checkpoints = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index/documents'
    receipts = {path.stem: json.loads(path.read_text()) for path in checkpoints.glob('*.json')}
    corpus = {'pdf_count': len(pdfs), 'parsed_count': len(documents), 'kohaku_checkpoint_count': len(receipts),
              'missing_pdfs': sorted(set(documents) - set(pdfs)),
              'missing_checkpoints': sorted(set(documents) - set(receipts)),
              'pdf_hash_mismatches': [doc_id for doc_id, digest in pdfs.items()
                  if doc_id not in documents or documents[doc_id]['source_sha256'] != digest],
              'checkpoint_hash_mismatches': [doc_id for doc_id, receipt in receipts.items()
                  if receipt['pdf_sha256'] != pdfs.get(doc_id)],
              'checkpoint_node_total': sum(receipt['nodes'] for receipt in receipts.values())}
    database = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index/native.db'
    wal = database.with_name(database.name + '-wal')
    if wal.exists() and wal.stat().st_size:
        corpus['sqlite_status'] = 'BLOCKED: nonempty WAL requires a consistent online backup'
    else:
        with sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1', uri=True) as connection:
            connection.execute('PRAGMA query_only=ON')
            corpus['sqlite_quick_check'] = [row[0] for row in connection.execute('PRAGMA quick_check')]
            corpus['sqlite_schema'] = [dict(name=name, sql=sql) for name, sql in
                connection.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")]
    save('corpus_integrity.json', corpus)
    latest_snapshot = ROOT / 'outputs/research/backbone_duel_20261114/answer_contract/source_snapshot.zip'
    comparison = []
    with zipfile.ZipFile(latest_snapshot) as archive:
        for name in archive.namelist():
            relative = name.replace('\\', '/')
            if not relative.startswith(('wattbot/', 'tests/')):
                continue
            path = ROOT / relative
            comparison.append({'path': relative, 'exists': path.is_file(),
                'matches_latest_transferred_snapshot': path.is_file()
                    and hashlib.sha256(archive.read(name)).hexdigest() == sha256(path)})
    save('latest_source_snapshot_comparison.json', comparison)
    save('preservation.json', {'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'workspace': str(ROOT), 'head': git('rev-parse', 'HEAD').decode().strip(),
        'branch': git('branch', '--show-current').decode().strip(),
        'git_status_entries': len(status.decode().splitlines()), 'source_snapshot_files': len(source_paths),
        'source_snapshot_sha256': sha256(archive_path), 'original_files_manifested': len(rows),
        'unstable_files': [row['path'] for row in rows if not row['stable_during_hash']],
        'incomplete_transfers': incomplete, 'archives_checked': len(archives),
        'archive_failures': [row for row in archives if not row.get('crc_ok')],
        'windows_live_parity': 'unverified; comparisons are against transferred snapshots only',
        'paid_api_calls': 0, 'indexes_rebuilt': 0, 'git_mutations': 0,
        'restore_policy': 'Review patches/source_before.zip against recorded HEAD in a separate recovery location; never reset the authoritative working tree.'})
    print(json.dumps({'preservation': str(OUTPUT / 'preservation.json'), 'corpus': corpus,
                      'snapshot_compared_files': len(comparison),
                      'snapshot_mismatches': [row['path'] for row in comparison
                          if not row['matches_latest_transferred_snapshot']]}))


if __name__ == '__main__':
    main()
