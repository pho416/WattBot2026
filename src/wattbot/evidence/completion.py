"""Targeted evidence completion for the supplemental EviRAG role-retrieval branch (B). Additive; frozen B is not modified.

B appends role-selected blocks chosen by embedding similarity alone. Diagnosis of the full B run: 261/315 test answers had new documents in
context, yet only 1 cited one; abstentions and byte-limit failures received no requirement-directed recovery. This module adds,
gold-free and question-id free:

  requirement profile   wattbot.evidence.requirements (entities, distinctive terms, years, canonical unit, answer type) + unit surface forms;
  role-aware admission  pool blocks pass a per-role requirement gate BEFORE packing (precision: entity/term + unit-bearing number for numeric
                        questions; recall/skeptic/counterfactual: term coverage); year-conflicting blocks are rejected (distractor
                        control); ranking = cosine to the role query + requirement score; original context preserved verbatim;
  source-local          production source-local rule (BM25 sentence search restricted to a source) applied to the NEWLY admitted sources,
                        which production never searched (it only searches the original context's dominant sources);
  query repair          one batched call writes requirement-targeted role queries (entity, measure, unit, year) when B abstained or found
                        no new evidence;
  measurement check     an answer is evidence-supported when its value occurs in a cited visible block together with a compatible unit
                        surface form (numeric) or verbatim (categorical).
"""
from __future__ import annotations

import copy
import re
import sqlite3
from pathlib import Path

from wattbot.evidence.requirements import extract_question_requirements
from wattbot.retrieval.role_retrieval import ROLES, _HEAD, _TAIL, _norm, _unit, split_context, parse_role_queries

UNIT_FORMS = {
    'percent': ('%', 'percent', 'percentage'), 'mwh': ('mwh', 'megawatt-hour', 'megawatt hour'), 'kwh': ('kwh', 'kilowatt-hour', 'kilowatt hour'),
    'gwh': ('gwh', 'gigawatt-hour', 'gigawatt hour'), 'twh': ('twh', 'terawatt-hour', 'terawatt hour'), 'mw': ('mw', 'megawatt'),
    'gw': ('gw', 'gigawatt'), 'kw': ('kw', 'kilowatt'), 'liter': ('liter', 'litre', ' l '), 'gallon': ('gallon', 'gal'),
    'tco2e': ('tco2e', 'tco2', 'co2e', 'tonnes', 'tons', 'metric ton'), 'kgco2e': ('kgco2e', 'kg co2', 'kilogram'), 'usd': ('$', 'usd', 'dollar'),
    'pue': ('pue', 'power usage effectiveness'), 'wue': ('wue', 'water usage effectiveness'), 'hour': ('hour', 'hrs', ' h '),
    'second': ('second', ' s ', 'sec'), 'microsecond': ('microsecond', 'µs', 'us '), 'millisecond': ('millisecond', 'ms'),
    'parameter': ('parameter', ' b ', 'billion'), 'flop': ('flop',), 'gpu': ('gpu',), 'job': ('job',), 'sample': ('sample', 'batch'),
    'mile': ('mile',), 'kilometer': ('kilometer', 'km'), 'turbine': ('turbine',), 'paper': ('paper', 'publication', 'article'),
    'multiplier': ('times', 'x ', '×', 'fold'), 'ratio': ('ratio', 'times', '×'), 'year': ('year',), 'token': ('token',),
}
_NUM = re.compile(r'(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?')
_YEAR = re.compile(r'\b(?:19|20)\d{2}\b')
_NUMERIC_TYPES = {'count', 'numeric_scalar'}


