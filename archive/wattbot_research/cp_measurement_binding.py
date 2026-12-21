"""Question-conditioned measurement binding for the EviRAG claim graph (experimental; does not change frozen A/B/C).

Corrections of the defects found in the B evidence flow (DEFECT_REPORT.md):
  D1 origin-biased passage selection  -> `select_passages_unbiased`: question relevance (encoder cosine) + complementary utility (MMR);
                                         blind to whether a block came from the original or the supplemental context.
  D3 subject/scope-stripped claims and question-blind relation labels
                                      -> `structured_request`: claims carry entity, attribute, value, unit, time, scope, conditions,
                                         provenance, operand role and the fields in which they differ from the question;
                                         `scoped_label_request`: question-conditioned relations where claims about different
                                         entities/scopes/roles are `distinct`, never contradictions.
  Representations: T1 = measurement table (no graph); G2 = the same claims + scoped relations + signed communities.
No arithmetic or matching is done in code: values are copied as written and operands are identified, not searched.
"""
from __future__ import annotations

import copy
import json
import math
import re

from wattbot.retrieval import claim_graph as eg

INSTR = ("Answer with ONE exact value or term: choose the claim whose entity, scope, time and statistical role match the question; when claims "
         "conflict, use the cause to decide which one the question asks for; cite the source that reports the chosen claim.")
FIELDS = ('entity', 'attribute', 'value', 'unit', 'time', 'scope', 'conditions', 'provenance')
QFIELDS = ('entity', 'attribute', 'unit', 'time', 'scope', 'conditions', 'answer_form')


def blocks(request: dict):
    msg = request['messages'][1]['content']
    body = msg.split('Context:', 1)[1] if 'Context:' in msg else msg
    out = []
    for m in eg._BLOCK.finditer(body):
        text = m.group(2).strip().replace('\n---', '').strip()
        if text:
            out.append((m.group(1), text))
    return out


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def select_passages_unbiased(request: dict, question: str, embed, k: int = 10, max_chars: int = 1500, lam: float = 0.7) -> list:
    """MMR over all context blocks: relevance = cosine(question, block); redundancy = max cosine to already selected blocks."""
    bl, seen = [], set()
    for ref, text in blocks(request):
        key = re.sub(r'\s+', ' ', text[:max_chars]).lower()
        if key not in seen:                                       # identical duplicated blocks carry no complementary utility
            seen.add(key); bl.append((ref, text[:max_chars]))
    if not bl:
        return []
    vecs = [_unit(v) for v in embed([question] + [t for _, t in bl])]
    qv, pv = vecs[0], vecs[1:]
    rel = [sum(a * b for a, b in zip(qv, v)) for v in pv]
    chosen = []
    while len(chosen) < min(k, len(bl)):
        best, bi = None, None
        for i in range(len(bl)):
            if i in chosen:
                continue
            red = max((sum(a * b for a, b in zip(pv[i], pv[j])) for j in chosen), default=0.0)
            s = lam * rel[i] - (1 - lam) * red
            if best is None or s > best:
                best, bi = s, i
        chosen.append(bi)
    return [{'chunk_id': f'P{n + 1}', 'ref_id': bl[i][0], 'text': bl[i][1], 'relevance': round(rel[i], 4)} for n, i in enumerate(sorted(chosen))]


