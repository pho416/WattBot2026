"""Read-only observer around the unchanged production CP build (zero inference).
Records: full BM25 / BM25L / fused lexical lists per query, deep dense lists per query vector, per-node packer audit.
Production calls are executed exactly as before; observation uses separate extra calls whose results are discarded.
Identity is proven afterwards by comparing the final request sha256 with the recorded production request."""
import json, sys
from pathlib import Path
q, out = sys.argv[1], Path(sys.argv[2])
T = Path('outputs/research/phase2_failure_analysis_20261202/trace')
OBS = {'lexical': [], 'dense': [], 'packer': []}

import repro.stage13.lexical_e2e as le
_orig_mfs = le.make_fusion_search
def _obs_mfs(idx, sqlite_search, variant=le.VARIANT):
    prod = _orig_mfs(idx, sqlite_search, variant)
    def search(conn, store, query, *, limit):
        hits = prod(conn, store, query, limit=limit)                       # production call, returned unchanged
        d = le.FUSION_LIST_DEPTH
        bm25 = [h.node.node_id for h in sqlite_search(conn, store, query, limit=d)]
        bl_ids = idx.score(query, variant)[0]
        bm25l = list(bl_ids[:d])
        _, fs = le.fuse([bm25, bm25l], 10 ** 6)
        fused_full = sorted(fs, key=lambda n: (-fs[n], n))
        OBS['lexical'].append({'query': query, 'limit': limit, 'depth': d, 'bm25': bm25, 'bm25l': bm25l,
                               'bm25l_full_top': list(bl_ids[:2000]), 'fused_full': fused_full[:2000],
                               'fused_scores': {n: fs[n] for n in fused_full[:2000]}, 'returned': [h.node.node_id for h in hits]})
        return hits
    return search
le.make_fusion_search = _obs_mfs

import repro.stage17.submit_pipeline as s17
_orig_pack = s17.fusion_preserving_select_and_pack_v2
def _obs_pack(dense, candidates, queries, **kw):
    sel, rec = _orig_pack(dense, candidates, queries, **kw)
    OBS['packer'].append({'dense_ids': [getattr(x, 'node_id', None) for x in dense],
                          'candidate_ids': [getattr(x, 'node_id', None) for x in candidates],
                          'selected_ids': [getattr(x, 'node_id', None) for x in sel], 'queries': list(queries),
                          'receipt': {k: v for k, v in rec.items()}})
    return sel, rec
s17.fusion_preserving_select_and_pack_v2 = _obs_pack

from repro.native_a_vs_bd_c2 import eval as ev
_orig_open = ev.Builder.open
async def _obs_open(self, run):
    r = await _orig_open(self, run)
    prod_search = self.store.search
    async def search(query_vector, *, k=5, kinds=None, paragraph_search_mode=None):
        res = await prod_search(query_vector, k=k, kinds=kinds, paragraph_search_mode=paragraph_search_mode)
        deep = await prod_search(query_vector, k=400, kinds=kinds, paragraph_search_mode=paragraph_search_mode)
        OBS['dense'].append({'k': k, 'kinds': sorted(map(str, kinds)) if kinds else None,
                             'returned': [m.node.node_id for m in res],
                             'deep': [[m.node.node_id, float(getattr(m, 'score', 0.0))] for m in deep]})
        return res
    self.store.search = search
    return r
ev.Builder.open = _obs_open

from repro.cp_runtime.run_profile import build
recs = build(json.load(open(T / f'IN_{q}.json')), out, rafr_cache_seed='outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache')
OBS['final_request_sha256'] = recs[0]['receipt']['final_request_sha256']
json.dump(OBS, open(out / 'OBSERVATION.json', 'w'), default=str)
print(q, 'final', OBS['final_request_sha256'], 'lexical calls', len(OBS['lexical']), 'dense calls', len(OBS['dense']), 'packer calls', len(OBS['packer']))