def profile(question: str, unit: str) -> dict:
    r = extract_question_requirements(question, unit if unit and unit != 'is_blank' else '')
    u = (r.canonical_unit or '').casefold()
    forms = set()
    for key, fs in UNIT_FORMS.items():
        if key in u.replace(' ', '') or key in u:
            forms.update(fs)
    forms.update(w for w in re.findall(r'[a-z%$]+', u) if w not in {'per', 'of', 'in', 'the', 'a'} and len(w) > 1)
    numeric = r.answer_type in _NUMERIC_TYPES or bool(r.canonical_unit)
    return {'entities': list(r.entities), 'terms': list(r.distinctive_terms), 'years': list(r.years), 'unit': r.canonical_unit,
            'unit_forms': sorted(forms), 'answer_type': r.answer_type, 'numeric': numeric, 'measures': list(r.measures)}


def _has_unit_number(low: str, forms) -> bool:
    if not forms:
        return bool(_NUM.search(low))
    for m in _NUM.finditer(low):
        win = ' ' + low[max(0, m.start() - 60): m.end() + 60] + ' '
        if any(f in win for f in forms):
            return True
    return False


def block_score(text: str, prof: dict) -> dict:
    low = ' ' + _norm(text) + ' '
    terms = prof['terms']
    cov = sum(t in low for t in terms) / len(terms) if terms else 0.0
    ent = any(e.casefold() in low for e in prof['entities']) or any(
        all(tok in low for tok in e.casefold().split()) for e in prof['entities'])
    yrs = set(_YEAR.findall(low))
    year_conflict = bool(prof['years']) and bool(yrs) and not (yrs & set(prof['years']))
    unit_num = _has_unit_number(low, prof['unit_forms'])
    score = cov + 0.5 * ent + (0.3 * unit_num if prof['numeric'] else 0) - 0.5 * year_conflict
    return {'cov': round(cov, 3), 'entity': ent, 'unit_number': unit_num, 'year_conflict': year_conflict, 'score': round(score, 3)}


def role_gate(role: str, s: dict, prof: dict) -> bool:
    if s['year_conflict']:
        return False
    if role == 'precision':
        return (s['entity'] or s['cov'] >= 0.5) and (s['unit_number'] or not prof['numeric'])
    return s['cov'] >= 0.34 or s['entity']


def role_aware_admit(original: dict, pool_request: dict, role_queries: dict, embed, prof: dict, *, byte_budget: int = 14000,
                     max_block_chars: int = 2500, embed_chars: int = 1200, w_cos: float = 0.6, w_req: float = 0.4):
    """Requirement-gated per-role admission over a production-built pool, appended after the original context."""
    msg = original['messages'][1]['content']
    ctx, tail = msg[:msg.index(_TAIL)], msg[msg.index(_TAIL):]
    visible = _norm(ctx)
    _, pblocks, _ = split_context(pool_request)
    pool, seen = [], set()
    for b in pblocks:
        text = _HEAD.sub('', b, count=1).strip(); n = _norm(text)
        if len(n) < 40 or n in seen or n[:160] in visible or len(b) > max_block_chars:
            continue
        seen.add(n); pool.append(b)
    rec = {'pool_blocks': len(pblocks), 'pool_new': len(pool), 'profile': prof}
    if not pool:
        return original, {**rec, 'status': 'no_change', 'admitted': []}
    texts = [_HEAD.sub('', b, count=1).strip() for b in pool]
    req = [block_score(t, prof) for t in texts]
    pv = [_unit(v) for v in embed([t[:embed_chars] for t in texts])]
    qv = [_unit(v) for v in embed([role_queries[name] for name, _, _ in ROLES])]
    order, roles_of, gated = [], {}, 0
    for (name, budget, _), q in zip(ROLES, qv):
        cand = [i for i in range(len(pool)) if role_gate(name, req[i], prof)]
        gated += len(pool) - len(cand)
        sc = {i: w_cos * sum(a * b for a, b in zip(q, pv[i])) + w_req * min(req[i]['score'], 1.5) / 1.5 for i in cand}
        for r, i in enumerate(sorted(cand, key=lambda i: (-sc[i], i))[:budget]):
            if i not in roles_of:
                order.append(i); roles_of[i] = []
            roles_of[i].append({'role': name, 'rank': r + 1, 'score': round(sc[i], 4)})
    admitted, used = [], 0
    for i in order:
        snip = '\n---\n' + pool[i]; size = len(snip.encode('utf-8'))
        if used + size <= byte_budget:
            admitted.append((i, snip)); used += size
    rec.update(status='applied' if admitted else 'no_change', added_bytes=used, gated_out=gated,
               admitted=[{'ref_id': _HEAD.match(pool[i]).group(1), 'roles': roles_of[i], 'req': req[i],
                          'head': _norm(texts[i])[:120]} for i, _ in admitted])
    if not admitted:
        return original, rec
    out = copy.deepcopy(original)
    out['messages'][1]['content'] = ctx.rstrip() + ''.join(s for _, s in admitted) + tail
    return out, rec