def select_passages_hybrid(request: dict, question: str, embed, k: int = 10, max_chars: int = 1500, lam: float = 0.7, rrf_k: int = 60) -> list:
    """Origin-blind: relevance = reciprocal-rank fusion of dense cosine and lexical overlap (graph.rs-style token overlap + numeric bonus);
    complementary utility = MMR redundancy penalty on dense vectors."""
    bl, seen = [], set()
    for ref, text in blocks(request):
        key = re.sub(r'\s+', ' ', text[:max_chars]).lower()
        if key not in seen:
            seen.add(key); bl.append((ref, text[:max_chars]))
    if not bl:
        return []
    vecs = [_unit(v) for v in embed([question] + [t for _, t in bl])]
    qv, pv = vecs[0], vecs[1:]
    dense = [sum(a * b for a, b in zip(qv, v)) for v in pv]
    qt = eg._toks(question)
    lex = [len(qt & eg._toks(t)) + (0.5 if re.search(r'\d', t) else 0) for _, t in bl]
    rank = lambda xs: {i: r for r, i in enumerate(sorted(range(len(xs)), key=lambda i: -xs[i]))}
    rd, rl = rank(dense), rank(lex)
    rel = [1 / (rrf_k + rd[i]) + 1 / (rrf_k + rl[i]) for i in range(len(bl))]
    top = max(rel)
    rel = [r / top for r in rel]
    chosen = []
    while len(chosen) < min(k, len(bl)):
        bi = max((i for i in range(len(bl)) if i not in chosen),
                 key=lambda i: lam * rel[i] - (1 - lam) * max((sum(a * b for a, b in zip(pv[i], pv[j])) for j in chosen), default=0.0))
        chosen.append(bi)
    return [{'chunk_id': f'P{n + 1}', 'ref_id': bl[i][0], 'text': bl[i][1], 'relevance': round(rel[i], 4)} for n, i in enumerate(sorted(chosen))]


def all_passages(request: dict) -> list:
    """Every distinct context block, untruncated (no selection): the measurement table sees exactly the evidence M1 sees."""
    out, seen = [], set()
    for ref, text in blocks(request):
        key = re.sub(r'\s+', ' ', text).lower()
        if key not in seen:
            seen.add(key); out.append({'chunk_id': f'P{len(out) + 1}', 'ref_id': ref, 'text': text})
    return out


