"""Graph-lite: question-conditioned adaptation of EviRAG's claim graph (evirag-bench@1ee7e4a src/graph.rs, MIT).

graph.rs does: per-chunk claim extraction ("Extract at most five atomic, checkable scientific claims ... JSON array"), cosine-gated pairs
(threshold 0.35, pairs from the same chunk skipped), a 3-way label per pair ("supports, contradicts, or neutral. Use contradicts only for incompatible
claims about comparable outcomes"), and a CDA-7 cause for each contradiction. Here, for gated questions only:
  1. deterministic passage selection from the EXISTING context (no new retrieval): the passages most related to the question;
  2. ONE batched LLM call extracts atomic claims with provenance (passage id -> ref_id) and labels claim pairs that measure comparable quantities;
  3. deterministic validation: claims with unknown passage ids are dropped; edges between claims of the same passage are dropped (as graph.rs);
     edges must pass a lexical similarity gate (token Jaccard, the stand-in for graph.rs's embedding cosine); labels/causes are parsed against the
     fixed vocabularies;
  4. the validated graph is rendered and appended to the system message of the UNCHANGED production request (original evidence preserved).
"""
from __future__ import annotations

import copy
import json
import re

CDA7 = ('methodological', 'population', 'temporal', 'operational', 'statistical', 'theoretical', 'replication')
LABELS = ('supports', 'contradicts', 'neutral')
_GATE = re.compile(r"(?i)\b(two (?:documents|papers|studies|reports|sources|estimates|values)|differ|disagree|discrepan|compared? (?:to|with)|ratio|"
                   r"how many times|times (?:more|less|larger|higher|greater|smaller)|difference|by how (?:much|many)|combined|in total|altogether|"
                   r"reconcil|another (?:study|paper|report)|one (?:study|paper|report|estimate)|using .{0,80}\b(?:and|from)\b.{0,80}\b(?:estimate|calculate|compute)|"
                   r"equivalent to|per (?:query|request|token|household)|convert)\b")
_BLOCK = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)[^\]]*\](.*?)(?=\[ref_id=|\n\nReturn STRICT JSON|\Z)', re.S)
_STOP = set('the a an of and or to in for on with by from as at is are was were be this that what which how many much does did its their than'.split())
SYSTEM = (
    "You build an evidence graph for the question below. From the numbered passages: (1) extract the atomic, checkable claims that are relevant to "
    "the question (at most 5 per passage, at most 24 in total), each with id (c1, c2, ...), passage (the passage number, e.g. P3), text, value, unit, "
    "entity, scope, time; (2) compare claims that measure comparable quantities and label each compared pair supports, contradicts or neutral. Use "
    "contradicts only for incompatible claims about comparable outcomes, and give its main cause, one of: " + ', '.join(CDA7) + ". "
    'Do not answer the question. Reply with JSON only: {"claims": [...], "edges": [{"a": "c1", "b": "c2", "label": "...", "cause": "..."}]}')


def applies(question: str, unit) -> bool:
    return bool(_GATE.search(question or '')) or str(unit or '').strip().lower() in ('multiplier', 'ratio', 'times', 'x')


def _toks(s: str) -> set:
    return {t for t in re.findall(r'[a-z0-9][a-z0-9.\-]*', (s or '').lower()) if t not in _STOP and len(t) > 1}


def select_passages(request: dict, question: str, k: int = 14, max_chars: int = 1600) -> list:
    """[(passage_no, ref_id, text)] - the k context passages with the highest question-term overlap (numbers preferred), in context order."""
    msg = request['messages'][1]['content']
    body = msg.split('Context:', 1)[1] if 'Context:' in msg else msg
    q = _toks(question)
    blocks = [(m.group(1), m.group(2).strip().replace('\n---', '').strip()) for m in _BLOCK.finditer(body)]
    scored = []
    for i, (ref, text) in enumerate(blocks):
        if not text:
            continue
        s = len(q & _toks(text)) + (0.5 if re.search(r'\d', text) else 0)
        scored.append((s, i, ref, text[:max_chars]))
    keep = sorted(sorted(scored, key=lambda x: -x[0])[:k], key=lambda x: x[1])
    return [(n + 1, ref, text) for n, (_, _, ref, text) in enumerate(keep)]


def build_graph_request(m1_request: dict, question: str, passages: list) -> dict:
    body = copy.deepcopy(m1_request)
    body.update(temperature=0, max_tokens=4096)
    user = f"Question: {question}\n\nPassages:\n" + '\n\n'.join(f"P{n} [ref_id={ref}]: {text}" for n, ref, text in passages) + "\n\nJSON:"
    body['messages'] = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]
    return body