def source_local_docs(request: dict, queries, docs, prof: dict, *, fts_db_path, per_query: int = 2, max_spans: int = 3,
                      byte_budget: int = 3000, max_span_chars: int = 1500):
    """Production source-local rule over an EXPLICIT source list (the newly admitted sources), with the requirement gate."""
    from wattbot.retrieval.source_local import _fts_query
    msg = request['messages'][1]['content']
    if _TAIL not in msg or not docs:
        return request, {'status': 'skipped', 'docs': list(docs)}
    ctx, tail = msg[:msg.index(_TAIL)], msg[msg.index(_TAIL):]
    visible = _norm(ctx); hits = {}
    db = sqlite3.connect(f"file:{Path(fts_db_path).as_posix()}?mode=ro", uri=True)
    try:
        for qi, q in enumerate(queries):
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
    admitted, used, seen, audit = [], 0, set(), []
    for key in sorted(hits):
        nid, d, text = hits[key]
        if nid in seen:
            continue
        seen.add(nid); n = _norm(text); s = block_score(text, prof)
        why = ('too_long' if len(text) > max_span_chars else 'already_visible' if n[:160] in visible else
               'requirement_gate' if not role_gate('recall', s, prof) else 'span_limit' if len(admitted) >= max_spans else None)
        snip = f'\n---\n[ref_id={d}] ' + text.replace(' | ', '\n')
        if why is None and used + len(snip.encode('utf-8')) > byte_budget:
            why = 'byte_budget'
        if why:
            audit.append({'node_id': nid, 'status': 'omitted', 'reason': why}); continue
        admitted.append((nid, snip)); used += len(snip.encode('utf-8')); visible += ' ' + n
        audit.append({'node_id': nid, 'status': 'included', 'source': d, 'req': s})
    rc = {'status': 'applied' if admitted else 'no_change', 'docs': list(docs), 'admitted_node_ids': [a[0] for a in admitted],
          'added_bytes': used, 'audit': audit}
    if not admitted:
        return request, rc
    out = copy.deepcopy(request)
    out['messages'][1]['content'] = ctx.rstrip() + ''.join(s for _, s in admitted) + tail
    return out, rc


def repair_query_request(shape: dict, question: str, prof: dict) -> dict:
    """One batched call: requirement-targeted role queries (same JSON schema as B's role queries)."""
    need = '; '.join(x for x in (
        f"entities: {', '.join(prof['entities'])}" if prof['entities'] else '',
        f"unit: {prof['unit']}" if prof['unit'] else '', f"years: {', '.join(prof['years'])}" if prof['years'] else '') if x)
    aims = {'precision': 'the exact sentence or table row that states the requested value for the named entity, with its unit and year',
            'recall': 'reports or studies that publish this quantity for the named entity or project',
            'skeptic': 'differently scoped or alternative estimates of the same quantity (different year, boundary or definition)',
            'counterfactual': 'a table, figure or appendix that lists this quantity among related values'}
    body = copy.deepcopy(shape)
    body.update(temperature=0, max_tokens=800, reasoning={'enabled': False})
    tasks = '\n'.join(f'- {name}: Write one short keyword search query to find {aims[name]}, for: {question}' for name, _, _ in ROLES)
    body['messages'] = [{'role': 'system', 'content': 'A first retrieval pass did not find the specific evidence this question requires. '
                         f'Required evidence: {need or "the requested value"}. Use the exact named entities and the measured quantity; '
                         'do not guess values. Return a JSON object that maps each task name (precision, recall, skeptic, counterfactual) '
                         'to its query string only.'},
                        {'role': 'user', 'content': tasks}]
    return body


