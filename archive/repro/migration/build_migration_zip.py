"""Build the single-file GPU154 migration archive (Windows side; copy-free: originals are streamed into the ZIP).

    python archive/repro/migration/build_migration_zip.py plan
    python archive/repro/migration/build_migration_zip.py build --report <MIGRATION_REPORT.md>
    python archive/repro/migration/build_migration_zip.py verify

Archive layout (top directory WattBot2026_GPU154_Update/):
    repo_overlay/<repository-relative paths>   non-Git runtime assets + research artifacts (never Git-tracked files)
    external_assets/                           extraction cache + rejected-model revision pins (installed outside repo)
    migration_manifest.json  SHA256SUMS.txt  install.sh  validate.sh  MIGRATION_REPORT.md
install.sh / validate.sh are rendered from repro/migration/gpu154/*.in with the current HEAD as the expected commit.
ZIP64 is enabled. Only reads originals; never modifies or deletes them.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import zipfile

R = 'outputs/research'
STRONG = f'{R}/strong_native_kohaku/run_20261120T100507Z_a96987b5de'
V13 = f'{R}/stage8d_hybrid_evidence/offline_run_20261121_v13'

# Never packaged (anywhere): bulky per-build traces, index working copies, scratch, bytecode, secrets.
EXCLUDE_DIRS = {'context_assembly', 'actual_context_assembly', 'runtime_index_copy', '__pycache__', '.pytest_cache'}
EXCLUDE_DIR_GLOBS = ('.pytest_tmp*', 'index-working-copy-*', 'stage9-bdbf-index-*', '.step5-local-env', '.venv*')
EXCLUDE_FILE_GLOBS = ('*.pyc', '*.db-shm', '*.db-wal', '*.tmp', '.tmp-*', '*.pre_resume.backup.db', '.env', '.env.*',
                      '*.pem', '*.key', 'credential*', 'credentials*', '.netrc', 'hf_token', 'token', '*.token',
                      'id_rsa*', 'id_ed25519*', '.env.openrouter')
CANONICAL_DB = f'{R}/backbone_duel_20261114/kohaku_index/native.db'

# (group, category, required, repo-relative path, purpose, extra excludes)
SPEC = [
    # ---- group 1: required non-Git runtime assets (BD_C2 / BD_C2_V / BD_C2_F / BD_C2_F_V builds, frozen replay)
    ('1_required_runtime', 'required_runtime', True, 'data/papers',
     'Scientific PDF corpus (source-authenticated spans, tables, vector figures; sha256-checked against parsed records)', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/processed/parsed_documents.jsonl',
     'Parsed corpus records (Corpus.load, C2 authenticated corpus, extraction-cache identity)', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/processed/parse_manifest.json', 'Parse provenance manifest', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/processed/statistics.json', 'Parse statistics (provenance)', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/raw', 'Question datasets (train_QA.csv, test_Q.csv) and metadata.csv', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/splits', 'Frozen development splits', ()),
    ('1_required_runtime', 'required_runtime', True, 'data/phase2/models/hf_native',
     'HF pointer cache; configure_native_environment() requires hub/ and modules/ to exist (no download)', ()),
    ('1_required_runtime', 'required_runtime', True, 'indexes/bm25', 'Chunk/document mapping read by Corpus.load', ()),
    ('1_required_runtime', 'required_runtime', True, f'{R}/backbone_duel_20261114/kohaku_index',
     'Canonical Kohaku KVault dense index (native.db, sha 3ce039bb) + manifest and integrity receipts', ('*.backup.db',)),
    ('1_required_runtime', 'required_runtime', True, f'{V13}/authenticated_kohaku_nodes_fts5.sqlite',
     'Authenticated FTS5 lexical sidecar (BM25 for BD_C2; BM25+BM25L fusion F1)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{V13}/BM25_SIDECAR_MANIFEST.json', 'Pinned FTS5 sidecar manifest', ()),
    ('1_required_runtime', 'required_runtime', True, f'{V13}/RUN_RECEIPT.json', 'Pinned sidecar receipt (bm25_sidecar_sha256)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{R}/stage8d_hybrid_evidence/offline_run_20261121_v19/RUN_RECEIPT.json',
     'Stage 8D v19 identity receipt (_verified_source_inputs)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{R}/stage8f_structure_aware/offline_run_20261121_v7/RUN_RECEIPT.json',
     'Stage 8F identity receipt (_verified_source_inputs)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{R}/stage8f_validation_closure/FROZEN_COHORT_SPLIT.json',
     'Stage 8F frozen cohort split (_verified_source_inputs)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{R}/linux_migration_20261115/upstream/kohaku',
     'Pinned KohakuRAG source (commit f3d27c8d; nested .git REQUIRED by reference_pin git rev-parse)', ()),
    ('1_required_runtime', 'required_runtime', True, f'{STRONG}/runtime3_cache',
     'Hash-verified Jina embeddings v3 materialization (weights + offline module cache) used by the dense index', ()),
    ('1_required_runtime', 'required_runtime', True, f'{STRONG}/deliverables',
     'Jina materialization provenance (DYNAMIC_MODULE_PROVENANCE.json) verified before embedding', ()),
    # ---- group 2: research / reproducibility artifacts (frozen requests, results, benchmarks, receipts)
    ('2_research_artifacts', 'research_artifact', True, f'{R}/native20_eval/native20c_9a3eef17_3f534b73',
     'native20 evaluation (selected BD_C2_V): frozen manifest, planner, request bodies, predictions, scores, decision', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/native20_eval/native20_594263ff_754f7500',
     'First native20 attempt (superseded by native20c; referenced by its budget allocation)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage13_table_raster_research/stage13_20261124',
     'Stage 13: lexical fusion + integrated ablations, cache verification, frozen raster benchmarks (18 + 58 images), '
     'DePlot/SmolVLM/classical outputs, NATIVE20 manifest', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/native_a_vs_bd_c2_failure_eval',
     'Historical A vs BD_C2 native evaluation (frozen 17-cohort requests; PREV run for native20 reuse)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage12_evidence_recovery',
     'Stage 12 evidence/vector-figure recovery artifacts', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage10b1_vector_generalization', 'Stage 10B1 vector figures', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage10b2_geometry_repairs', 'Stage 10B2 geometry repairs', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage10b_figure_geometry_audit', 'Stage 10B figure audit', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage10a_mechanism_selection',
     'Stage 10A C2 mechanism selection (index copies excluded)', ('native.db',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage11a_bd_c2_native', 'Stage 11A BD_C2 frozen replay', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage9_answer_contract_repair',
     'Stage 9 answer contract (FROZEN_CHALLENGER.json, prep.STAGE9_MANIFEST)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage9_native_ab',
     'Stage 9 native A/B (answer-contract promotion manifest 28988d29 referenced by candidate.json)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage9_b_bd_bf_native/stage9_b_bd_bf_6c73eac10516',
     'Stage 9 parent cohort (prep.PARENT_RUN)', ('native.db',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f',
     'Stage 9 B/BD/BF planner source (PLAN_SOURCES)', ('native.db',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/failure_candidate_comparison',
     'Failure candidate comparison (pinned FCC INPUT_ITEMS / CANDIDATE_REQUESTS)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/full_development_evaluation/paid_runs/option_c_6e7b8f003a29',
     'Option C campaign (PLAN_SOURCES planner freeze)', ('native.db',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/native_ab_a_vs_d/run_20261121T202047Z_final_b78a5c5b',
     'Stage 8D A vs D_P native run (PLAN_SOURCES; PREVIOUS_AD)', ()),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/native_multiarm_fresh_cohort/run_20261121T211524Z_multiarm_9539c7dc',
     'Stage 8F multiarm native run (PLAN_SOURCES)', ()),
    ('2_research_artifacts', 'research_artifact', True, V13,
     'Stage 8D v13 receipts/results (sidecar itself is in group 1)', ('retrieval_trace.jsonl', 'authenticated_kohaku_nodes_fts5.sqlite',
                                                                       'BM25_SIDECAR_MANIFEST.json', 'RUN_RECEIPT.json')),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage8d_hybrid_evidence/offline_run_20261121_v19',
     'Stage 8D v19 evidence artifacts', ('RUN_RECEIPT.json',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage8f_structure_aware/offline_run_20261121_v7',
     'Stage 8F structure-aware artifacts', ('RUN_RECEIPT.json',)),
    ('2_research_artifacts', 'research_artifact', True, f'{R}/stage8f_validation_closure',
     'Stage 8F validation closure', ('FROZEN_COHORT_SPLIT.json',)),
    # ---- group 3: canonical API budget ledger (needed only before any future PAID run; merge with care)
    ('3_budget_ledger', 'research_artifact', False, f'{R}/backbone_api_budget',
     'Canonical global API budget ledger + allocations (SharedBudget.for_workspace); needed before paid runs only', ()),
]

EXTERNAL = [
    # (source abs path, package-relative dest, category, required, purpose, remote destination hint)
    ('E:/GPU154_Export/stage13_extraction_cache', 'external_assets/stage13_extraction_cache', 'optional_cache', False,
     'Verified persistent PyMuPDF extraction cache (content-keyed; hits only with PyMuPDF VersionBind 2.1)',
     '<repo parent>/wattbot_external/stage13_extraction_cache (install.sh; WATTBOT_EXTRACTION_CACHE)'),
    ('E:/GPU154_Export/stage13_model_cache/DEPLOT_PIN.json', 'external_assets/stage13_model_cache/DEPLOT_PIN.json',
     'research_artifact', False, 'DePlot revision pin (weights intentionally excluded; rejected mechanism)',
     '<repo parent>/wattbot_external/stage13_model_cache (install.sh; WATTBOT_STAGE13_MODEL_CACHE)'),
    ('E:/GPU154_Export/stage13_model_cache/SMOLVLM_PIN.json', 'external_assets/stage13_model_cache/SMOLVLM_PIN.json',
     'research_artifact', False, 'SmolVLM-500M revision pin (weights intentionally excluded; rejected mechanism)',
     '<repo parent>/wattbot_external/stage13_model_cache (install.sh; WATTBOT_STAGE13_MODEL_CACHE)'),
    ('E:/GPU154_Export/stage13_model_cache/download.log', 'external_assets/stage13_model_cache/download.log',
     'research_artifact', False, 'DePlot download log (provenance)', '<repo parent>/wattbot_external/stage13_model_cache'),
    ('E:/GPU154_Export/stage13_model_cache/smolvlm_download.log', 'external_assets/stage13_model_cache/smolvlm_download.log',
     'research_artifact', False, 'SmolVLM download log (provenance)', '<repo parent>/wattbot_external/stage13_model_cache'),
]


def excluded_dir(name):
    return name in EXCLUDE_DIRS or any(fnmatch.fnmatch(name, g) for g in EXCLUDE_DIR_GLOBS)


def file_excluded(rel, name, extra):
    if any(fnmatch.fnmatch(name, g) for g in EXCLUDE_FILE_GLOBS + tuple(extra)):
        return True
    return name == 'native.db' and rel != CANONICAL_DB  # duplicate index working copies


def walk(src):
    if src.is_file():
        yield src
        return
    for d, dirs, files in os.walk(src):
        dirs[:] = sorted(x for x in dirs if not excluded_dir(x))
        for f in sorted(files):
            yield Path(d) / f


def select(repo):
    """-> (list of (source Path, manifest entry without sha256), missing sources, excluded count)."""
    out, seen, missing, excluded = [], set(), [], 0
    for group, category, required, rel, purpose, extra in SPEC:
        src = repo / rel
        if not src.exists():
            missing.append(rel)
            continue
        for f in walk(src):
            frel = f.relative_to(repo).as_posix()
            if file_excluded(frel, f.name, extra):
                excluded += 1
                continue
            if frel in seen:
                continue
            seen.add(frel)
            out.append((f, {'source_path': str(f), 'package_path': f'repo_overlay/{frel}', 'remote_relative_path': frel,
                            'group': group, 'category': category, 'required': required, 'size': f.stat().st_size,
                            'purpose': purpose}))
    for src_s, dest, category, required, purpose, hint in EXTERNAL:
        src = Path(src_s)
        if not src.exists():
            missing.append(str(src))
            continue
        for f in walk(src):
            if file_excluded('', f.name, ()) or f.name.startswith('.tmp-'):
                excluded += 1
                continue
            sub = f.relative_to(src).as_posix() if src.is_dir() else ''
            out.append((f, {'source_path': str(f), 'package_path': f'{dest}/{sub}' if sub else dest,
                            'remote_relative_path': None, 'group': 'external_assets', 'category': category,
                            'required': required, 'size': f.stat().st_size, 'purpose': purpose + f' | install: {hint}'}))
    return out, missing, excluded


def empty_dirs(repo):
    """Empty directories inside the selected trees. They carry meaning (e.g. a nested ``.git/refs`` without which
    git no longer recognises the Kohaku reference checkout), so they are archived and recreated by install.sh."""
    out = []
    for group, category, required, rel, purpose, extra in SPEC:
        src = repo / rel
        if not src.is_dir():
            continue
        for d, dirs, files in os.walk(src):
            dirs[:] = sorted(x for x in dirs if not excluded_dir(x))
            if not os.listdir(d):
                out.append({'package_path': f'repo_overlay/{Path(d).relative_to(repo).as_posix()}',
                            'remote_relative_path': Path(d).relative_to(repo).as_posix(), 'group': group,
                            'required': required})
    for src_s, dest, *_ in EXTERNAL:
        src = Path(src_s)
        if src.is_dir():
            for d, dirs, files in os.walk(src):
                if not os.listdir(d):
                    out.append({'package_path': f'{dest}/{Path(d).relative_to(src).as_posix()}',
                                'remote_relative_path': None, 'group': 'external_assets', 'required': False})
    return out


STORED = ('.gz', '.png', '.jpg', '.jpeg', '.zip', '.safetensors', '.pkl')
TOP = 'WattBot2026_GPU154_Update'


def zinfo(name, mode=0o644, compress=True):
    zi = zipfile.ZipInfo(f'{TOP}/{name}', date_time=time.localtime()[:6])
    zi.compress_type = zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
    zi.create_system = 3  # unix, so unzip applies the permission bits
    zi.external_attr = (0o100000 | mode) << 16
    return zi


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def build(repo, out_zip, report_md, commit):
    items, missing, excluded = select(repo)
    if missing:
        raise SystemExit(f'missing sources: {missing}')
    tmp = Path(str(out_zip) + '.partial')
    entries, sums = [], []
    t0 = time.time()
    with zipfile.ZipFile(tmp, 'w', allowZip64=True, compresslevel=6) as z:
        for i, (src, e) in enumerate(items, 1):
            h = hashlib.sha256()
            zi = zinfo(e['package_path'], compress=not src.name.lower().endswith(STORED))
            with src.open('rb') as f, z.open(zi, 'w', force_zip64=e['size'] > 2 ** 31) as w:
                for b in iter(lambda: f.read(1 << 20), b''):
                    h.update(b)
                    w.write(b)
            e['sha256'] = h.hexdigest()
            entries.append(e)
            sums.append((e['sha256'], e['package_path']))
            if i % 2000 == 0:
                print(f'  {i}/{len(items)} files, {time.time() - t0:.0f}s', flush=True)
        dirs = empty_dirs(repo)
        for d in dirs:
            zi = zipfile.ZipInfo(f"{TOP}/{d['package_path']}/", date_time=time.localtime()[:6])
            zi.create_system = 3
            zi.external_attr = (0o040755 << 16) | 0x10  # unix directory + MS-DOS directory flag
            z.writestr(zi, b'')
        here = Path(__file__).resolve().parent / 'gpu154'
        controls = {}
        for name in ('install.sh', 'validate.sh'):
            text = (here / f'{name}.in').read_text(encoding='utf-8').replace('@EXPECTED_COMMIT@', commit)
            controls[name] = (text.replace('\r\n', '\n').encode('utf-8'), 0o755)
        report = Path(report_md).read_text(encoding='utf-8').replace('@EXPECTED_COMMIT@', commit)
        controls['MIGRATION_REPORT.md'] = (report.replace('\r\n', '\n').encode('utf-8'), 0o644)
        for name, (data, mode) in controls.items():
            entries.append({'source_path': None, 'package_path': name, 'remote_relative_path': None,
                            'group': '0_control_files', 'category': 'migration_tooling', 'required': True,
                            'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                            'purpose': 'migration script / documentation'})
            sums.append((entries[-1]['sha256'], name))
            z.writestr(zinfo(name, mode), data)
        totals = {}
        for key in ('group', 'category'):
            t = totals.setdefault(f'by_{key}', {})
            for e in entries:
                x = t.setdefault(e[key], {'files': 0, 'bytes': 0})
                x['files'] += 1
                x['bytes'] += e['size']
        manifest = {'schema': 'wattbot-gpu154-migration-manifest-v2', 'expected_commit': commit,
                    'created_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'source_repo': str(repo),
                    'archive_top_directory': TOP, 'totals': totals, 'total_files': len(entries),
                    'total_bytes': sum(e['size'] for e in entries), 'excluded_file_count': excluded,
                    'empty_directories': dirs, 'files': entries}
        mdata = (json.dumps(manifest, indent=1) + '\n').encode('utf-8')
        z.writestr(zinfo('migration_manifest.json'), mdata)
        sums.append((hashlib.sha256(mdata).hexdigest(), 'migration_manifest.json'))
        z.writestr(zinfo('SHA256SUMS.txt'), ''.join(f'{h}  {p}\n' for h, p in sums).encode('utf-8'))
    os.replace(tmp, out_zip)
    print(json.dumps({'zip': str(out_zip), 'members': len(sums) + 1,
                      'uncompressed_bytes': manifest['total_bytes'] + len(mdata),
                      'zip_bytes': Path(out_zip).stat().st_size, 'seconds': round(time.time() - t0)}, indent=1))


def verify(out_zip, repo):
    """Re-read every member from the ZIP against SHA256SUMS and re-hash every original source file."""
    with zipfile.ZipFile(out_zip) as z:
        sums = {}
        for line in z.read(f'{TOP}/SHA256SUMS.txt').decode().splitlines():
            h, p = line.split('  ', 1)
            sums[p] = h
        m = json.loads(z.read(f'{TOP}/migration_manifest.json'))
        names = {n[len(TOP) + 1:] for n in z.namelist() if not n.endswith('/')} - {'SHA256SUMS.txt'}
        if names != set(sums):
            raise SystemExit(f'member list != SHA256SUMS: {sorted(names ^ set(sums))[:10]}')
        dir_members = {n[len(TOP) + 1:].rstrip('/') for n in z.namelist() if n.endswith('/')}
        missing_dirs = [d['package_path'] for d in m.get('empty_directories', []) if d['package_path'] not in dir_members]
        if missing_dirs:
            raise SystemExit(f'empty directories missing from archive: {missing_dirs}')
        print('empty directories archived:', [d['package_path'] for d in m.get('empty_directories', [])])
        bad = 0
        for rel, h in sums.items():
            d = hashlib.sha256()
            with z.open(f'{TOP}/{rel}') as f:
                for b in iter(lambda: f.read(1 << 20), b''):
                    d.update(b)
            bad += d.hexdigest() != h
    src_bad = sum(1 for e in m['files'] if e['source_path'] and
                  (sha256(e['source_path']) != e['sha256'] or sums.get(e['package_path']) != e['sha256']))
    tracked = set(subprocess.run(['git', '-C', str(repo), 'ls-files'], capture_output=True, text=True).stdout.splitlines())
    overlap = [e['remote_relative_path'] for e in m['files'] if e['remote_relative_path'] in tracked]
    res = {'members_checked': len(sums) + 1, 'member_hash_failures': bad, 'original_source_mismatches': src_bad,
           'git_tracked_overlap': overlap[:10], 'zip_bytes': Path(out_zip).stat().st_size,
           'zip_sha256': sha256(out_zip)}
    print(json.dumps(res, indent=1))
    if bad or src_bad or overlap:
        raise SystemExit('VERIFY FAILED')
    print('VERIFY OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('plan', 'build', 'verify'))
    ap.add_argument('--repo', default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument('--zip', default='E:/GPU154_Export/WattBot2026_GPU154_Update.zip')
    ap.add_argument('--report', help='MIGRATION_REPORT.md to embed (build)')
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    if a.action == 'plan':
        items, missing, excluded = select(repo)
        t = {}
        for _, e in items:
            x = t.setdefault((e['group'], e['category']), [0, 0])
            x[0] += 1
            x[1] += e['size']
        for k, (n, b) in sorted(t.items()):
            print(f'{k[0]:22s} {k[1]:18s} {n:6d} files {b / 1e9:8.3f} GB')
        print('total', len(items), 'files', round(sum(e['size'] for _, e in items) / 1e9, 3), 'GB; missing', missing,
              '; excluded', excluded)
    elif a.action == 'build':
        commit = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True,
                                check=True).stdout.strip()
        if subprocess.run(['git', '-C', str(repo), 'status', '--porcelain', '--untracked-files=no'],
                          capture_output=True, text=True).stdout.strip():
            raise SystemExit('tracked files have uncommitted changes; commit first (install.sh pins HEAD)')
        build(repo, Path(a.zip), a.report, commit)
    else:
        verify(Path(a.zip), repo)


if __name__ == '__main__':
    main()
