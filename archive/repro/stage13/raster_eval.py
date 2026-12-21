"""Score raster extraction outputs against RASTER_BENCHMARK_MANIFEST.json (evaluation only).

SPEC below is a machine-readable transcription of the frozen manifest references (same numbers); it is
never given to an extractor. DePlot: series recall, spurious series, value accuracy (5% of y-span; exact
for printed labels), trend, pairwise relations, negative-control false positives. Classical: colour-series
recall, trend, pairwise ordering (pixel space), negative-control false positives.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

S = lambda **k: k  # noqa: E731
SPEC = {
    'q511': S(span=2.5, series={'Transformer': ('blue', [(45, 27.28), (61, 27.75), (125, 28.52), (211, 28.79)]),
                                'Evolved Transformer': ('red', [(48, 27.74), (64, 28.17), (131, 28.91), (222, 29.02)])},
              above=[('Evolved Transformer', 'Transformer')]),
    'P01': S(span=2.4, series={'Mean carbon intensity change': ('blue', [(1, 0.0), (100, 0.04), (500, 0.23), (1000, 0.47), (5000, 2.36)]),
                               'Coal share change': ('orange', [(1, 0.0), (100, 0.03), (500, 0.14), (1000, 0.28), (5000, 1.34)])},
             above=[('Mean carbon intensity change', 'Coal share change')]),
    'P02': S(span=43, series={'FedSmall': ('blue', [(0.05, 81), (1.0, 81)]),
                              'FedClass': ('orange', [(0.05, 64), (0.11, 73), (0.2, 76.3), (0.48, 79.5), (1.0, 87.4)]),
                              'Federated FlexTrain': ('green', [(0.05, 49), (0.11, 77), (0.2, 84), (0.48, 88.6), (1.0, 89.5)])}),
    'P03': S(span=600, exact=True, categorical=True,
             series={'Measured System Power': ('blue', [('Meena', 289), ('T5', 310), ('GPT-3', 330), ('Gshard-600B', 288), ('Switch Transformer', 245)]),
                     'Peak Chip Power': ('red', [('Meena', 450), ('T5', 450), ('GPT-3', 300), ('Gshard-600B', 450), ('Switch Transformer', 450)])}),
    'P04': S(span=170, series={'100': ('blue', [(0.07, 4), (0.41, 21), (1.0, 25), (1.4, 38), (2.8, 57), (6.9, 165)])}),
    'P05': S(span=6000, categorical=True, series={'water flow': ('blue', [('2019', 4270), ('2020', 5720), ('2021', 5480), ('2022', 5370), ('2023', 4760)])}),
    'P06': S(span=0.6, series={'Google': ('blue', [(2008, 1.21), (2021, 1.10)]), 'Facebook': ('orange', [(2016, 1.10), (2020, 1.10)]),
                               'Industry Average': ('green', [(2007, 2.5), (2020, 1.57)])}),
    'P07': S(span=60, categorical=True, series={'mean': ('blue', [('pythia-2.8B', 55.5), ('bloom-3b', 57), ('dolly-v2-3B', 57), ('RedPajama-3B', 56)])}),
    'P08': S(span=16, series={'power': ('blue', [(3, 29.8), (15, 41.7), (30, 39.0), (37, 31.9), (45, 30.1)])}),
    'P09': S(span=90, series={'0.5': ('blue', [(0, 12), (200, 44)]), '2': ('green', [(0, 16), (200, 67)]),
                              '5': ('red', [(0, 26), (145, 70)]), '15': ('yellow', [(0, 43), (30, 70)]), 'inf': ('black', [(0, 67), (18, 95)])}),
    'P10': S(span=None, rel_tol=0.05, categorical=True,
             series={'V100': ('blue', [('7B', 215), ('13B', 365), ('65B', 470)]), 'A100': ('orange', [('7B', 275), ('13B', 450), ('65B', 610)])},
             above=[('A100', 'V100')]),
}
NEGATIVES = ['N01', 'N02', 'N03', 'N04', 'N05', 'N06', 'N07']
NUM = re.compile(r'[-+]?\d[\d,]*\.?\d*(?:e[-+]?\d+)?')


def num(x):
    m = NUM.search(str(x).replace(' ', ''))
    if not m:
        return None
    try:
        return float(m.group(0).replace(',', ''))
    except ValueError:
        return None


def parse_deplot(text):
    rows = [r.strip() for r in re.split(r'<0x0A>|\n', text) if r.strip()]
    title = None
    if rows and rows[0].upper().startswith('TITLE'):
        title = rows.pop(0)
    table = [[c.strip() for c in r.split('|')] for r in rows]
    return title, table


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', str(s).casefold()).strip()


def match_name(ref, cands):
    rt = set(norm(ref).split())
    best, score = None, 0.0
    for c in cands:
        ct = set(norm(c).split())
        if not ct:
            continue
        s = len(rt & ct) / len(rt)
        if s > score:
            best, score = c, s
    return best if score >= 0.5 else None


def eval_deplot(fid, text):
    title, table = parse_deplot(text)
    data_rows = [r for r in table[1:] if len(r) >= 2 and any(num(c) is not None for c in r[1:])]
    if fid in NEGATIVES:
        return {'figure_id': fid, 'method': 'deplot', 'negative': True, 'emitted_numeric_rows': len(data_rows),
                'false_positive': len(data_rows) >= 2}
    spec = SPEC[fid]
    header = table[0] if table else []
    cols = header[1:]
    out = {'figure_id': fid, 'method': 'deplot', 'header': header, 'n_rows': len(data_rows)}
    found, values_ok, values_n, trends_ok, trends_n = {}, 0, 0, 0, 0
    for name, (_, pts) in spec['series'].items():
        col = match_name(name, cols) if len(cols) > 1 or len(spec['series']) > 1 else (cols[0] if cols else None)
        if col is None and len(spec['series']) == 1 and cols:
            col = cols[0]
        found[name] = col
        if col is None:
            continue
        ci = header.index(col)
        series = [(r[0], num(r[ci])) for r in data_rows if ci < len(r) and num(r[ci]) is not None]
        for x, y in pts:
            values_n += 1
            if spec.get('categorical'):
                hit = next((v for k, v in series if norm(x) in norm(k) or norm(k) in norm(x)), None)
            else:
                xs = [(num(k), v) for k, v in series if num(k) is not None]
                hit = min(xs, key=lambda kv: abs(kv[0] - x))[1] if xs else None
            if hit is None:
                continue
            if spec.get('exact'):
                values_ok += abs(hit - y) < 1e-9
            elif spec.get('rel_tol'):
                values_ok += abs(hit - y) <= spec['rel_tol'] * abs(y)
            else:
                values_ok += abs(hit - y) <= 0.05 * spec['span']
        if len(series) >= 2 and len(pts) >= 2 and not spec.get('categorical'):
            trends_n += 1
            ref = pts[-1][1] - pts[0][1]
            got = series[-1][1] - series[0][1]
            trends_ok += (abs(ref) < 0.03 * spec['span'] and abs(got) < 0.03 * spec['span']) or (ref * got > 0)
    rel_ok = rel_n = 0
    for a, b in spec.get('above', []):
        ca, cb = found.get(a), found.get(b)
        rel_n += 1
        if ca and cb:
            ia, ib = header.index(ca), header.index(cb)
            pairs = [(num(r[ia]), num(r[ib])) for r in data_rows if max(ia, ib) < len(r)]
            pairs = [p for p in pairs if None not in p]
            rel_ok += bool(pairs) and all(x > y for x, y in pairs)
    spurious = [c for c in cols if c not in found.values()]
    out.update(series_recall=sum(v is not None for v in found.values()) / len(spec['series']), series_found=found,
               spurious_series=spurious, values_correct=values_ok, values_total=values_n, trends_correct=trends_ok,
               trends_total=trends_n, relations_correct=rel_ok, relations_total=rel_n)
    return out


def eval_classical(fid, o):
    lines = [s for s in o.get('series', []) if 'trend' in s]
    if fid in NEGATIVES:
        return {'figure_id': fid, 'method': 'classical', 'negative': True, 'status': o.get('status'),
                'false_positive': o.get('status') == 'SERIES_FOUND'}
    spec = SPEC[fid]
    colors = {c for _, (c, _) in spec['series'].items()}
    got = {s['color_name'] for s in lines}
    trend_ok = trend_n = 0
    for name, (c, pts) in spec['series'].items():
        s = next((s for s in lines if s['color_name'] == c), None)
        if s is None or len(pts) < 2 or spec.get('categorical'):
            continue
        trend_n += 1
        ref = pts[-1][1] - pts[0][1]
        exp = 'FLAT' if abs(ref) < 0.03 * (spec['span'] or 1) else ('INCREASING' if ref > 0 else 'DECREASING')
        trend_ok += s['trend'] == exp
    rel_ok = rel_n = 0
    cmap = {n: c for n, (c, _) in spec['series'].items()}
    for a, b in spec.get('above', []):
        rel_n += 1
        for p in o.get('pairwise', []):
            pa = next((s for s in lines if (s.get('name_from_caption') or s['color_name']) == p['a']), None)
            pb = next((s for s in lines if (s.get('name_from_caption') or s['color_name']) == p['b']), None)
            if not pa or not pb:
                continue
            if (pa['color_name'], pb['color_name']) == (cmap[a], cmap[b]):
                rel_ok += p['fraction_a_above_b'] >= 0.95
            elif (pa['color_name'], pb['color_name']) == (cmap[b], cmap[a]):
                rel_ok += p['fraction_a_above_b'] <= 0.05
    return {'figure_id': fid, 'method': 'classical', 'status': o.get('status'),
            'color_series_recall': len(colors & got) / len(colors), 'spurious_color_series': sorted(got - colors),
            'named_from_caption': sum(bool(s.get('name_from_caption')) for s in lines),
            'trends_correct': trend_ok, 'trends_total': trend_n, 'relations_correct': rel_ok, 'relations_total': rel_n,
            'values': 'NOT_PRODUCED (no axis calibration)'}


def main(out):
    out = Path(out)
    rows = [json.loads(l) for l in (out / 'RASTER_EXTRACTION_RESULTS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    scored = []
    for r in rows:
        if r['method'] == 'deplot':
            s = eval_deplot(r['figure_id'], r['output_text'])
            s.update(seconds=r['seconds'], rss_gb=r.get('rss_gb'))
        else:
            s = eval_classical(r['figure_id'], r['output'])
            s.update(seconds=r['seconds'])
        scored.append(s)
    (out / 'RASTER_EVALUATION.json').write_text(json.dumps(scored, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    for s in scored:
        print({k: v for k, v in s.items() if k not in ('series_found', 'header')})


if __name__ == '__main__':
    main(sys.argv[1])