def parse_repair(content: str, question: str) -> dict:
    return parse_role_queries(content, question)


def _num(s: str):
    try:
        return float(s.replace(',', ''))
    except ValueError:
        return None


def evidence_support(prediction: dict, request: dict, prof: dict) -> dict:
    """Is the predicted value present in a cited visible block (numeric: same number + compatible unit form nearby)?"""
    val = str(prediction.get('answer_value'))
    if val in ('is_blank', 'None', ''):
        return {'supported': False, 'reason': 'blank'}
    cited = prediction.get('ref_id')
    cited = [c for c in (cited if isinstance(cited, list) else re.findall(r'[A-Za-z0-9_.-]+', str(cited or ''))) if c != 'is_blank']
    _, blocks, _ = split_context(request)
    texts = [_norm(_HEAD.sub('', b, count=1)) for b in blocks if _HEAD.match(b) and _HEAD.match(b).group(1) in cited]
    if not texts:
        return {'supported': False, 'reason': 'no_cited_visible_block'}
    targets = [_num(x) for x in _NUM.findall(val)]
    targets = [t for t in targets if t is not None]
    if targets and prof['numeric']:
        for low in texts:
            for m in _NUM.finditer(low):
                x = _num(m.group(0))
                if x is not None and any(abs(x - t) <= 1e-9 + 1e-6 * abs(t) or abs(x * 1e3 - t) < 1e-6 * max(1, abs(t)) or
                                         abs(x * 1e6 - t) < 1e-6 * max(1, abs(t)) or abs(x * 1e9 - t) < 1e-6 * max(1, abs(t)) for t in targets):
                    win = ' ' + low[max(0, m.start() - 60): m.end() + 60] + ' '
                    if not prof['unit_forms'] or any(f in win for f in prof['unit_forms']):
                        return {'supported': True, 'reason': 'value_and_unit_in_cited_block'}
        return {'supported': False, 'reason': 'value_or_unit_not_in_cited_blocks'}
    v = _norm(val)
    return {'supported': any(v in t for t in texts), 'reason': 'verbatim' if any(v in t for t in texts) else 'not_verbatim'}


def accept_recovered(prediction: dict, request: dict, prof: dict) -> dict:
    """Frozen gold-free acceptance rule for replacing an ABSTENTION (exposed calibration: supported numeric 11/11 correct, supported
    categorical 0/4, unconditional replacement of answers 0.830 -> 0.791): numeric question, value + compatible unit in a cited visible
    block, and that block passes the precision gate (entity or >=50% distinctive terms, no year conflict)."""
    if not prof['numeric']:
        return {'accept': False, 'reason': 'non_numeric'}
    sup = evidence_support(prediction, request, prof)
    if not sup['supported']:
        return {'accept': False, 'reason': sup['reason']}
    cited = prediction.get('ref_id')
    cited = [c for c in (cited if isinstance(cited, list) else re.findall(r'[A-Za-z0-9_.-]+', str(cited or ''))) if c != 'is_blank']
    targets = [t for t in (_num(x) for x in _NUM.findall(str(prediction.get('answer_value')))) if t is not None]
    _, blocks, _ = split_context(request)
    for b in blocks:
        m = _HEAD.match(b)
        if not m or m.group(1) not in cited:
            continue
        text = _HEAD.sub('', b, count=1)
        if not any(abs((_num(x) or 0) * k - t) <= 1e-6 * max(1, abs(t)) for x in _NUM.findall(_norm(text)) for t in targets for k in (1, 1e3, 1e6, 1e9)):
            continue
        if role_gate('precision', block_score(text, prof), prof):
            return {'accept': True, 'reason': 'supported_numeric_gated', 'ref_id': m.group(1)}
    return {'accept': False, 'reason': 'supporting_block_fails_precision_gate'}


