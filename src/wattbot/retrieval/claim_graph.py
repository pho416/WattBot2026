"""Port of EviRAG's claim-graph algorithm (github.com/amethystani/evirag-bench @ 1ee7e4ab9a9ebc3cfd26c55993e27657ae93dee6, src/graph.rs, MIT)
into WattBot's answer stage, for gated multi-measurement / cross-source / comparison questions.

Faithful to graph.rs (same order, same instructions, same thresholds):
  extract_claims   - "Extract at most five atomic, checkable scientific claims supported by this passage. Return a JSON array of strings only."
                     per passage, with provenance (passage -> chunk -> ref_id); fallback = sentence split (graph.rs sentence_claims).
  build_edges      - embedding cosine gate >= 0.35 over the EXTRACTED claims, pairs from the same chunk skipped; three-way label with the
                     graph.rs instruction (incl. "Use contradicts only for incompatible claims about comparable outcomes"); neutral dropped;
                     CDA-7 cause only for contradictions, with the graph.rs instruction and vocabulary.
  communities      - signed Louvain (signed modularity, local node moves, aggregation), ported line by line from graph.rs.
Adaptations, with reasons:
  - batching: graph.rs issues one LLM call per passage, per candidate pair and per contradiction (O(passages + pairs)); here each stage's
    instructions are applied to all items in ONE call (<= 3 calls per question) - identical semantics, far lower cost;
  - question conditioning: only the context passages most related to the question are graphed (WattBot contexts have ~77 passages);
  - reasoning disabled for the three graph calls (graph.rs runs its model with thinking disabled); with thinking on, the batched calls
    exhausted max_tokens and returned empty content (observed in the smoke test);
  - embeddings: WattBot's hash-verified local Jina v3 encoder (graph.rs uses Ollama all-minilm; not installed, and a second encoder is not needed);
  - generation: instead of graph.rs's multi-view synthesis, the communities, claims (with provenance) and contradiction causes are rendered for ONE
    exact WattBot answer; the original passages stay in the request (no lossy replacement).
"""
from __future__ import annotations

import copy
import json
import math
import re

CDA7 = ['methodological', 'population', 'temporal', 'operational', 'statistical', 'theoretical', 'replication']
COSINE_THRESHOLD = 0.35
_BLOCK = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)[^\]]*\](.*?)(?=\[ref_id=|\n\nReturn STRICT JSON|\Z)', re.S)
_STOP = set('the a an of and or to in for on with by from as at is are was were be this that what which how many much does did its their than'.split())
_GATE = re.compile(r"(?i)\b(two (?:documents|papers|studies|reports|sources|estimates|values)|differ|disagree|discrepan|compared? (?:to|with)|ratio|"
                   r"how many times|times (?:more|less|larger|higher|greater|smaller)|difference|by how (?:much|many)|combined|in total|altogether|"
                   r"reconcil|another (?:study|paper|report)|one (?:study|paper|report|estimate)|using .{0,80}\b(?:and|from)\b.{0,80}\b(?:estimate|calculate|compute)|"
                   r"equivalent to|per (?:query|request|token|household)|convert)\b")


def applies(question: str, unit) -> bool:
    """Frozen runtime gate (gold-free)."""
    return bool(_GATE.search(question or '')) or str(unit or '').strip().lower() in ('multiplier', 'ratio', 'times', 'x')


def _toks(s):
    return {t for t in re.findall(r'[a-z0-9][a-z0-9.\-]*', (s or '').lower()) if t not in _STOP and len(t) > 1}


def select_passages(request: dict, question: str, k: int = 10, max_chars: int = 1500, boost=()) -> list:
    msg = request['messages'][1]['content']
    body = msg.split('Context:', 1)[1] if 'Context:' in msg else msg
    q = _toks(question); scored = []
    for i, m in enumerate(_BLOCK.finditer(body)):
        text = m.group(2).strip().replace('\n---', '').strip()
        if text:
            nt = re.sub(r'\s+', ' ', text.replace(' | ', ' ')).lower()
            forced = 100 if any(b and b[:100] in nt for b in boost) else 0          # newly retrieved role evidence enters the graph
            scored.append((forced + len(q & _toks(text)) + (0.5 if re.search(r'\d', text) else 0), i, m.group(1), text[:max_chars]))
    keep = sorted(sorted(scored, key=lambda x: -x[0])[:k], key=lambda x: x[1])
    return [{'chunk_id': f'P{n + 1}', 'ref_id': ref, 'text': text} for n, (_, _, ref, text) in enumerate(keep)]


# ---- graph.rs helpers ------------------------------------------------------------------------------------------------------------------
def json_array(text: str):
    m = re.search(r'\[.*\]', text or '', re.S)
    try:
        v = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    return [str(x) for x in v] if isinstance(v, list) else None


def sentence_claims(text: str) -> list:
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20][:5]


def _json_obj(text: str) -> dict:
    m = re.search(r'\{.*\}', text or '', re.S)
    try:
        v = json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


def first_label(text: str, labels) -> str | None:
    low = (text or '').lower()
    hits = [(low.find(l), l) for l in labels if l in low]
    return min(hits)[1] if hits else None


