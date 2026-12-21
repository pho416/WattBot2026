"""Freeze RASTER_CLASSIFICATION_SET.json: analyst visual labels written BEFORE any VLM run.

Supported scope (declared): chart_supported = line, bar, or mixed line+bar on Cartesian axes;
chart_unsupported = genuine data charts of other types; non_chart = everything else.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

N, S, U = 'non_chart', 'chart_supported', 'chart_unsupported'
CLS = {
    'CLS01': (N, 'table_image', []), 'CLS02': (N, 'photo', []), 'CLS03': (N, 'photo', []), 'CLS04': (N, 'diagram', []),
    'CLS05': (U, 'radar', []), 'CLS06': (U, 'heatmap', ['no_axes']), 'CLS07': (N, 'table_image', []),
    'CLS08': (U, 'stacked_area', []), 'CLS09': (S, 'line', ['confidence_bands']), 'CLS10': (N, 'infographic', []),
    'CLS11': (U, 'scatter', []), 'CLS12': (N, 'photo', []), 'CLS13': (N, 'ui_screenshot', []),
    'CLS14': (S, 'line', ['multi_panel']), 'CLS15': (U, 'stacked_area+bar', ['multi_panel']),
    'CLS16': (U, 'box_strip', ['multi_panel']), 'CLS17': (N, 'photo', []), 'CLS18': (U, 'scatter', []),
    'CLS19': (U, 'donut', []), 'CLS20': (S, 'line', ['multi_panel']), 'CLS21': (S, 'bar', []),
    'CLS22': (N, 'table_image', []), 'CLS23': (U, 'stacked_area+bar', ['multi_panel']), 'CLS24': (N, 'diagram', []),
    'CLS25': (S, 'bar', []), 'CLS26': (N, 'map', []), 'CLS27': (S, 'line', ['multi_panel']),
    'CLS28': (S, 'bar', ['multi_panel']), 'CLS29': (S, 'line+bar', ['dual_axis', 'log_axis']), 'CLS30': (N, 'diagram', []),
    'CLS31': (S, 'bar', ['histogram']), 'CLS32': (S, 'bar', ['multi_panel']), 'CLS33': (N, 'photo', []),
    'CLS34': (S, 'line', []), 'CLS35': (N, 'infographic', []), 'CLS36': (N, 'illustration', []), 'CLS37': (N, 'diagram', []),
    'CLS38': (U, 'scatter', []), 'CLS39': (S, 'bar', ['log_axis']), 'CLS40': (S, 'bar', ['log_axis']),
}
BENCH = {
    'q511': (S, 'line', ['confidence_bands']), 'P01': (S, 'line', ['log_axis']), 'P02': (S, 'line', []),
    'P03': (S, 'line+bar', ['printed_labels']), 'P04': (S, 'line', []), 'P05': (S, 'bar', ['dual_axis']),
    'P06': (S, 'line', ['dual_axis']), 'P07': (S, 'bar', ['error_bars']), 'P08': (S, 'line', []),
    'P09': (S, 'line', ['legend_outside']), 'P10': (S, 'bar', ['log_axis', 'error_bars']),
    'N01': (N, 'photo', []), 'N02': (N, 'diagram', []), 'N03': (N, 'ui_screenshot', []), 'N04': (N, 'map', []),
    'N05': (U, 'box', []), 'N06': (N, 'fractal', []), 'N07': (U, 'donut', []),
}
Q511_CAPTION_SOURCE = 'archive/repro/stage13/raster_run.py (images())'


def main(out):
    out = Path(out)
    sel = json.loads((out / 'figures/benchmark/_selection.json').read_text(encoding='utf-8'))
    cls = json.loads((out / 'figures/cls/_sample.json').read_text(encoding='utf-8'))['items']
    items = {}
    for k, (c, t, f) in BENCH.items():
        rel = 'figures/q511_patterson2021_p9_xref75_original.png' if k == 'q511' else 'figures/benchmark/' + sel[k]['file']
        items[k] = {'set': 'benchmark', 'file': rel, 'class': c, 'chart_type': t, 'flags': f,
                    'image_sha256': hashlib.sha256((out / rel).read_bytes()).hexdigest()}
    for k, (c, t, f) in CLS.items():
        rel = 'figures/cls/' + cls[k]['file']
        items[k] = {'set': 'cls_random_sample', 'file': rel, 'class': c, 'chart_type': t, 'flags': f,
                    'document': cls[k]['doc'], 'page': cls[k]['page'],
                    'image_sha256': hashlib.sha256((out / rel).read_bytes()).hexdigest()}
    m = {'schema': 'wattbot-stage13-raster-classification-set-v1', 'frozen_before_any_vlm_run': True,
         'supported_scope': 'chart_supported = line, bar, or mixed line+bar on Cartesian axes; chart_unsupported = '
                            'genuine data charts of other types (area, scatter, box, donut, radar, heatmap); non_chart = '
                            'photos, diagrams, maps, UI, table images, illustrations, infographics',
         'labeling': 'analyst visual inspection; CLS01-CLS40 = uniform random sample (seed 20261124) of the 539 '
                     'inventory images outside the benchmark; labels are evaluation-only, never given to a method',
         'counts': dict(Counter(v['class'] for v in items.values())), 'items': items}
    (out / 'RASTER_CLASSIFICATION_SET.json').write_text(json.dumps(m, indent=1) + '\n', encoding='utf-8')
    print(m['counts'], len(items))


if __name__ == '__main__':
    main(sys.argv[1])