_OPS = (('ratio', lambda a, b: a / b if b else None), ('difference', lambda a, b: a - b), ('sum', lambda a, b: a + b),
        ('product', lambda a, b: a * b), ('percent_change', lambda a, b: (a - b) / b * 100 if b else None),
        ('percent_of', lambda a, b: a / b * 100 if b else None))


def _cited_texts(prediction, request):
    cited = prediction.get('ref_id')
    cited = [c for c in (cited if isinstance(cited, list) else re.findall(r'[A-Za-z0-9_.-]+', str(cited or ''))) if c != 'is_blank']
    _, blocks, _ = split_context(request)
    return [(m.group(1), _HEAD.sub('', b, count=1)) for b in blocks for m in [_HEAD.match(b)] if m and m.group(1) in cited]


def _canon(s: str) -> str:
    s = re.sub(r'[^\w\s]', ' ', (s or '').lower()); s = re.sub(r'\s+', ' ', s).strip()
    return re.sub(r'^(?:the|a|an)\s+', '', s)


def verify_answer(prediction: dict, request: dict, prof: dict) -> dict:
    """Answer-type-aware evidence verification (gold-free). Types: direct_numeric, computed (two cited operands, simple operation),
    list (every element verified), categorical (verbatim in a cited block that passes the requirement gate), visual (value in an admitted
    figure-evidence block). Returns {'type', 'verified', 'detail'}."""
    val = str(prediction.get('answer_value'))
    if val in ('is_blank', '', 'None'):
        return {'type': 'blank', 'verified': False}
    texts = _cited_texts(prediction, request)
    if not texts:
        return {'type': 'uncited', 'verified': False}
    s = val.strip()
    if (s.startswith('(') and s.endswith(')')) or (s.startswith('[') and s.endswith(']')):
        parts = [p.strip() for p in s[1:-1].split(',') if p.strip()]
        ok = [verify_answer({**prediction, 'answer_value': p}, request, prof)['verified'] for p in parts]
        return {'type': 'list', 'verified': bool(parts) and all(ok), 'detail': ok}
    nums_in = [_num(x) for x in _NUM.findall(s)]
    numeric = bool(nums_in) and re.fullmatch(r'[-+]?[\d.,]+%?', s.replace(' ', '')) is not None
    if numeric:
        t = nums_in[0]
        if t is None:
            return {'type': 'numeric', 'verified': False}
        pool = []
        for ref, tx in texts:
            pool += [(x, ref, tx) for x in (_num(y) for y in _NUM.findall(_norm(tx))) if x is not None]
        close = lambda a, b: a is not None and abs(a - b) <= max(1e-9, 0.01 * abs(b))
        for x, ref, tx in pool:
            if any(close(x * k, t) for k in (1, 1e3, 1e6, 1e9, 1e-3)):
                kind = 'visual' if re.search(r'(?i)figure evidence|chart_type|observations', tx) else 'direct_numeric'
                return {'type': kind, 'verified': True, 'detail': ref}
        vals = list(dict.fromkeys(x for x, _, _ in pool if x not in (0,)))[:60]
        for name, op in _OPS:
            for i, a_ in enumerate(vals):
                for b_ in vals:
                    if a_ is b_:
                        continue
                    r = op(a_, b_)
                    if r is not None and close(r, t):
                        return {'type': 'computed', 'verified': True, 'detail': f'{name}({a_},{b_})'}
        return {'type': 'numeric', 'verified': False}
    cv = _canon(s)
    for ref, tx in texts:
        if cv and cv in _canon(tx) and role_gate('recall', block_score(tx, prof), prof):
            return {'type': 'categorical', 'verified': True, 'detail': ref}
    return {'type': 'categorical', 'verified': False}