# ---- stage 1: claims (graph.rs extract_claims, batched) --------------------------------------------------------------------------------
def extraction_request(shape: dict, passages: list) -> dict:
    body = copy.deepcopy(shape); body.update(temperature=0, max_tokens=6144, reasoning={'enabled': False})
    instr = ("For EACH passage below: Extract at most five atomic, checkable scientific claims supported by this passage. "
             "Return a JSON object that maps each passage id (P1, P2, ...) to a JSON array of strings only.")
    body['messages'] = [{'role': 'system', 'content': instr},
                        {'role': 'user', 'content': '\n\n'.join(f"{p['chunk_id']}: {p['text']}" for p in passages) + '\n\nJSON:'}]
    return body


def parse_claims(content: str, passages: list) -> list:
    data = _json_obj(content); claims = []
    for p in passages:
        items = data.get(p['chunk_id'])
        items = [str(x) for x in items] if isinstance(items, list) and items else sentence_claims(p['text'])
        seen = set()
        for t in items:
            if t.strip() and t.strip().lower() not in seen:
                seen.add(t.strip().lower())
                claims.append({'id': f'c{len(claims)}', 'text': t.strip(), 'chunk_id': p['chunk_id'], 'doc_id': p['ref_id']})
    return claims


# ---- stage 2: candidate pairs (graph.rs cosine gate) -----------------------------------------------------------------------------------
def candidate_pairs(claims: list, vectors: list, threshold: float = COSINE_THRESHOLD, max_pairs: int = 40) -> list:
    def unit(v):
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]
    vs = [unit(v) for v in vectors]; out = []
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            if claims[i]['chunk_id'] and claims[i]['chunk_id'] == claims[j]['chunk_id']:
                continue                                                   # graph.rs: same chunk skipped
            cos = sum(a * b for a, b in zip(vs[i], vs[j]))
            if cos >= threshold:
                out.append((cos, i, j))
    return [(i, j) for _, i, j in sorted(out, reverse=True)[:max_pairs]]


# ---- stage 3: relations + CDA-7 (graph.rs build_edges, batched) -------------------------------------------------------------------------
def label_request(shape: dict, claims: list, pairs: list) -> dict:
    body = copy.deepcopy(shape); body.update(temperature=0, max_tokens=3072, reasoning={'enabled': False})
    instr = ("For EACH numbered pair: Compare these scientific claims. Return one word only: supports, contradicts, or neutral. "
             "Use contradicts only for incompatible claims about comparable outcomes. Reply with a JSON object mapping each pair number to its word.")
    user = '\n'.join(f"{k}. A: {claims[i]['text']} B: {claims[j]['text']}" for k, (i, j) in enumerate(pairs, 1)) + '\n\nJSON:'
    body['messages'] = [{'role': 'system', 'content': instr}, {'role': 'user', 'content': user}]
    return body


def cda_request(shape: dict, claims: list, pairs: list) -> dict:
    body = copy.deepcopy(shape); body.update(temperature=0, max_tokens=1536, reasoning={'enabled': False})
    instr = ("For EACH numbered pair: Choose the main reason these scientific claims disagree. Return one word only: " + ', '.join(CDA7) +
             ". Reply with a JSON object mapping each pair number to its word.")
    user = '\n'.join(f"{k}. A: {claims[i]['text']} B: {claims[j]['text']}" for k, (i, j) in enumerate(pairs, 1)) + '\n\nJSON:'
    body['messages'] = [{'role': 'system', 'content': instr}, {'role': 'user', 'content': user}]
    return body


def parse_labels(content: str, n: int, labels) -> list:
    data = _json_obj(content)
    return [first_label(str(data.get(str(k), data.get(k, ''))), labels) for k in range(1, n + 1)]


