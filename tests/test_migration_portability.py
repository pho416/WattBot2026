"""Focused Linux-portability checks for the GPU154 migration (offline; no models, no network)."""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_relocated_maps_foreign_receipt_paths_into_run(tmp_path):
    from repro.stage8f.native_ab_runner import _relocated
    run = tmp_path / 'run_20261120T100507Z_a96987b5de'
    target = run / 'runtime3_cache' / 'model_runtime_cache' / 'hub' / 'blob'
    target.parent.mkdir(parents=True)
    target.write_bytes(b'x')
    recorded = 'E:\\GPU154_Export\\WattBot2026\\outputs\\research\\strong_native_kohaku\\' \
               'run_20261120T100507Z_a96987b5de\\runtime3_cache\\model_runtime_cache\\hub\\blob'
    assert _relocated(recorded, run) == target
    # an existing recorded path is used unchanged
    assert _relocated(str(target), run) == target


def test_relocated_leaves_unrelated_paths(tmp_path):
    from repro.stage8f.native_ab_runner import _relocated
    run = tmp_path / 'run_x'
    assert _relocated('E:\\elsewhere\\file', run) == Path('E:\\elsewhere\\file')


def test_extraction_cache_root_env_override(tmp_path, monkeypatch):
    pytest.importorskip('fitz')
    monkeypatch.setenv('WATTBOT_EXTRACTION_CACHE', str(tmp_path / 'xc'))
    import repro.stage13.extraction_cache as xc
    try:
        xc = importlib.reload(xc)
        assert xc.DEFAULT_ROOT == tmp_path / 'xc'
        assert xc.ExtractionCache().root == tmp_path / 'xc'
    finally:
        monkeypatch.delenv('WATTBOT_EXTRACTION_CACHE')
        importlib.reload(xc)


def test_extraction_cache_identity_has_no_paths(tmp_path):
    pytest.importorskip('fitz')
    from repro.stage13.extraction_cache import ExtractionCache
    pdf = tmp_path / 'a.pdf'
    pdf.write_bytes(b'%PDF-1.4 test')
    c = ExtractionCache(tmp_path / 'xc')
    ident = c.identity('table_records', {'doc_id': 'd', 'pages': []}, pdf, physical_page=1, args={})
    blob = repr(ident)
    assert str(tmp_path) not in blob and '\\' not in blob
    # relocating the cache root and the PDF does not change the entry key
    other = tmp_path / 'moved'
    other.mkdir()
    pdf2 = other / 'a.pdf'
    pdf2.write_bytes(pdf.read_bytes())
    c2 = ExtractionCache(tmp_path / 'xc2')
    ident2 = c2.identity('table_records', {'doc_id': 'd', 'pages': []}, pdf2, physical_page=1, args={})
    assert c._path(ident).relative_to(c.root) == c2._path(ident2).relative_to(c2.root)


def test_protected_candidate_bytes():
    import hashlib
    data = (ROOT / 'configs/inference/candidate.json').read_bytes()
    assert hashlib.sha256(data).hexdigest().startswith('2b3271a5'), 'candidate.json was EOL-normalized or modified'
