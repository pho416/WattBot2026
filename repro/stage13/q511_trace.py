"""Write Q511_FIGURE_TRACE.json from frozen inputs + raw extraction outputs (gold read only for post-hoc check)."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(out):
    out = Path(out)
    png = out / 'figures/q511_patterson2021_p9_xref75_original.png'
    rows = [json.loads(l) for l in (out / 'RASTER_EXTRACTION_RESULTS.jsonl').read_text(encoding='utf-8').splitlines() if l]
    ev = json.loads((out / 'RASTER_EVALUATION.json').read_text(encoding='utf-8'))
    raw = {r['method']: r for r in rows if r['figure_id'] == 'q511'}
    scored = {e['method']: e for e in ev if e['figure_id'] == 'q511'}
    man = json.loads((out / 'RASTER_BENCHMARK_MANIFEST.json').read_text(encoding='utf-8'))['figures']['q511']
    q = next(x for x in json.loads((out / 'EVAL_MANIFEST.json').read_text(encoding='utf-8'))['questions'] if x['question_id'] == 'q511')
    gold = None
    with open(ROOT / 'data/raw/train_QA.csv', encoding='utf-8') as h:
        for r in csv.reader(h):
            if r and r[0] == 'q511':
                gold = r[2]
                break
    dp = raw['deplot']
    table = [[c.strip() for c in line.split('|')] for line in dp['output_text'].split('<0x0A>') if line.strip()]
    trace = {
        'schema': 'wattbot-stage13-q511-figure-trace-v1',
        'question': q['planner']['queries'][0], 'role': q['role'],
        'figure': {'document': 'patterson2021', 'page': 9, 'xref': 75, 'file': png.name, 'sha256': sha(png),
                   'pixels': dp['image_px'], 'bbox_pt': [177.0, 157.5, 455.2, 391.6], 'raster_only': True,
                   'text_layer_in_figure': 'none (series values exist only as pixels)'},
        'reference_annotation_frozen_before_methods': {k: man[k] for k in ('series', 'relations', 'approx_points', 'hazards')},
        'classical_hue_tracking_v1': {
            'inputs': 'image + caption only', 'seconds': raw['classical_hue_tracking_v1']['seconds'],
            'raw_output': raw['classical_hue_tracking_v1']['output'], 'score': scored['classical'],
            'what_it_establishes': 'red-hued track (caption: Evolved Transformer) is above the blue-hued track (caption: Transformer) '
                                   'in 322/322 shared pixel columns, 0 crossings, both rise left-to-right',
            'what_it_cannot_establish': 'numeric BLEU/parameter values; axis orientation (assumed increasing upward, true here '
                                        'by visual check, not verified by the method); behaviour beyond the plotted range'},
        'deplot': {'model': 'google/deplot', 'revision': dp['revision'], 'prompt': dp['prompt'], 'seconds': dp['seconds'],
                   'rss_gb': dp['rss_gb'], 'raw_output_text': dp['output_text'], 'parsed_table': table, 'score': scored['deplot'],
                   'observations': ['series names read correctly from the in-plot legend',
                                    'x grid (90,100,150,200,250) is invented: reference points lie at 45-222M',
                                    'Evolved Transformer > Transformer in all 5 emitted rows (relation correct)',
                                    'Transformer values are non-monotone (28.91 -> 28.54) which the figure does not show',
                                    '4/8 reference points within 5% of y-span']},
        'recoverable_from_png': {
            'ordering_ET_above_T_within_plotted_range': 'YES (both methods agree; classical is pixel-exact, DePlot approximate)',
            'both_increase_with_size': 'YES (classical); DePlot partially (spurious late decline)',
            'numeric_values': 'APPROXIMATE ONLY (DePlot, half within tolerance); classical produces none',
            'eventual_crossing_beyond_plotted_range': 'NOT DETERMINABLE from any figure; the answer relies on the plotted range'},
        'post_hoc_gold_check': {'gold_answer': gold, 'implied_by_recovered_relation': 'FALSE (Transformer never overtakes within range)',
                                'consistent': gold is not None and gold.strip().upper() == 'FALSE',
                                'note': 'gold read after extraction and scoring; used for nothing else'},
        'integration_status': 'NOT INTEGRATED: the same methods fail negative-control rejection on independent images '
                              '(see RASTER_METHOD_COMPARISON.md); q511 recovery alone is a diagnostic-case improvement',
    }
    (out / 'Q511_FIGURE_TRACE.json').write_text(json.dumps(trace, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('consistent', trace['post_hoc_gold_check']['consistent'])


if __name__ == '__main__':
    main(sys.argv[1])
