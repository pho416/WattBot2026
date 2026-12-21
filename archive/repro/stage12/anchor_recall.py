"""Stage 12A/B mechanism O: rare-anchor co-occurrence recall (opt-in, experiment-scoped).

Measured failure it targets (q222 trace): a source node that states two rare question entities
together (a table row block) exists in the authenticated FTS5 sidecar but ranks 35-71 under the
plain OR-BM25 planner queries (BM25 length normalisation favours short generic sentences) and the
sidecar keeps only the top 16 per query, so it never enters the hybrid candidate pool.

Mechanism (a bounded retrieval signal, never an answer gate):
1. Anchors = scientific tokens of the ORIGINAL question whose sidecar node frequency is <= DF_MAX
   (rare entities / identifiers). At most MAX_ANCHORS rarest are used. Fewer than 2 -> no-op.
2. Candidates = sidecar nodes containing >= 2 distinct anchors (FTS5 AND per anchor pair), restricted
   to documents already cited in the BD_C2 request (the C2 precision guard), whose text is not
   already present in the request.
3. Rank: anchors matched (desc), node length (asc: the most specific node), BM25 of the original
   question (asc), node id. Drop candidates contained in an already selected candidate.
4. Append <= MAX_SPANS node texts (<= SUPPLEMENT_BYTES total, hard 256,000-byte request limit) at the
   C2 insertion point, in the native snippet format. Node text is the KVault text, checked against
   the sidecar. Otherwise the BD_C2 body is returned unchanged.
Constants were fixed before running on any question. No question IDs, documents or values are used.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import re
import sqlite3

from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError
from wattbot.retrieval.dense_preserving import scientific_query_tokens

ARM = 'BD_C2_O'
DF_MAX = 120             # rare: <= 120 of 88,881 authenticated nodes (~0.14%)
MAX_ANCHORS = 4
MIN_ANCHORS = 2
MAX_SPANS = 2
SUPPLEMENT_BYTES = 6_000
CANDIDATE_LIMIT = 50


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _norm(text):
    return re.sub(r'\s+', ' ', text).strip().casefold()


def _phrase(token):
    return '"' + token.replace('"', '""') + '"'


def anchors(question, fts):
    out = []
    for token in dict.fromkeys(scientific_query_tokens(question)):
        if len(token) < 3 or not re.search(r'[a-z]', token):
            continue
        df = fts.execute('SELECT count(*) FROM node_fts WHERE node_fts MATCH ?', (_phrase(token),)).fetchone()[0]
        if 0 < df <= DF_MAX:
            out.append((df, token))
    return [t for _, t in sorted(out)[:MAX_ANCHORS]], {t: df for df, t in out}


def candidates(question, fts, prompt):
    chosen, df = anchors(question, fts)
    audit = {'anchors': chosen, 'anchor_df': df, 'df_max': DF_MAX}
    if len(chosen) < MIN_ANCHORS:
        audit['decision'] = 'NO_OP_FEWER_THAN_2_RARE_ANCHORS'
        return [], audit
    pairs = [f'({_phrase(a)} AND {_phrase(b)})' for i, a in enumerate(chosen) for b in chosen[i + 1:]]
    rows = fts.execute('SELECT node_id, document_id, page, kind, text FROM node_fts WHERE node_fts MATCH ? '
                       'ORDER BY bm25(node_fts), node_id LIMIT ?', (' OR '.join(pairs), CANDIDATE_LIMIT)).fetchall()
    visible = set(c2.REF_ID.findall(prompt))
    norm_prompt = _norm(prompt)
    from wattbot.retrieval.dense_preserving import fts5_or_query
    qexpr = fts5_or_query(question)
    out = []
    for node_id, doc, page, kind, text in rows:
        toks = set(scientific_query_tokens(text))
        matched = [a for a in chosen if a in toks]
        reason = None
        if len(matched) < MIN_ANCHORS:
            reason = 'tokenised_anchor_match_below_2'
        elif doc not in visible:
            reason = 'document_not_cited_in_request'
        elif _norm(text) in norm_prompt:
            reason = 'already_in_request'
        score = fts.execute('SELECT bm25(node_fts) FROM node_fts WHERE node_fts MATCH ? AND node_id = ?',
                            (qexpr, node_id)).fetchone()
        out.append({'node_id': node_id, 'document_id': doc, 'page': page, 'kind': kind, 'bytes': len(text.encode()),
                    'anchors_matched': matched, 'question_bm25': score[0] if score else None,
                    'text': text, 'reason': reason})
    audit['raw_candidates'] = len(out)
    present = [_norm(c['text']) for c in out if c['reason'] == 'already_in_request']
    for c in out:
        # A larger node wrapping an anchor co-occurrence that is already in the request is redundant.
        if c['reason'] is None and any(p in _norm(c['text']) for p in present):
            c['reason'] = 'contains_cooccurrence_already_in_request'
    eligible = [c for c in out if c['reason'] is None]
    eligible.sort(key=lambda c: (-len(c['anchors_matched']), c['bytes'],
                                 c['question_bm25'] if c['question_bm25'] is not None else 0.0, c['node_id']))
    selected = []
    for c in eligible:
        n = _norm(c['text'])
        if any(n in _norm(s['text']) or _norm(s['text']) in n for s in selected):
            c['reason'] = 'contained_in_selected_candidate'
            continue
        selected.append(c)
    audit['candidates'] = [{k: v for k, v in c.items() if k != 'text'} for c in out]
    return selected, audit


def apply(body, question, *, fts, store, task_contract=None):
    """Return (body', receipt). body' is the unchanged object identity-equal copy when nothing is added."""
    c2.validate_native_bd_body(body, task_contract=task_contract)
    prompt = body['messages'][1]['content']
    selected, audit = candidates(question, fts, prompt)
    head, tail = prompt.split(c2.ANSWER_CONTRACT_MARKER, 1)
    blocks, inserted, used = [], [], 0
    base_bytes = c2.request_bytes(body)
    for c in selected:
        if len(inserted) >= MAX_SPANS:
            break
        node = store._sync_get_node(c['node_id'])
        if node is None or node.text != c['text']:
            raise ContractError(f"Sidecar text differs from KVault node: {c['node_id']}")
        block = f"---\n[ref_id={c['document_id']}] {node.text}\n"
        trial = deepcopy(body)
        trial['messages'][1]['content'] = head + '\n\n' + ''.join(blocks + [block]) + c2.ANSWER_CONTRACT_MARKER + tail
        grow = c2.request_bytes(trial) - base_bytes
        if grow > SUPPLEMENT_BYTES or c2.request_bytes(trial) > c2.MAX_REQUEST_BYTES:
            c['reason'] = 'byte_budget'
            continue
        blocks.append(block)
        used = grow
        inserted.append({'node_id': c['node_id'], 'document_id': c['document_id'], 'page': c['page'],
                         'kind': c['kind'], 'anchors_matched': c['anchors_matched'], 'text_sha256': _sha(node.text),
                         'bytes': c['bytes']})
    if not blocks:
        return body, {'arm': ARM, 'changed': False, 'inserted': [], 'audit': audit, 'provider_calls': 0}
    result = deepcopy(body)
    result['messages'][1]['content'] = head + '\n\n' + ''.join(blocks) + c2.ANSWER_CONTRACT_MARKER + tail
    if result['messages'][0] != body['messages'][0] or {k: v for k, v in result.items() if k != 'messages'} != \
            {k: v for k, v in body.items() if k != 'messages'}:
        raise ContractError('Mechanism O changed non-evidence request content')
    return result, {'arm': ARM, 'changed': True, 'inserted': inserted, 'growth_bytes': used,
                    'baseline': c2.request_identity(body), 'final': c2.request_identity(result),
                    'audit': audit, 'provider_calls': 0}