def parse_graph(content: str, passages: list, jaccard_gate: float = 0.12) -> dict:
    """Validate provenance, same-passage rule, similarity gate and label vocabularies. Never raises on bad model output."""
    pmap = {f'P{n}': ref for n, ref, _ in passages}
    m = re.search(r'\{.*\}', content or '', re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    claims, dropped = {}, 0
    for c in data.get('claims') or []:
        if not isinstance(c, dict): dropped += 1; continue
        pid = str(c.get('passage', '')).strip().upper()
        pid = pid if pid.startswith('P') else 'P' + pid
        cid = str(c.get('id', '')).strip()
        if pid not in pmap or not cid or not str(c.get('text', '')).strip():
            dropped += 1; continue
        claims[cid] = {**{k: str(c.get(k, '') or '') for k in ('text', 'value', 'unit', 'entity', 'scope', 'time')}, 'passage': pid, 'ref_id': pmap[pid]}
    edges, rejected = [], 0
    for e in data.get('edges') or []:
        if not isinstance(e, dict): rejected += 1; continue
        a, b = str(e.get('a', '')), str(e.get('b', ''))
        label = str(e.get('label', '')).strip().lower()
        if a not in claims or b not in claims or a == b or label not in LABELS or label == 'neutral':
            rejected += 1; continue
        if claims[a]['passage'] == claims[b]['passage']:
            rejected += 1; continue                                        # graph.rs: pairs from the same chunk are not compared
        ta, tb = _toks(claims[a]['text'] + ' ' + claims[a]['entity']), _toks(claims[b]['text'] + ' ' + claims[b]['entity'])
        if not ta or not tb or len(ta & tb) / len(ta | tb) < jaccard_gate:
            rejected += 1; continue                                        # similarity gate (stand-in for graph.rs cosine >= 0.35)
        cause = str(e.get('cause', '')).strip().lower()
        edges.append({'a': a, 'b': b, 'label': label, 'cause': cause if (label == 'contradicts' and cause in CDA7) else None})
    return {'claims': claims, 'edges': edges, 'dropped_claims': dropped, 'rejected_edges': rejected}


def render_graph(g: dict) -> str:
    if not g['claims']:
        return ''
    lines = ['Evidence graph built from the context passages (claims keep their source; the original passages remain authoritative):']
    for cid, c in g['claims'].items():
        meta = ', '.join(f'{k}: {c[k]}' for k in ('value', 'unit', 'entity', 'scope', 'time') if c[k])
        lines.append(f"- {cid} [ref_id={c['ref_id']}] {c['text']}" + (f' ({meta})' if meta else ''))
    for e in g['edges']:
        lines.append(f"- {e['a']} {e['label']} {e['b']}" + (f" (cause: {e['cause']})" if e['cause'] else ''))
    lines.append('Use the graph to choose the claim that matches the question\'s entity, scope, time and statistical role; when claims contradict, '
                 'use the cause to decide which one the question asks for; cite the source that reports the chosen value.')
    return '\n'.join(lines)


def graph_informed_request(effective: dict, rendered: str) -> dict:
    out = copy.deepcopy(effective)
    out['messages'][0]['content'] += '\n\n' + rendered                  # user message (all original evidence) untouched
    return out
