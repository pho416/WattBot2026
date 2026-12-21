"""Role-aware retrieval inside the EXISTING Stage 17 builder (no second pipeline, no appended context).

The unified planner's role queries are ordinary planner queries: they feed lexical retrieval (FTS5 BM25 + BM25L RRF, top-16 each),
fusion, Packer V2 (each query's rank-1 lexical hit is protected - the production query top-1 admission now also protects every role
query) and BD_C2 / source-local recovery. The one role-specific change is in DENSE retrieval, where EviRAG's roles live upstream
(retrieval.rs ``index.search(query, budget)`` = top-budget by embedding dot product): a role query searches the production Jina index
with its upstream budget (precision 3, recall 5, skeptic 4, counterfactual 3) instead of the production per-query depth (16), so the
roles add complementary evidence without flooding the context. The frequency rerank, de-duplication and parent expansion are unchanged.

``install_oversize_trim`` loads the committed fix ddf9a53 (fix-oversize-base: a native base context that already exceeds the 256 000 B
contract is tail-trimmed instead of failing the build) under the production module name, without touching the main checkout.
"""
from __future__ import annotations

import contextlib
import subprocess
import sys
import types
from pathlib import Path

OVERSIZE_FIX_COMMIT = 'ddf9a53'
_STATE = {'depths': {}}


def install_oversize_trim(main_root: Path, commit: str = OVERSIZE_FIX_COMMIT) -> str:
    name = 'wattbot.native.bd_c2_builder'
    if name in sys.modules and getattr(sys.modules[name], '_OVERSIZE_FIX', None):
        return sys.modules[name]._OVERSIZE_FIX
    if name in sys.modules:
        raise RuntimeError('builder module already imported; install the oversize fix first')
    src = subprocess.run(['git', '-C', str(main_root), 'show', f'{commit}:src/wattbot/native/bd_c2_builder.py'], check=True,
                         capture_output=True, text=True).stdout
    if '_trim_oversize_contexts' not in src:
        raise RuntimeError('oversize fix not found in commit')
    import repro.native_a_vs_bd_c2 as pkg
    mod = types.ModuleType(name)
    mod.__file__ = str(Path(main_root) / 'src/wattbot/native/bd_c2_builder.py')          # ROOT resolves to the asset repo
    mod.__package__ = 'repro.native_a_vs_bd_c2'
    sys.modules[name] = mod
    try:
        exec(compile(src, mod.__file__, 'exec'), mod.__dict__)
    except BaseException:
        sys.modules.pop(name, None); raise
    pkg.eval = mod
    mod._OVERSIZE_FIX = commit
    original_open = mod.Builder.open

    async def open_(self, *args, **kwargs):                    # the dense hook needs kohakurag, which must only be imported after the
        result = await original_open(self, *args, **kwargs)    # builder configured its authenticated Jina caches
        _install_dense_hook()
        return result
    mod.Builder.open = open_
    return commit


def _install_dense_hook():
    import kohakurag.pipeline as kp
    if getattr(kp.RAGPipeline.retrieve, '_role_depth_hook', False):
        return
    original = kp.RAGPipeline.retrieve

    async def retrieve(self, question, *, top_k=None, bm25_top_k=None):
        depths = _STATE['depths']
        if not depths:
            return await original(self, question, top_k=top_k, bm25_top_k=bm25_top_k)
        queries = list(await self._planner.plan(question))
        per_call = iter([depths.get(q) for q in queries])
        store = self._store
        inner = store.search

        async def search(vector, k, **kw):
            d = next(per_call, None)
            return await inner(vector, k=min(k, d) if d else k, **kw)
        store.search = search
        try:
            return await original(self, question, top_k=top_k, bm25_top_k=bm25_top_k)
        finally:
            try:
                del store.search
            except AttributeError:
                store.search = inner
    retrieve._role_depth_hook = True
    kp.RAGPipeline.retrieve = retrieve


@contextlib.contextmanager
def role_dense_depth(depth_by_query: dict):
    """Within the block, dense retrieval searches each listed query with its depth (others keep the production depth)."""
    if 'kohakurag.pipeline' in sys.modules:                  # otherwise installed right after Builder.open (see install_oversize_trim)
        _install_dense_hook()
    saved = _STATE['depths']; _STATE['depths'] = dict(depth_by_query)
    try:
        yield
    finally:
        _STATE['depths'] = saved
