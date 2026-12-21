"""EviRAG role-based retrieval (evirag-bench@1ee7e4ab src/retrieval.rs, MIT) on top of WattBot's EXISTING retrieval stack.

Upstream ``retrieve_roles``: for each role in ROLES = [(precision, 3, "direct empirical support"), (recall, 5, "all relevant studies and
reviews"), (skeptic, 4, "null results, criticism, and contradictory findings"), (counterfactual, 3, "alternative explanations, populations,
and minority positions")] the LLM writes "one short scientific search query for {aim} about: {question}. Return the query only." (empty
reformulation -> the question itself); the role query retrieves its top-``budget`` chunks by embedding dot product; results are unioned in
role order with first-occurrence de-duplication.

WattBot adaptation (no independent retrieval pipeline):
  1. the four role queries are produced in ONE batched call with the upstream per-role instruction text (batching only);
  2. the role queries are run through the PRODUCTION Stage 17 builder as planner queries (FTS5 BM25 + BM25L RRF, dense Jina v3,
     Fusion Packer V2 with query top-1 protection, BD_C2 recovery) -> the hybrid candidate pool;
  3. upstream selection on that pool: per role, top-``budget`` by Jina cosine to the role query, union in role order; pool blocks that
     are already visible in the original context are excluded (the goal is evidence the context lacks);
  4. admitted blocks are appended verbatim (same ``[ref_id=...]`` rendering) AFTER the original context, bounded by a byte budget. The
     original context, its order and the answer-format tail are never modified.
"""
from __future__ import annotations

import copy
import json
import math
import re

ROLES = (('precision', 3, 'direct empirical support'),
         ('recall', 5, 'all relevant studies and reviews'),
         ('skeptic', 4, 'null results, criticism, and contradictory findings'),
         ('counterfactual', 3, 'alternative explanations, populations, and minority positions'))
_TAIL = '\n\nReturn STRICT JSON'
_HEAD = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)[^\]]*\]')


def role_prompt(aim: str, question: str) -> str:
    return f'Write one short scientific search query for {aim} about: {question}. Return the query only.'   # retrieval.rs verbatim


def role_query_request(shape: dict, question: str) -> dict:
    body = copy.deepcopy(shape)
    body.update(temperature=0, max_tokens=800, reasoning={'enabled': False})
    tasks = '\n'.join(f'- {name}: {role_prompt(aim, question)}' for name, _, aim in ROLES)
    body['messages'] = [{'role': 'system', 'content': 'Complete each task below independently. Return a JSON object that maps each task name '
                                                      '(precision, recall, skeptic, counterfactual) to its query string only.'},
                        {'role': 'user', 'content': tasks}]
    return body


def parse_role_queries(content: str, question: str) -> dict:
    m = re.search(r'\{.*\}', content or '', re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    out = {}
    for name, _, _ in ROLES:
        v = data.get(name) if isinstance(data, dict) else None
        v = v.strip().strip('"') if isinstance(v, str) else ''
        out[name] = v if v else question                        # upstream: empty reformulation -> the question
    return out


def _norm(s: str) -> str:
    return re.sub(r'\s+', ' ', (s or '').replace(' | ', ' ')).strip().lower()


def split_context(request: dict):
    """(head, [block strings], tail) of the user message; head ends after 'Context:'; blocks keep their [ref_id=...] header verbatim."""
    msg = request['messages'][1]['content']
    if _TAIL not in msg:
        raise ValueError('unrecognized request layout')
    body, tail = msg[:msg.index(_TAIL)], msg[msg.index(_TAIL):]
    m = _HEAD.search(body)
    if not m:
        return body, [], tail
    head = body[:m.start()]
    blocks = [b for b in body[m.start():].split('\n---\n') if _HEAD.match(b)]   # production separator; inline [ref_id=..] stays in its block
    return head, blocks, tail


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def role_select(original: dict, pool_request: dict, role_queries: dict, embed, *, max_block_chars: int = 2500, byte_budget: int = 14000,
                embed_chars: int = 1200):
    """Append the upstream role selection over the production-built pool to the original request. Returns (request', receipt)."""
    _, orig_blocks, _ = split_context(original)
    msg = original['messages'][1]['content']
    ctx, tail = msg[:msg.index(_TAIL)], msg[msg.index(_TAIL):]
    visible = _norm(ctx)
    _, pblocks, _ = split_context(pool_request)
    pool, seen = [], set()
    for b in pblocks:
        text = _HEAD.sub('', b, count=1).strip()
        n = _norm(text)
        if len(n) < 40 or n in seen or n[:160] in visible or len(b) > max_block_chars:
            continue
        seen.add(n); pool.append(b)
    receipt = {'role_queries': role_queries, 'pool_blocks': len(pblocks), 'pool_new': len(pool), 'original_blocks': len(orig_blocks)}
    if not pool:
        return original, {**receipt, 'status': 'no_change', 'admitted': []}
    pv = [_unit(v) for v in embed([_HEAD.sub('', b, count=1).strip()[:embed_chars] for b in pool])]
    qv = [_unit(v) for v in embed([role_queries[name] for name, _, _ in ROLES])]
    order, roles_of = [], {}
    for (name, budget, _), q in zip(ROLES, qv):
        scores = [sum(a * b for a, b in zip(q, p)) for p in pv]
        ranked = sorted(range(len(pool)), key=lambda i: (-scores[i], i))[:budget]
        for r, i in enumerate(ranked):
            if i not in roles_of:
                order.append(i); roles_of[i] = []
            roles_of[i].append({'role': name, 'rank': r + 1, 'cosine': round(scores[i], 4)})
    admitted, used = [], 0
    for i in order:
        snippet = '\n---\n' + pool[i]
        size = len(snippet.encode('utf-8'))
        if used + size > byte_budget:
            continue
        admitted.append((i, snippet)); used += size
    receipt.update(status='applied' if admitted else 'no_change', added_bytes=used,
                   admitted=[{'ref_id': _HEAD.match(pool[i]).group(1), 'roles': roles_of[i], 'head': _norm(_HEAD.sub('', pool[i], count=1))[:120]} for i, _ in admitted],
                   skipped_byte_budget=len(order) - len(admitted))
    if not admitted:
        return original, receipt
    out = copy.deepcopy(original)
    out['messages'][1]['content'] = ctx.rstrip() + ''.join(s for _, s in admitted) + tail
    return out, receipt


def admitted_texts(receipt: dict) -> list:
    return [a['head'] for a in (receipt or {}).get('admitted') or []]