# ---- stage 4: signed Louvain (graph.rs communities / SignedGraph, ported) ---------------------------------------------------------------
class _SignedGraph:
    def __init__(self, positive, negative, members):
        self.positive, self.negative, self.members = positive, negative, members

    def modularity(self, partition):
        n = len(partition)
        kp = [sum(self.positive[i]) for i in range(n)]; kn = [sum(self.negative[i]) for i in range(n)]
        mp, mn = sum(kp), sum(kn)
        if mp + mn == 0:
            return 0.0
        s = 0.0
        for i in range(n):
            for j in range(n):
                if partition[i] != partition[j]:
                    continue
                s += self.positive[i][j] - self.negative[i][j]
                if mp > 0: s -= kp[i] * kp[j] / mp
                if mn > 0: s += kn[i] * kn[j] / mn
        return s / (mp + mn)

    def move_phase(self):
        n = len(self.members); partition = list(range(n))
        kp = [sum(self.positive[i]) for i in range(n)]; kn = [sum(self.negative[i]) for i in range(n)]
        mp, mn = sum(kp), sum(kn)
        if mp + mn == 0:
            return partition
        for _ in range(max(n * 4, 1)):
            moved = False
            for node in range(n):
                original = partition[node]; best = original; best_gain = 0.0; stats = {}
                for j in range(n):
                    st = stats.setdefault(partition[j], [0.0, 0.0, 0.0, 0.0])   # pos_degree, neg_degree, pos_links, neg_links
                    st[0] += kp[j]; st[1] += kn[j]
                    if j != node:
                        st[2] += self.positive[node][j]; st[3] += self.negative[node][j]
                source = stats[original]
                for cand in sorted(set(stats) | {n + node}):
                    if cand == original:
                        continue
                    target = stats.get(cand, [0.0, 0.0, 0.0, 0.0])
                    edge_gain = 2.0 * (target[2] - source[2] - target[3] + source[3])
                    pos_gain = -((source[0] - kp[node]) ** 2 + (target[0] + kp[node]) ** 2 - source[0] ** 2 - target[0] ** 2) / mp if mp > 0 else 0.0
                    neg_gain = ((source[1] - kn[node]) ** 2 + (target[1] + kn[node]) ** 2 - source[1] ** 2 - target[1] ** 2) / mn if mn > 0 else 0.0
                    gain = (edge_gain + pos_gain + neg_gain) / (mp + mn)
                    if gain > best_gain + 1e-10:
                        best, best_gain = cand, gain
                partition[node] = best; moved |= best != original
            if not moved:
                break
        return partition

    def aggregate(self, partition):
        labels = sorted(set(partition)); pos = {l: i for i, l in enumerate(labels)}; n = len(labels)
        nxt = _SignedGraph([[0.0] * n for _ in range(n)], [[0.0] * n for _ in range(n)], [[] for _ in range(n)])
        for i, li in enumerate(partition):
            a = pos[li]; nxt.members[a].extend(self.members[i])
            for j, lj in enumerate(partition):
                b = pos[lj]; nxt.positive[a][b] += self.positive[i][j]; nxt.negative[a][b] += self.negative[i][j]
        return nxt


def communities(claims: list, edges: list) -> list:
    n = len(claims)
    if n == 0:
        return []
    ids = {c['id']: i for i, c in enumerate(claims)}
    g = _SignedGraph([[0.0] * n for _ in range(n)], [[0.0] * n for _ in range(n)], [[i] for i in range(n)])
    for e in edges:
        i, j = ids.get(e['source']), ids.get(e['target'])
        if i is None or j is None or i == j:
            continue
        layer = g.positive if e['label'] == 'supports' else g.negative if e['label'] == 'contradicts' else None
        if layer is None:
            continue
        layer[i][j] += 1.0; layer[j][i] += 1.0
    for _ in range(n):
        part = g.move_phase()
        if len(set(part)) == len(g.members):
            break
        g = g.aggregate(part)
    groups = [[claims[i]['id'] for i in members] for members in g.members]
    groups.sort(key=lambda grp: min(ids[c] for c in grp))
    return groups


# ---- orchestration + graph-informed exact-answer request -------------------------------------------------------------------------------
def build_graph(effective: dict, question: str, *, dispatch, embed, boost=()) -> dict:
    passages = select_passages(effective, question, boost=boost)
    ex = dispatch(extraction_request(effective, passages))
    claims = parse_claims(((ex.get('choices') or [{}])[0].get('message') or {}).get('content') or '', passages)[:40]
    pairs = candidate_pairs(claims, embed([c['text'] for c in claims])) if len(claims) > 1 else []
    edges = []
    if pairs:
        lr = dispatch(label_request(effective, claims, pairs))
        labels = parse_labels(((lr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', len(pairs), ['supports', 'contradicts', 'neutral'])
        kept = [(p, l or 'neutral') for p, l in zip(pairs, labels) if (l or 'neutral') != 'neutral']
        contra = [p for p, l in kept if l == 'contradicts']
        causes = {}
        if contra:
            cr = dispatch(cda_request(effective, claims, contra))
            causes = dict(zip(contra, parse_labels(((cr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', len(contra), CDA7)))
        edges = [{'source': claims[i]['id'], 'target': claims[j]['id'], 'label': l, 'cda7': causes.get((i, j)) if l == 'contradicts' else None}
                 for (i, j), l in kept]
    return {'passages': passages, 'claims': claims, 'pairs': len(pairs), 'edges': edges, 'communities': communities(claims, edges)}


def render(graph: dict) -> str:
    if not graph['claims']:
        return ''
    by = {c['id']: c for c in graph['claims']}
    out = ['EviRAG claim graph of the context (signed communities of claims; the original passages above remain authoritative):']
    for k, grp in enumerate(graph['communities'], 1):
        out.append(f'Community {k}:')
        out += [f"  - {cid} [ref_id={by[cid]['doc_id']}] {by[cid]['text']}" for cid in grp]
    con = [e for e in graph['edges'] if e['label'] == 'contradicts']
    if con:
        out.append('Contradictions (cause):')
        out += [f"  - {e['source']} vs {e['target']} ({e['cda7'] or 'unattributed'})" for e in con]
    out.append("Answer with ONE exact value or term: choose the claim whose entity, scope, time and statistical role match the question; when claims "
               "conflict, use the cause to decide which one the question asks for; cite the source that reports the chosen claim.")
    return '\n'.join(out)
