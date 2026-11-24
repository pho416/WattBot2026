"""Verify the persistent extraction cache through the REAL BD_C2 build (R0 = pinned depth 16), offline.

phase=cold : empty cache dir required; builds the frozen-native 17 questions; every BD_C2 hash must equal the frozen one.
phase=warm : new process on the populated cache; hashes must equal cold + frozen, with zero table/pair misses.
phase=fill : remaining manifest questions (cache fill); hashes must equal the uncached R0 hashes in R_RESULTS.jsonl.
Writes CACHE_VERIFY_<phase>.jsonl and CACHE_VERIFY_<phase>_STATS.json; exits non-zero on any mismatch.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.stage13 import retrieval_ablation as ra  # noqa: E402
from repro.stage13.extraction_cache import DEFAULT_ROOT, ExtractionCache  # noqa: E402


def main(out, phase, cache_root=DEFAULT_ROOT):
    out, cache_root = Path(out), Path(cache_root)
    man = json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions']
    cohort = {q['question_id'] for q in man if q['in_native_cohort17']}
    qids = cohort if phase in ('cold', 'warm') else {q['question_id'] for q in man} - cohort
    if phase == 'cold' and cache_root.exists() and any(cache_root.rglob('*.pkl')):
        raise SystemExit('cold phase requires an empty cache root')
    res = f'CACHE_VERIFY_{phase}.jsonl'
    (out / res).unlink(missing_ok=True)
    xc = ExtractionCache(cache_root)
    ra.DEPTHS = {'R0': 16}
    t0 = time.perf_counter()
    asyncio.run(ra.run(out, qids, xcache=xc, results=res, bodies=f'CACHE_VERIFY_{phase}_BODIES.jsonl.gz'))
    wall = time.perf_counter() - t0
    recs = {r['question_id']: r for r in map(json.loads, (out / res).read_text(encoding='utf-8').splitlines())}
    ref = {r['question_id']: r['request_sha256'] for r in map(json.loads, (out / 'R_RESULTS.jsonl').read_text(encoding='utf-8').splitlines())
           if r['config'] == 'R0'}
    checks = {'questions': len(recs),
              'frozen_native_checked': sum(r['matches_native_frozen_bd_c2'] is not None for r in recs.values()),
              'frozen_native_matched': sum(r['matches_native_frozen_bd_c2'] is True for r in recs.values()),
              'equal_to_uncached_R0': sum(r['request_sha256'] == ref.get(q) for q, r in recs.items())}
    if phase == 'warm':
        cold = {r['question_id']: r['request_sha256'] for r in map(json.loads, (out / 'CACHE_VERIFY_cold.jsonl').read_text(encoding='utf-8').splitlines())}
        checks['equal_to_cold'] = sum(r['request_sha256'] == cold.get(q) for q, r in recs.items())
    n_tables = xc.stats['tables_hit'] + xc.stats['tables_miss'] + xc.stats['tables_uncacheable']
    n_pairs = xc.stats['pairs_hit'] + xc.stats['pairs_miss']
    stats = {'phase': phase, 'cache_root': str(cache_root), 'wall_seconds': round(wall, 1),
             'build_seconds': {q: r['build_seconds'] for q, r in sorted(recs.items())},
             'build_seconds_total': round(sum(r['build_seconds'] for r in recs.values()), 1),
             'cache': xc.stats, 'table_page_hit_rate': round(xc.stats['tables_hit'] / n_tables, 4) if n_tables else None,
             'pairs_hit_rate': round(xc.stats['pairs_hit'] / n_pairs, 4) if n_pairs else None,
             'pymupdf_version': str(xc.pymupdf), 'extractor_impl_sha256': xc.impl, 'checks': checks}
    ok = checks['equal_to_uncached_R0'] == len(recs) and checks['frozen_native_matched'] == checks['frozen_native_checked']
    if phase == 'cold':
        ok = ok and checks['frozen_native_checked'] == 17
    if phase == 'warm':
        ok = ok and checks['equal_to_cold'] == len(recs) and xc.stats['tables_miss'] == 0 and xc.stats['pairs_miss'] == 0
    stats['pass'] = ok
    (out / f'CACHE_VERIFY_{phase}_STATS.json').write_text(json.dumps(stats, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in stats.items() if k != 'build_seconds'}, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main(*sys.argv[1:])
