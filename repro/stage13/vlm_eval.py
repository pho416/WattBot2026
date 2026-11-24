"""Score SmolVLM outputs (A classification, B structure, C qualitative, D numeric) + trend-scorer reversal audit.

References: RASTER_CLASSIFICATION_SET.json (A) and transcriptions of RASTER_BENCHMARK_MANIFEST.json (B, C below;
D reuses raster_eval.SPEC). Evaluation only; nothing here is shown to a model.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.stage13.raster_eval import SPEC, eval_deplot, match_name, norm, num, parse_deplot  # noqa: E402

SUPPORTED = {'line', 'bar', 'line+bar', 'bar+line'}
# B: left-y title keywords (any), log flags, right axis presence, series -> colour
REF_B = {
    'q511': (['bleu'], (False, False), False, {'Transformer': 'blue', 'Evolved Transformer': 'red'}),
    'P01': (['relative', 'change'], (True, False), False, {'Mean carbon intensity change': 'blue', 'Coal share change': 'orange'}),
    'P02': (['accuracy'], (False, False), False, {'FedSmall': 'blue', 'FedClass': 'orange', 'Federated FlexTrain': 'green'}),
    'P03': (['power', 'watts'], (False, False), False, {'Measured System Power': 'blue', 'Peak Chip Power': 'red'}),
    'P04': (['gpu', 'consumption'], (False, False), False, {'100 passes': 'blue'}),
    'P05': (['water', 'flow'], (False, False), True, {'water flow': 'blue'}),
    'P06': (['pue', 'usage', 'effectiveness'], (False, False), True, {'Google': 'blue', 'Facebook': 'orange', 'Industry Average': 'green'}),
    'P07': (['gpu', 'consumption'], (False, False), False, {'mean': 'blue'}),
    'P08': (['power'], (False, False), False, {'power': 'blue'}),
    'P09': (['accuracy'], (False, False), False, {'0.5': 'blue', '2': 'green', '5': 'red', '15': 'yellow', 'inf': 'black'}),
    'P10': (['energy'], (False, True), False, {'V100': 'blue', 'A100': 'orange'}),
}
# C: trends per series (None = not scored), highest series, crossing (None = not scored)
REF_C = {
    'q511': ({'Transformer': 'increasing', 'Evolved Transformer': 'increasing'}, 'Evolved Transformer', 'no'),
    'P01': ({'Mean carbon intensity change': 'increasing', 'Coal share change': 'increasing'}, 'Mean carbon intensity change', 'no'),
    'P02': ({'FedSmall': 'flat', 'FedClass': 'increasing', 'Federated FlexTrain': 'increasing'}, 'Federated FlexTrain', 'yes'),
    'P03': ({}, 'Peak Chip Power', 'yes'),
    'P04': ({'*': 'increasing'}, None, None),
    'P05': ({'*': 'mixed'}, None, None),
    'P06': ({'Google': 'decreasing', 'Facebook': 'flat', 'Industry Average': 'decreasing'}, 'Industry Average', None),
    'P07': ({'*': 'flat'}, None, None),
    'P08': ({'*': 'mixed'}, None, None),
    'P09': ({'0.5': 'increasing', '2': 'increasing', '5': 'increasing', '15': 'increasing', 'inf': 'increasing'}, 'inf', None),
    'P10': ({'V100': 'increasing', 'A100': 'increasing'}, 'A100', 'no'),
}
COLOURS = ['red', 'orange', 'yellow', 'green', 'blue', 'purple', 'black', 'gray', 'grey', 'pink', 'brown', 'cyan', 'teal']


def field(text, key):
    m = re.search(rf'(?im)^\W*{key}\s*:\s*(.+)$', text) or re.search(rf'(?i){key}\s*:\s*([^;\n]+)', text)
    return m.group(1).strip() if m else None


def yes(v):
    return bool(v) and v.strip().lower().startswith('yes')


# ---------------- A
def parse_a(text):
    chart = field(text, 'CHART')
    typ = (field(text, 'TYPE') or '').lower().split(';')[0].strip()
    is_chart = yes(chart) if chart is not None else None
    echoed = ',' in typ or ' or ' in typ  # model copied the option list instead of choosing one type
    if echoed:
        typ = 'ECHOED_OPTIONS'
    pred = ('non_chart' if is_chart is False else 'chart_type_unparsed' if echoed else
            'chart_supported' if typ in SUPPORTED else 'chart_unsupported')
    if is_chart is None:
        pred = 'unparsed'
    return {'pred': pred, 'type': typ, 'dual': yes(field(text, 'DUAL_Y_AXIS')), 'log': yes(field(text, 'LOG_AXIS')),
            'legend': yes(field(text, 'LEGEND'))}


def score_a(recs, cset):
    labels = ['non_chart', 'chart_unsupported', 'chart_supported']
    conf = {t: Counter() for t in labels}
    flags = Counter()
    per = []
    for r in recs:
        ref = cset[r['figure_id']]
        p = parse_a(r['output_text'])
        conf[ref['class']][p['pred']] += 1
        if ref['class'] != 'non_chart':
            for f, key in (('dual_axis', 'dual'), ('log_axis', 'log')):
                truth = f in ref['flags']
                flags[f'{f}_tp'] += truth and p[key]
                flags[f'{f}_fn'] += truth and not p[key]
                flags[f'{f}_fp'] += (not truth) and p[key]
                flags[f'{f}_tn'] += (not truth) and not p[key]
        per.append({'figure_id': r['figure_id'], 'set': ref['set'], 'truth': ref['class'], 'truth_type': ref['chart_type'], **p})

    def pr(pos_true, pos_pred):
        tp = sum(1 for x in per if x['truth'] in pos_true and x['pred'] in pos_pred)
        fp = sum(1 for x in per if x['truth'] not in pos_true and x['pred'] in pos_pred)
        fn = sum(1 for x in per if x['truth'] in pos_true and x['pred'] not in pos_pred)
        return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': round(tp / (tp + fp), 3) if tp + fp else None,
                'recall': round(tp / (tp + fn), 3) if tp + fn else None}
    charts = {'chart_supported', 'chart_unsupported'}
    out = {'n': len(per), 'confusion_truth_by_pred': {t: dict(conf[t]) for t in labels},
           'data_chart_vs_non_chart': pr(charts, charts | {'chart_type_unparsed'}),
           'type_echoed_options': sum(x['type'] == 'ECHOED_OPTIONS' for x in per),
           'unparsed': sum(x['pred'] == 'unparsed' for x in per),
           'eligible_supported_chart': pr({'chart_supported'}, {'chart_supported'}),
           'non_chart_rejection': pr({'non_chart'}, {'non_chart'}),
           'flags_on_true_charts': dict(flags), 'per_item': per}
    for subset in ('benchmark', 'cls_random_sample'):
        sub = [x for x in per if x['set'] == subset]
        out[f'{subset}_accuracy'] = round(sum(x['truth'] == x['pred'] for x in sub) / len(sub), 3) if sub else None
    return out


# ---------------- B
def colour_of(s):
    s = s.lower().replace('grey', 'gray')
    if 'dark red' in s or 'maroon' in s or 'crimson' in s:
        return 'red'
    return next((c for c in COLOURS if c in s), None)


def parse_series(v):
    out = {}
    for part in re.split(r';|,(?![^()]*\))', v or ''):
        if '=' in part:
            n, c = part.split('=', 1)
            out[n.strip()] = colour_of(c)
    return out


def score_b(fid, text):
    keys, (xlog, ylog), right, series = REF_B[fid]
    x, y, r = field(text, 'X_AXIS') or '', field(text, 'Y_AXIS') or '', field(text, 'RIGHT_Y_AXIS') or 'none'
    got = parse_series(field(text, 'SERIES'))
    ytitle = y.split('|')[0].lower()
    multi = len(series) > 1
    names_ok = colours_ok = 0
    for name, col in series.items():
        g = match_name(name, list(got)) if multi else (next(iter(got), None))
        names_ok += bool(g) if multi else 0
        colours_ok += bool(g) and got.get(g) == col
    return {'figure_id': fid, 'y_title_ok': any(k in ytitle for k in keys),
            'x_log_ok': ('log' in x.split('|')[-1].lower()) == xlog if x else False,
            'y_log_ok': ('log' in y.split('|')[-1].lower()) == ylog if y else False,
            'right_axis_ok': (not r.lower().startswith('none') and r.strip() != '') == right,
            'series_names': f'{names_ok}/{len(series)}' if multi else 'n/a (single series)',
            'series_name_recall': names_ok / len(series) if multi else None,
            'legend_colour_ok': f'{colours_ok}/{len(series)}', 'legend_colour_acc': colours_ok / len(series),
            'spurious_series': max(0, len(got) - len(series))}


# ---------------- C
def score_c(fid, text):
    trends_ref, highest, crossing = REF_C[fid]
    tv = field(text, 'TREND') or ''
    got = {}
    for part in tv.split(';'):
        if '=' in part:
            n, v = part.split('=', 1)
            got[n.strip()] = next((w for w in ('increasing', 'decreasing', 'flat', 'mixed') if w in v.lower()), None)
    tok = tn = 0
    for name, ref in trends_ref.items():
        tn += 1
        g = next(iter(got), None) if name == '*' else match_name(name, list(got))
        tok += bool(g) and got.get(g) == ref
    h = field(text, 'HIGHEST') or ''
    c = field(text, 'CROSSING') or ''
    return {'figure_id': fid, 'trends_correct': tok, 'trends_total': tn,
            'highest_ok': (match_name(highest, [h]) is not None) if highest else None,
            'crossing_ok': (c.lower().startswith(crossing)) if crossing else None}


# ---------------- reversal audit (applies to any extracted table)
def reversal_audit(fid, text):
    spec = SPEC.get(fid)
    if not spec or spec.get('categorical'):
        return None
    _, table = parse_deplot(text)
    if not table:
        return None
    header, rows = table[0], table[1:]
    out = []
    for name, (_, pts) in spec['series'].items():
        ys = [p[1] for p in pts]
        d = [b - a for a, b in zip(ys, ys[1:])]
        if len(d) < 1 or ys[-1] == ys[0] or not (all(v >= 0 for v in d) or all(v <= 0 for v in d)):
            continue
        sign = 1 if ys[-1] >= ys[0] else -1
        cols = header[1:]
        col = match_name(name, cols) if len(spec['series']) > 1 else (cols[0] if cols else None)
        if not col:
            continue
        ci = header.index(col)
        vals = [num(r[ci]) for r in rows if ci < len(r) and num(r[ci]) is not None]
        tol = 0.01 * (spec['span'] or (max(ys) - min(ys)) or 1)
        rev = [i for i, (a, b) in enumerate(zip(vals, vals[1:])) if sign * (b - a) < -tol]
        out.append({'series': name, 'reference_monotone': 'increasing' if sign > 0 else 'decreasing',
                    'extracted': vals, 'local_reversals': len(rev),
                    'endpoint_trend_agrees': len(vals) >= 2 and sign * (vals[-1] - vals[0]) > 0})
    return out


def main(out):
    out = Path(out)
    cset = json.loads((out / 'RASTER_CLASSIFICATION_SET.json').read_text(encoding='utf-8'))['items']
    recs = [json.loads(l) for l in (out / 'RASTER_VLM_RESULTS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    by = {}
    for r in recs:
        by.setdefault(r['task'], []).append(r)
    res = {'model': recs[0]['model'], 'revision': recs[0]['revision']}
    if 'A' in by:
        res['A_classification'] = score_a(by['A'], cset)
    if 'B' in by:
        b = [score_b(r['figure_id'], r['output_text']) for r in by['B']]
        res['B_structure'] = {'per_figure': b, 'y_title_ok': sum(x['y_title_ok'] for x in b), 'x_log_ok': sum(x['x_log_ok'] for x in b),
                              'y_log_ok': sum(x['y_log_ok'] for x in b), 'right_axis_ok': sum(x['right_axis_ok'] for x in b),
                              'legend_colour_ok': f"{sum(int(x['legend_colour_ok'].split('/')[0]) for x in b)}/{sum(int(x['legend_colour_ok'].split('/')[1]) for x in b)}",
                              'n': len(b)}
    if 'C' in by:
        c = [score_c(r['figure_id'], r['output_text']) for r in by['C']]
        res['C_qualitative'] = {'per_figure': c, 'trends': f"{sum(x['trends_correct'] for x in c)}/{sum(x['trends_total'] for x in c)}",
                                'highest': f"{sum(bool(x['highest_ok']) for x in c if x['highest_ok'] is not None)}/{sum(x['highest_ok'] is not None for x in c)}",
                                'crossing': f"{sum(bool(x['crossing_ok']) for x in c if x['crossing_ok'] is not None)}/{sum(x['crossing_ok'] is not None for x in c)}"}
    if 'D' in by:
        d = [{**eval_deplot(r['figure_id'], r['output_text']), 'reversal_audit': reversal_audit(r['figure_id'], r['output_text'])}
             for r in by['D']]
        res['D_numeric'] = {'per_figure': d, 'values': f"{sum(x.get('values_correct', 0) for x in d if x['figure_id'] != 'q511')}/"
                                                     f"{sum(x.get('values_total', 0) for x in d if x['figure_id'] != 'q511')} (independent P01-P10)"}
    # Reversal audit of the earlier DePlot outputs (trend-scorer audit)
    dp = [json.loads(l) for l in (out / 'RASTER_EXTRACTION_RESULTS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    res['trend_scorer_audit_deplot'] = {r['figure_id']: reversal_audit(r['figure_id'], r['output_text'])
                                        for r in dp if r['method'] == 'deplot' and r['figure_id'] in SPEC}
    res['latency'] = {t: {'n': len(v), 'median_s': sorted(x['seconds'] for x in v)[len(v) // 2],
                          'max_s': max(x['seconds'] for x in v), 'peak_rss_gb': max(x['peak_rss_gb'] for x in v),
                          'median_input_tokens': sorted(x['input_tokens'] for x in v)[len(v) // 2]} for t, v in by.items()}
    (out / 'RASTER_VLM_EVALUATION.json').write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    brief = {k: (v if k not in ('A_classification', 'B_structure', 'C_qualitative', 'D_numeric') else
                 {kk: vv for kk, vv in v.items() if kk not in ('per_item', 'per_figure')}) for k, v in res.items()}
    print(json.dumps(brief, indent=1)[:6000])


if __name__ == '__main__':
    main(sys.argv[1])
