"""Focused tests: persistent extraction cache identity, invalidation, corruption, atomicity, failure handling."""
from __future__ import annotations

import hashlib
import types

import pytest

from wattbot.corpus.extraction_cache import ExtractionCache


class FakePage:
    def __init__(self, i, log, fail):
        self.i, self.log, self.fail = i, log, fail

    def find_tables(self):
        self.log.append(self.i)
        if self.i in self.fail:
            raise RuntimeError('bad allocation')
        return [('t', self.i)]


class FakeFitz:
    VersionBind = '9.9.9'

    def __init__(self):
        self.log, self.fail = [], set()

    def open(self, path):
        return [FakePage(i, self.log, self.fail) for i in range(5)]


def make_src(tmp_path, fitz):
    impl = tmp_path / 'fake_sources.py'
    impl.write_text('# v1\n')
    src = types.ModuleType('fake_sources')
    src.__file__ = str(impl)

    def table_records(document, pdf_path, *, pdf_module=None, physical_pages=None):
        doc = (pdf_module or fitz).open(pdf_path)
        out = []
        for p, rec in enumerate(document['pages'], start=1):
            if physical_pages is not None and p not in physical_pages:
                continue
            try:
                tables = doc[p - 1].find_tables()
            except Exception:
                continue
            out += [{'page': p, 'bbox': (1.0, 2.0), 'tag': rec, 'table': t} for t in tables]
        return out

    def extract_boundary_pairs(document, pdf_path, *, pdf_module=None):
        fitz.log.append('pairs')
        return [{'document_id': document['doc_id'], 'span': (1, 2)}]
    src.table_records, src.extract_boundary_pairs = table_records, extract_boundary_pairs
    return src


@pytest.fixture()
def env(tmp_path):
    fitz = FakeFitz()
    pdf = tmp_path / 'd.pdf'
    pdf.write_bytes(b'%PDF fake')
    doc = {'doc_id': 'd', 'source_sha256': hashlib.sha256(b'%PDF fake').hexdigest(), 'pages': ['a', 'b', 'c', 'd', 'e']}
    src = make_src(tmp_path, fitz)
    mk = lambda: ExtractionCache(tmp_path / 'cache', src=src, fitz_module=fitz)  # noqa: E731
    return types.SimpleNamespace(fitz=fitz, pdf=pdf, doc=doc, src=src, mk=mk, tmp=tmp_path)


def test_equivalence_hit_and_types(env):
    ref = env.src.table_records(env.doc, env.pdf, physical_pages={2, 4, 5})
    c = env.mk()
    assert c.table_records(env.doc, env.pdf, physical_pages={5, 2, 4}) == ref
    c2 = env.mk()  # new process equivalent
    got = c2.table_records(env.doc, env.pdf, physical_pages={2, 4, 5})
    assert got == ref and isinstance(got[0]['bbox'], tuple)
    assert c2.stats['tables_hit'] == 3 and c2.stats['tables_miss'] == 0
    got[0]['tag'] = 'mutated'  # callers cannot corrupt cached payloads
    assert c2.table_records(env.doc, env.pdf, physical_pages={2})[0]['tag'] == 'b'
    assert c.extract_boundary_pairs(env.doc, env.pdf) == env.src.extract_boundary_pairs(env.doc, env.pdf)
    n = env.fitz.log.count('pairs')
    assert env.mk().extract_boundary_pairs(env.doc, env.pdf)[0]['span'] == (1, 2)
    assert env.fitz.log.count('pairs') == n


@pytest.mark.parametrize('change', ['document', 'pdf', 'impl', 'pymupdf'])
def test_stale_identity_recomputes(env, change):
    env.mk().table_records(env.doc, env.pdf, physical_pages={1})
    if change == 'document':
        env.doc['pages'][0] = 'A'
    elif change == 'pdf':
        env.pdf.write_bytes(b'%PDF changed')
        env.doc['source_sha256'] = hashlib.sha256(b'%PDF changed').hexdigest()
    elif change == 'impl':
        (env.tmp / 'fake_sources.py').write_text('# v2\n')
    else:
        env.fitz.VersionBind = '9.9.10'
    c = env.mk()
    out = c.table_records(env.doc, env.pdf, physical_pages={1})
    assert c.stats['tables_miss'] == 1 and c.stats['tables_hit'] == 0
    assert out == env.src.table_records(env.doc, env.pdf, physical_pages={1})


def test_corrupted_entry_recomputed_and_rewritten(env):
    env.mk().table_records(env.doc, env.pdf, physical_pages={3})
    (f,) = list((env.tmp / 'cache').rglob('*.pkl'))
    f.write_bytes(f.read_bytes()[:-5] + b'xxxxx')
    c = env.mk()
    assert c.table_records(env.doc, env.pdf, physical_pages={3}) == env.src.table_records(env.doc, env.pdf, physical_pages={3})
    assert c.stats['invalid_entries'] == 1 and c.stats['tables_miss'] == 1
    c3 = env.mk()
    c3.table_records(env.doc, env.pdf, physical_pages={3})
    assert c3.stats['tables_hit'] == 1
    f.write_bytes(b'')  # truncated
    c4 = env.mk()
    c4.table_records(env.doc, env.pdf, physical_pages={3})
    assert c4.stats['invalid_entries'] == 1


def test_swallowed_extractor_failure_is_not_cached(env):
    env.fitz.fail = {1}  # page 2 (index 1) raises inside find_tables
    c = env.mk()
    assert c.table_records(env.doc, env.pdf, physical_pages={2}) == []
    assert c.stats['tables_uncacheable'] == 1 and not list((env.tmp / 'cache').rglob('*.pkl'))
    env.fitz.fail = set()
    assert env.mk().table_records(env.doc, env.pdf, physical_pages={2})[0]['page'] == 2


def test_hash_mismatch_still_raises_contract_path(env):
    env.doc['source_sha256'] = '0' * 64
    calls = []
    orig = env.src.table_records
    env.src.table_records = lambda *a, **k: calls.append(1) or orig(*a, **k)
    env.mk().table_records(env.doc, env.pdf, physical_pages={1})
    assert calls  # delegated to the original (which owns the contract error), never served from cache
    assert not list((env.tmp / 'cache').rglob('*.pkl'))


def test_no_temp_files_left(env):
    env.mk().table_records(env.doc, env.pdf)
    assert not [p for p in (env.tmp / 'cache').rglob('.tmp-*')]
    assert len(list((env.tmp / 'cache').rglob('*.pkl'))) == 5
