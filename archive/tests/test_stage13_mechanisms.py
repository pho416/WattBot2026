"""Focused tests for Stage 13 experiment modules (offline, no models, no network)."""
from __future__ import annotations

import sqlite3
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest

from wattbot.retrieval import lexical_ranking as lr
from repro.stage13 import raster_classical as rc
from repro.stage13 import raster_eval as re_
from wattbot.retrieval.lexical_e2e import make_search


# ---------------- raster_classical
def _chart(path, *, frame=True, lines=True):
    img = np.full((300, 400, 3), 255, np.uint8)
    if frame:
        img[250:252, 40:380] = 110  # anti-aliased grey axes (< 150, low saturation)
        img[20:252, 40:42] = 110
    if lines:
        for x in range(50, 370):
            yb = int(230 - 0.3 * (x - 50))  # blue rises
            yr = int(200 - 0.3 * (x - 50))  # red rises, always above (smaller y)
            img[yb:yb + 3, x] = (30, 60, 220)
            img[yr:yr + 3, x] = (200, 30, 30)
    Image.fromarray(img).save(path)
    return path


def test_classical_orders_caption_named_series(tmp_path):
    p = _chart(tmp_path / 'c.png')
    o = rc.digitize(p, 'Dots on the blue line represent Base models, while dots on the red line represent New models.')
    assert o['status'] == 'SERIES_FOUND'
    names = {s['color_name']: s for s in o['series'] if 'trend' in s}
    assert names['blue']['name_from_caption'] == 'Base models'
    assert all(s['trend'] == 'INCREASING' for s in names.values())
    (rel,) = o['pairwise']
    above = rel['fraction_a_above_b'] if rel['a'].startswith('New') else 1 - rel['fraction_a_above_b']
    assert above == 1.0 and rel['crossings'] == 0
    assert o['axis_calibration'].startswith('UNAVAILABLE')


def test_classical_rejects_frameless_and_achromatic(tmp_path):
    assert rc.digitize(_chart(tmp_path / 'a.png', frame=False), '')['status'] == 'NO_PLOT_FRAME'
    assert rc.digitize(_chart(tmp_path / 'b.png', lines=False), '')['status'] == 'NO_CHROMATIC_SERIES'


# ---------------- raster_eval
def test_deplot_parser_and_negative_false_positive():
    title, table = re_.parse_deplot('TITLE | t <0x0A> x | A <0x0A> 1 | 2 <0x0A> 3 | 4')
    assert title.startswith('TITLE') and table[0] == ['x', 'A'] and len(table) == 3
    assert re_.eval_deplot('N01', 'TITLE | <0x0A> a | b <0x0A> . | 1 <0x0A> . | 2')['false_positive'] is True
    assert re_.eval_deplot('N01', 'TITLE | <0x0A> a | b')['false_positive'] is False


# ---------------- lexical_ranking
@pytest.fixture()
def tiny_db():
    db = sqlite3.connect(':memory:')
    try:
        db.execute('CREATE VIRTUAL TABLE node_fts USING fts5(node_id UNINDEXED, document_id UNINDEXED, kind UNINDEXED, text)')
    except sqlite3.OperationalError:
        pytest.skip('FTS5 unavailable')
    docs = [('short1', 'reported training numbers'), ('short2', 'emissions are reported'),
            ('long', 'table ' + 'row value ' * 40 + 'gemma2 reported training emissions bloom'),
            ('other', 'unrelated sentence here')] + [(f'f{i}', f'filler text number {i}') for i in range(30)]
    db.executemany('INSERT INTO node_fts VALUES (?,?,?,?)', [(n, 'd', 'sentence', t) for n, t in docs])
    return db


def test_fts5_reimplementation_matches_sqlite(tiny_db):
    idx = lr.Index(tiny_db)
    for q in ('reported training emissions', 'gemma2 bloom reported'):
        assert idx.score(q, 'FTS5_bm25_reimpl')[0] == lr.sqlite_rank(tiny_db, q)


