"""Stage 13A family L: lexical scoring audit over the authenticated FTS5 sidecar (offline).

1. Re-implements SQLite FTS5 bm25() (k1=1.2, b=0.75 hard-coded; idf=ln((N-n+0.5)/(n+0.5)), floored) over a
   unicode61-like tokenisation, and VALIDATES it against SQLite's own ranking before any variant is trusted.
2. Pre-declared variants (published defaults; no tuning): BM25L and BM25+ (Lv & Zhai 2011; formulas as in
   bm25s 0.3.16 / Kamphuis et al. ECIR 2020, delta=0.5 = bm25s default), plus a labelled b-sensitivity
   (b in {0.75, 0.5, 0.25}) that is reported, never selected on q222.
3. Metrics on the frozen manifest (judged questions): pipeline-faithful per-query top-D membership
   (D in 16/32/64/96) and the RRF-aggregated rank of the first judged node (as aggregate_query_rankings).
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.retrieval.dense_preserving import fts5_or_query, scientific_query_tokens  # noqa: E402

FTS = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite'
TOK = re.compile(r'[^\W_]+', re.UNICODE)
DEPTHS = (16, 32, 64, 96)
VARIANTS = {  # name: (formula, k1, b, delta)
    'FTS5_bm25_reimpl': ('robertson_fts5', 1.2, 0.75, None),
    'BM25L_default': ('bm25l', 1.2, 0.75, 0.5),
    'BM25plus_default': ('bm25plus', 1.2, 0.75, 0.5),
    'sens_b0.50': ('robertson_fts5', 1.2, 0.50, None),
    'sens_b0.25': ('robertson_fts5', 1.2, 0.25, None),
}


def tokenize(text):
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return TOK.findall(text)


class Index:
    def __init__(self, db):
        rows = db.execute('SELECT node_id, document_id, kind, text FROM node_fts').fetchall()
        self.ids = [r[0] for r in rows]
        self.meta = {r[0]: (r[1], r[2]) for r in rows}
        self.toks = [tokenize(r[3]) for r in rows]
        self.len = np.array([len(t) for t in self.toks], dtype=float)
        self.avg = float(self.len.mean())
        self.N = len(rows)
        self.post = defaultdict(dict)
        for i, toks in enumerate(self.toks):
            for t, c in Counter(toks).items():
                self.post[t][i] = c
        self.row = {n: i for i, n in enumerate(self.ids)}

    def phrase_tf(self, phrase):
        parts = tokenize(phrase)
        if not parts:
            return {}
        if len(parts) == 1:
            return dict(self.post.get(parts[0], {}))
        docs = set(self.post.get(parts[0], {}))
        for p in parts[1:]:
            docs &= set(self.post.get(p, {}))
        out = {}
        k = len(parts)
        for d in docs:
            toks = self.toks[d]
            c = sum(toks[i:i + k] == parts for i in range(len(toks) - k + 1))
            if c:
                out[d] = c
        return out

    def score(self, query, variant, *, explain=None):
        formula, k1, b, delta = VARIANTS[variant]
        phrases = scientific_query_tokens(query)  # the exact phrase list fts5_or_query() emits (duplicates kept)
        total = np.zeros(self.N)
        contrib = {}
        for ph in phrases:
            tf = self.phrase_tf(ph)
            n = len(tf)
            if not n:
                continue
            if formula == 'robertson_fts5':
                idf = math.log((self.N - n + 0.5) / (n + 0.5))
                idf = idf if idf > 0 else 1e-6
            elif formula == 'bm25l':
                idf = math.log((self.N + 1) / (n + 0.5))
            else:
                idf = math.log((self.N + 1) / n)
            docs = np.fromiter(tf.keys(), dtype=int)
            f = np.fromiter(tf.values(), dtype=float)
            norm = 1 - b + b * self.len[docs] / self.avg
            if formula == 'robertson_fts5':
                s = idf * f * (k1 + 1) / (f + k1 * norm)
            elif formula == 'bm25l':
                c = f / norm
                s = idf * (k1 + 1) * (c + delta) / (k1 + c + delta)
            else:
                s = idf * ((k1 + 1) * f / (k1 * norm + f) + delta)
            total[docs] += s
            if explain is not None:
                for d in explain:
                    i = self.row[d]
                    if i in tf:
                        contrib.setdefault(d, []).append({'phrase': ph, 'df': n, 'tf': tf[i], 'idf': round(idf, 4),
                                                          'score': round(float(s[np.where(docs == i)[0][0]]), 4)})
        order = np.lexsort((np.array(self.ids, dtype=object).astype(str), -total))
        ranked = [self.ids[i] for i in order if total[i] > 0]
        return ranked, total, contrib


def sqlite_rank(db, query, depth=None):
    sql = 'SELECT node_id FROM node_fts WHERE node_fts MATCH ? ORDER BY bm25(node_fts), node_id'
    rows = db.execute(sql + (f' LIMIT {int(depth)}' if depth else ''), (fts5_or_query(query),)).fetchall()
    return [r[0] for r in rows]


def rrf(lists):
    s = defaultdict(float)
    for lst in lists:
        for r, n in enumerate(lst, 1):
            s[n] += 1 / (60 + r)
    return sorted(s, key=lambda k: (-s[k], k))


def main(out):
    out = Path(out)
    manifest = json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))
    db = sqlite3.connect(f'file:{FTS.as_posix()}?mode=ro', uri=True)
    idx = Index(db)
    judged = [q for q in manifest['questions'] if q['answer_node_groups']]
    # ---- 1. validation of the re-implementation against SQLite FTS5
    agree, total_q, top16_exact = [], 0, 0
    for item in judged:
        for qtext in item['planner']['queries']:
            mine = idx.score(qtext, 'FTS5_bm25_reimpl')[0][:96]
            ref = sqlite_rank(db, qtext, 96)
            total_q += 1
            agree.append(len(set(mine) & set(ref)) / max(1, len(ref)))
            top16_exact += mine[:16] == ref[:16]
    validation = {'queries': total_q, 'mean_top96_set_overlap': round(float(np.mean(agree)), 4),
                  'min_top96_set_overlap': round(float(np.min(agree)), 4),
                  'exact_top16_order_matches': top16_exact}
    # ---- node length statistics
    lens = idx.len
    stats = {'nodes': idx.N, 'avg_tokens': round(idx.avg, 1),
             'percentiles': {p: float(np.percentile(lens, p)) for p in (10, 25, 50, 75, 90, 95, 99)},
             'by_kind': {k: round(float(np.mean([lens[idx.row[n]] for n in idx.ids if idx.meta[n][1] == k])), 1)
                         for k in ('sentence', 'paragraph')},
             'judged_node_median_tokens': float(np.median([lens[idx.row[n]] for q in judged for g in q['answer_node_groups']
                                                           for n in g if n in idx.row]))}
    # ---- 2. variant metrics
    rows = []
    for variant in VARIANTS:
        for item in judged:
            nodes = {n for g in item['answer_node_groups'] for n in g}
            per_query = [idx.score(q, variant)[0] for q in item['planner']['queries']]
            agg = rrf([lst[:96] for lst in per_query])
            first = min((agg.index(n) + 1 for n in nodes if n in agg), default=None)
            best_query_rank = min((lst.index(n) + 1 for lst in per_query for n in nodes if n in lst), default=None)
            row = {'variant': variant, 'question_id': item['question_id'], 'role': item['role'],
                   'table_evidence': item['table_evidence'], 'best_single_query_rank': best_query_rank,
                   'first_judged_rank_rrf_agg_top96': first,
                   'reciprocal_rank_agg': round(1 / first, 4) if first else 0.0}
            for d in DEPTHS:
                row[f'judged_in_raw_top{d}'] = any(n in lst[:d] for lst in per_query for n in nodes)
            rows.append(row)
    with (out / 'LEXICAL_RANKING_ABLATION.csv').open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for variant in VARIANTS:
        rs = [r for r in rows if r['variant'] == variant]
        for subset, cond in (('all_judged', lambda r: True), ('independent', lambda r: r['role'] == 'independent'),
                             ('table', lambda r: r['table_evidence'])):
            sel = [r for r in rs if cond(r)]
            summary.setdefault(variant, {})[subset] = {
                'n': len(sel), **{f'recall@{d}': round(sum(r[f'judged_in_raw_top{d}'] for r in sel) / len(sel), 3) for d in DEPTHS},
                'MRR_agg_top96': round(sum(r['reciprocal_rank_agg'] for r in sel) / len(sel), 4)}
    # ---- 3. q222 term decomposition (actual SQLite ranks + re-implementation contributions)
    q222 = next(q for q in manifest['questions'] if q['question_id'] == 'q222')
    target = 'gao2025:sec21:p44:s275'
    trace = []
    for qtext in q222['planner']['queries']:
        ranked, total, contrib = idx.score(qtext, 'FTS5_bm25_reimpl', explain=None)
        top = ranked[:16]
        _, _, contrib = idx.score(qtext, 'FTS5_bm25_reimpl', explain=[target] + top[:3])
        sq = sqlite_rank(db, qtext)
        trace.append({'query': qtext, 'fts5_expression': fts5_or_query(qtext), 'sqlite_rank_of_target': sq.index(target) + 1 if target in sq else None,
                      'reimpl_rank_of_target': ranked.index(target) + 1 if target in ranked else None,
                      'target_tokens': int(idx.len[idx.row[target]]), 'avg_tokens': round(idx.avg, 1),
                      'target_length_norm_factor_b075': round(1 - .75 + .75 * idx.len[idx.row[target]] / idx.avg, 3),
                      'target_score': round(float(total[idx.row[target]]), 4), 'rank16_score': round(float(total[idx.row[top[-1]]]), 4),
                      'target_contributions': contrib.get(target, []),
                      'top3': [{'node_id': n, 'tokens': int(idx.len[idx.row[n]]), 'score': round(float(total[idx.row[n]]), 4),
                                'contributions': contrib.get(n, [])} for n in top[:3]],
                      'variant_ranks_of_target': {v: (idx.score(qtext, v)[0].index(target) + 1) for v in VARIANTS}})
    (out / 'LEXICAL_AUDIT.json').write_text(json.dumps({'validation_vs_sqlite': validation, 'node_length_stats': stats,
                                                       'variant_summary': summary, 'q222_term_trace': trace},
                                                      indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'validation': validation, 'summary': summary}, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
