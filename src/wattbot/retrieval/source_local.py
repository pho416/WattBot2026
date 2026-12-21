"""Source-local query recovery (opt-in, post-build, zero LLM calls).

Defect: the packer only sees each planner query's global top-k lexical/dense hits. A decisive sentence of a source that is already
heavily represented in the context can rank just below that cut-off globally (other sources win the global ranking) and is lost,
although it is a top hit *within* that source (q281: dodge2022 rank 1 within source; q011: luccioni2024 rank 2 within source).

Rule: take the ``top_docs`` sources with the most context snippets, run every planner query as a BM25 search restricted to each of
those sources (sentence nodes of the existing read-only FTS5 index), and append the best hits that are not already visible
verbatim, round-robin over (within-source rank, query, source), bounded by ``max_spans`` and ``byte_budget``. Existing context is
never removed or reordered; recovered snippets use the same ``[ref_id=...]`` rendering and go after the last existing snippet.
No question ids, gold, or source names are used.
"""
from __future__ import annotations

import collections
import copy
import re
import sqlite3
from pathlib import Path

_REF = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)\]')
_TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-]*")
_TAIL = '\n\nReturn STRICT JSON'
_STOP = set("what which when where who whom how does did was were are is the and for that this with from into about their there than "
            "then also only both each many much most more less have has had been being will would could should using used per its "
            "not yet any all can may such these those other".split())


def _norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s.replace(' | ', ' ')).strip().lower()


def _fts_query(q: str) -> str:
    toks = [t for t in dict.fromkeys(_TOK.findall(q.lower())) if len(t) > 2 and t not in _STOP]
    return ' OR '.join(f'"{t}"' for t in toks)


def source_local_recover(request: dict, queries, *, fts_db_path, top_docs: int = 2, per_query: int = 2, max_spans: int = 3,
                         byte_budget: int = 3000, max_span_chars: int = 1500):
    """Return (request', receipt). request' == request (same object) when nothing is admitted."""
    msg = request['messages'][1]['content']
    if _TAIL not in msg:
        return request, {'status': 'skipped', 'reason': 'unrecognized request layout'}
    ctx, tail = msg[:msg.index(_TAIL)], msg[msg.index(_TAIL):]
    counts = collections.Counter(_REF.findall(ctx))
    order = {d: i for i, d in enumerate(dict.fromkeys(_REF.findall(ctx)))}
    docs = sorted(counts, key=lambda d: (-counts[d], order[d]))[:top_docs]
    visible = _norm(ctx)
    hits: dict[tuple, tuple] = {}
    db = sqlite3.connect(f"file:{Path(fts_db_path).as_posix()}?mode=ro", uri=True)
    try:
        for qi, q in enumerate(queries or []):
            fq = _fts_query(q)
            if not fq:
                continue
            for di, d in enumerate(docs):
                rows = db.execute("SELECT node_id, text FROM node_fts WHERE node_fts MATCH ? AND document_id=? AND kind='sentence' "
                                  "ORDER BY bm25(node_fts) LIMIT ?", (fq, d, per_query)).fetchall()
                for r, (nid, text) in enumerate(rows):
                    hits[(r, qi, di)] = (nid, d, text)
    finally:
        db.close()
    admitted, audit, used, seen = [], [], 0, set()
    for key in sorted(hits):
        nid, d, text = hits[key]
        if nid in seen:
            continue
        seen.add(nid)
        n = _norm(text)
        if len(text) > max_span_chars:
            audit.append({'node_id': nid, 'status': 'omitted', 'reason': 'too_long'}); continue
        if n[:160] in visible:
            audit.append({'node_id': nid, 'status': 'omitted', 'reason': 'already_visible'}); continue
        if len(admitted) >= max_spans:
            audit.append({'node_id': nid, 'status': 'omitted', 'reason': 'span_limit'}); continue
        snippet = f'\n---\n[ref_id={d}] ' + text.replace(' | ', '\n')
        if used + len(snippet.encode('utf-8')) > byte_budget:
            audit.append({'node_id': nid, 'status': 'omitted', 'reason': 'byte_budget'}); continue
        admitted.append((nid, snippet)); used += len(snippet.encode('utf-8')); visible += ' ' + n
        audit.append({'node_id': nid, 'status': 'included', 'rank_within_source': key[0], 'query_index': key[1], 'source': d})
    receipt = {'status': 'applied' if admitted else 'no_change', 'top_docs': docs, 'admitted_node_ids': [a[0] for a in admitted],
               'added_bytes': used, 'audit': audit}
    if not admitted:
        return request, receipt
    out = copy.deepcopy(request)
    out['messages'][1]['content'] = ctx + ''.join(s for _, s in admitted) + tail
    return out, receipt