def build_graph_on(effective: dict, passages: list, *, dispatch, embed) -> dict:
    """The current B claim graph (graph.rs port: extraction, cosine gate, labels, CDA-7, communities) on given passages."""
    ex = dispatch(eg.extraction_request(effective, passages))
    claims = eg.parse_claims(((ex.get('choices') or [{}])[0].get('message') or {}).get('content') or '', passages)[:40]
    pairs = eg.candidate_pairs(claims, embed([c['text'] for c in claims])) if len(claims) > 1 else []
    edges = []
    if pairs:
        lr = dispatch(eg.label_request(effective, claims, pairs))
        labels = eg.parse_labels(((lr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', len(pairs), ['supports', 'contradicts', 'neutral'])
        kept = [(p, l or 'neutral') for p, l in zip(pairs, labels) if (l or 'neutral') != 'neutral']
        contra = [p for p, l in kept if l == 'contradicts']
        causes = {}
        if contra:
            cr = dispatch(eg.cda_request(effective, claims, contra))
            causes = dict(zip(contra, eg.parse_labels(((cr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', len(contra), eg.CDA7)))
        edges = [{'source': claims[i]['id'], 'target': claims[j]['id'], 'label': l, 'cda7': causes.get((i, j)) if l == 'contradicts' else None}
                 for (i, j), l in kept]
    return {'passages': passages, 'claims': claims, 'pairs': len(pairs), 'edges': edges, 'communities': eg.communities(claims, edges)}


# ---- T1 / G2: question-conditioned structured claims ------------------------------------------------------------------------------------
STRUCT_SYSTEM = (
    "You build a question-conditioned measurement table from context passages. Do NOT answer the question and do NOT compute anything.\n"
    "Return ONE JSON object:\n"
    '{"question": {"entity": "...", "attribute": "the quantity or property asked", "unit": "...", "time": "... or null", '
    '"scope": "population, system boundary or scenario asked, or null", "conditions": "experimental/reporting conditions asked, or null", '
    '"answer_form": "single value | range | list of N items | term | true/false", '
    '"operands": [{"name": "...", "description": "entity + attribute + unit of a quantity the answer must be derived from"}]},\n'
    ' "claims": [{"passage": "P3", "entity": "...", "attribute": "...", "value": "exact value or term as written", "unit": "...", "time": "...", '
    '"scope": "...", "conditions": "...", "provenance": "reported by this work | restated from <cited work>", '
    '"operand": "name of the question operand this claim can supply, or null", '
    '"differs_from_question": ["entity" | "attribute" | "unit" | "time" | "scope" | "conditions"], '
    '"text": "one self-contained sentence that names the subject"}]}\n'
    "Rules: list operands only when the answer must be derived from more than one reported quantity, otherwise []. Include every claim that "
    "states a value or term for the asked entity and attribute or for a required operand, and the claims that could be confused with them "
    "(the same attribute for another entity, scope, time, population or condition), stating in differs_from_question how they differ "
    "([] when it matches). Copy values and terms exactly as written in the passage. Use null for fields the passage does not state. "
    "At most 30 claims.")


def structured_request(shape: dict, question: str, unit, passages: list) -> dict:
    body = copy.deepcopy(shape); body.update(temperature=0, max_tokens=8192, reasoning={'enabled': False})
    user = (f"Question: {question}\nanswer_unit: {unit}\n\nPassages:\n" +
            '\n\n'.join(f"{p['chunk_id']} [ref_id={p['ref_id']}]: {p['text']}" for p in passages) + '\n\nJSON:')
    body['messages'] = [{'role': 'system', 'content': STRUCT_SYSTEM}, {'role': 'user', 'content': user}]
    return body


def _s(v):
    if v is None:
        return None
    if isinstance(v, (list, tuple)):
        return ', '.join(str(x) for x in v) or None
    v = str(v).strip()
    return None if v.lower() in ('', 'null', 'none', 'n/a') else v


def parse_structured(content: str, passages: list) -> dict:
    data = eg._json_obj(content)
    by = {p['chunk_id']: p for p in passages}
    qs = data.get('question') if isinstance(data.get('question'), dict) else {}
    spec = {k: _s(qs.get(k)) for k in QFIELDS}
    ops = qs.get('operands') if isinstance(qs.get('operands'), list) else []
    spec['operands'] = [{'name': _s(o.get('name')), 'description': _s(o.get('description'))} for o in ops if isinstance(o, dict) and _s(o.get('name'))]
    claims = []
    for c in data.get('claims') or []:
        if not isinstance(c, dict) or str(c.get('passage')) not in by or not _s(c.get('value')):
            continue
        p = by[str(c['passage'])]
        diff = c.get('differs_from_question')
        diff = [str(x) for x in diff] if isinstance(diff, list) else ([] if not _s(diff) else [str(diff)])
        rec = {'id': f'm{len(claims) + 1}', 'chunk_id': p['chunk_id'], 'doc_id': p['ref_id'], 'operand': _s(c.get('operand')), 'differs': diff,
               'text': _s(c.get('text')) or ''}
        rec.update({k: _s(c.get(k)) for k in FIELDS})
        claims.append(rec)
        if len(claims) >= 30:
            break
    return {'question': spec, 'claims': claims}


def _claim_line(c) -> str:
    f = '; '.join(f'{k}={c[k]}' for k in FIELDS if c.get(k))
    tail = f"; supplies operand: {c['operand']}" if c.get('operand') else ''
    tail += f"; differs from question in: {', '.join(c['differs'])}" if c.get('differs') else '; matches the question'
    return f"{c['id']} [ref_id={c['doc_id']}] {f}{tail}"


def _header(spec) -> list:
    out = ['Question asks for: ' + '; '.join(f'{k}={spec[k]}' for k in QFIELDS if spec.get(k))]
    if spec.get('operands'):
        out.append('Required operands (identify each from the candidates; derive the answer only from them):')
        out += [f"  - {o['name']}: {o['description'] or ''}" for o in spec['operands']]
    return out


def render_table(st: dict) -> str:
    if not st['claims']:
        return ''
    out = ['Question-conditioned measurement table built from the context passages (the original passages above remain authoritative):']
    out += _header(st['question']) + ['Candidate measurements:'] + [f'  - {_claim_line(c)}' for c in st['claims']]
    out.append(INSTR)
    return '\n'.join(out)


SCOPED_LABELS = ['same_conflict', 'same_agree', 'distinct', 'unrelated']


def scoped_label_request(shape: dict, question: str, spec: dict, claims: list, pairs: list) -> dict:
    body = copy.deepcopy(shape); body.update(temperature=0, max_tokens=3072, reasoning={'enabled': False})
    asked = '; '.join(f'{k}={spec[k]}' for k in QFIELDS if spec.get(k))
    instr = (f"Question: {question}\nThe question asks for: {asked}\n"
             "For EACH numbered pair of claims decide their relation with respect to this question. Return one word only: "
             "same_agree (same entity, attribute, scope, time, population and conditions, compatible values), "
             "same_conflict (same entity, attribute, scope, time, population and conditions, incompatible values), "
             "distinct (they describe different entities, attributes, scopes, times, populations, conditions or measurement roles - this is "
             "NOT a contradiction), unrelated. Reply with a JSON object mapping each pair number to its word.")
    line = lambda c: '; '.join(f'{k}={c[k]}' for k in FIELDS if c.get(k))
    user = '\n'.join(f"{k}. A: {line(claims[i])} B: {line(claims[j])}" for k, (i, j) in enumerate(pairs, 1)) + '\n\nJSON:'
    body['messages'] = [{'role': 'system', 'content': instr}, {'role': 'user', 'content': user}]
    return body


def build_scoped_graph(effective: dict, question: str, st: dict, *, dispatch, embed) -> dict:
    claims = st['claims']
    texts = [c['text'] or _claim_line(c) for c in claims]
    pairs = eg.candidate_pairs(claims, embed(texts)) if len(claims) > 1 else []
    edges = []
    if pairs:
        lr = dispatch(scoped_label_request(effective, question, st['question'], claims, pairs))
        labels = eg.parse_labels(((lr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', len(pairs), SCOPED_LABELS)
        for (i, j), l in zip(pairs, labels):
            if l in ('same_agree', 'same_conflict', 'distinct'):
                edges.append({'source': claims[i]['id'], 'target': claims[j]['id'], 'label': l})
    signed = [{'source': e['source'], 'target': e['target'], 'label': {'same_agree': 'supports', 'same_conflict': 'contradicts'}.get(e['label'], 'neutral')}
              for e in edges]
    return {**st, 'pairs': len(pairs), 'edges': edges, 'communities': eg.communities(claims, signed)}


def render_scoped_graph(g: dict) -> str:
    if not g['claims']:
        return ''
    by = {c['id']: c for c in g['claims']}
    out = ['Question-conditioned claim graph of the context (communities of claims about the same measurement; the original passages above remain '
           'authoritative):'] + _header(g['question'])
    for k, grp in enumerate(g['communities'], 1):
        out.append(f'Community {k}:')
        out += [f'  - {_claim_line(by[c])}' for c in grp]
    con = [e for e in g['edges'] if e['label'] == 'same_conflict']
    dis = [e for e in g['edges'] if e['label'] == 'distinct']
    if con:
        out.append('Genuine conflicts (same measurement, incompatible values):')
        out += [f"  - {e['source']} vs {e['target']}" for e in con]
    if dis:
        out.append('Distinct measurements that must not be confused (different entity, scope, time, population, condition or role; not contradictions):')
        out += [f"  - {e['source']} vs {e['target']}" for e in dis[:15]]
    out.append(INSTR)
    return '\n'.join(out)


def with_addendum(effective: dict, text: str) -> dict:
    body = copy.deepcopy(effective)
    body['messages'][0]['content'] += '\n\n' + text
    return body