def test_bm25l_reduces_long_node_penalty(tiny_db):
    idx = lr.Index(tiny_db)
    q = 'reported training emissions'
    def ratio(variant):
        total = idx.score(q, variant)[1]
        return total[idx.row['long']] / total[idx.row['short2']]
    assert ratio('BM25L_default') > ratio('FTS5_bm25_reimpl')


def test_bm25l_search_adapter_respects_limit(tiny_db):
    idx = lr.Index(tiny_db)
    store = SimpleNamespace(_sync_get_node=lambda n: SimpleNamespace(node_id=n))
    hits = make_search(idx)(None, store, 'reported training emissions', limit=2)
    assert len(hits) == 2 and hits[0].score <= hits[1].score  # lower = better, like FTS5 bm25()


# ---------------- retrieval_ablation depth override
def test_depth_override_install(monkeypatch):
    from wattbot.retrieval import lexical_depth as ra
    from wattbot.native import table_group_fix
    import wattbot.retrieval.source_spans as src
    monkeypatch.setattr(src, 'table_records', src.table_records)  # restored after the test
    calls = []
    s8d = SimpleNamespace(search_sidecar=lambda conn, store, query, *, limit: calls.append(limit) or [])
    runner = SimpleNamespace(__file__=lr.__file__, s8d=s8d)
    with pytest.raises(ra.ContractError):
        ra.install(runner, [64])
    monkeypatch.setattr(table_group_fix, 'PINNED_RUNNER_SHA256', ra.file_hash(lr.Path(lr.__file__)))
    box = [64]
    ra.install(runner, box)
    s8d.search_sidecar(None, None, 'q', limit=16)
    box[0] = 32
    s8d.search_sidecar(None, None, 'q', limit=16)
    assert calls == [64, 32]
    with pytest.raises(ra.ContractError):
        s8d.search_sidecar(None, None, 'q', limit=8)


def test_fusion_rrf_order_and_limit():
    from wattbot.retrieval.lexical_e2e import fuse
    ids, s = fuse([['a', 'b', 'c'], ['c', 'a', 'd']], 3)
    assert ids == ['a', 'c', 'b'] and len(ids) == 3
    assert s['a'] == 1 / 61 + 1 / 62


# ---------------- vlm_eval
def test_vlm_classification_parse():
    from repro.stage13.vlm_eval import parse_a
    p = parse_a('CHART: yes; TYPE: line; DUAL_Y_AXIS: no; LOG_AXIS: yes; LEGEND: yes')
    assert p['pred'] == 'chart_supported' and p['log'] and not p['dual']
    assert parse_a('CHART: yes; TYPE: scatter; DUAL_Y_AXIS: no')['pred'] == 'chart_unsupported'
    assert parse_a('CHART: no; TYPE: none')['pred'] == 'non_chart'
    assert parse_a('A photo of a rock.')['pred'] == 'unparsed'


def test_vlm_series_colours():
    from repro.stage13.vlm_eval import parse_series
    assert parse_series('Transformer = blue; Evolved Transformer = dark red') == {'Transformer': 'blue', 'Evolved Transformer': 'red'}


def test_reversal_audit_flags_local_decline_missed_by_endpoint_scorer():
    from repro.stage13.vlm_eval import reversal_audit
    text = ('TITLE | <0x0A> Million Parameters | Transformer | Evolved Transformer <0x0A> 90 | 27.27 | 28.73 <0x0A> '
            '100 | 28.24 | 28.54 <0x0A> 150 | 28.91 | 28.93 <0x0A> 200 | 28.77 | 29.02 <0x0A> 250 | 28.54 | 28.75')
    a = {x['series']: x for x in reversal_audit('q511', text)}
    assert a['Transformer']['endpoint_trend_agrees'] and a['Transformer']['local_reversals'] == 2


def test_vlm_echoed_type_is_never_eligible():
    from repro.stage13.vlm_eval import parse_a
    p = parse_a('CHART: yes; TYPE: line, bar, line+bar, area, scatter, box, pie, radar, heatmap, other or none; LOG_AXIS: no')
    assert p['pred'] == 'chart_type_unparsed' and p['type'] == 'ECHOED_OPTIONS'
