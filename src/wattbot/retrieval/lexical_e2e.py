"""Stage 13A family L end-to-end through the REAL BD_C2 build (offline, zero provider calls).

Pre-declared configurations (published defaults; nothing tuned):
  L1  BM25L (delta=0.5, k1=1.2, b=0.75) as sidecar ranking, per-query depth 16 (pinned)
  L2  BM25L, per-query depth 64
  F1  per-query RRF (k=60, the pipeline's existing constant) of the SQLite FTS5 bm25 list and the BM25L list,
      each truncated at 96, then the pinned top-16
Everything else (dense, cross-query RRF aggregation, 128-candidate union, 20,000 B / 16-span bounded selection,
packing, Stage 9, C2) is unchanged. Only the function the validated depth wrapper delegates to is replaced; the
FTS5 sidecar is read-only. L2/F1 use the verified persistent extraction cache (hash-equivalent to uncached runs).
Results append to R_RESULTS.jsonl.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.retrieval import lexical_ranking as lr  # noqa: E402
from wattbot.retrieval import lexical_depth as ra  # noqa: E402

VARIANT = 'BM25L_default'
FUSION_LIST_DEPTH = 96
RRF_K = 60
CONFIGS = {'L1': ('bm25l', 16), 'L2': ('bm25l', 64), 'F1': ('fusion', 16)}


def make_search(idx, variant=VARIANT):
    def search(conn, store, query, *, limit):
        ranked, total, _ = idx.score(query, variant)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-float(total[idx.row[n]])) for n in ranked[:limit]]
    return search


def fuse(lists, limit, k=RRF_K):
    s = defaultdict(float)
    for lst in lists:
        for r, n in enumerate(lst, 1):
            s[n] += 1.0 / (k + r)
    return sorted(s, key=lambda n: (-s[n], n))[:limit], s


def make_fusion_search(idx, sqlite_search, variant=VARIANT):
    def search(conn, store, query, *, limit):
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=FUSION_LIST_DEPTH)]
        bm25l = idx.score(query, variant)[0][:FUSION_LIST_DEPTH]
        ids, s = fuse([bm25, bm25l], limit)
        return [SimpleNamespace(node=store._sync_get_node(n), score=-s[n]) for n in ids]
    return search


def main(out, config='L1', only=None):
    kind, depth = CONFIGS[config]
    db = sqlite3.connect(f'file:{lr.FTS.as_posix()}?mode=ro', uri=True)
    idx = lr.Index(db)
    db.close()
    original_install = ra.install

    def install(runner, depth_box, xcache=None):
        original_install(runner, depth_box, xcache)
        sqlite_search = runner.s8d._stage13_original_search
        runner.s8d._stage13_original_search = (make_search(idx) if kind == 'bm25l'
                                               else make_fusion_search(idx, sqlite_search))
    ra.install = install
    ra.DEPTHS = {config: depth}
    xc = None
    if config != 'L1':  # L1 was run before the cache existed; kept as recorded
        from wattbot.corpus.extraction_cache import ExtractionCache
        xc = ExtractionCache()
    asyncio.run(ra.run(out, only, xcache=xc))
    if xc:
        print('cache', xc.stats)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'L1',
         set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None)
