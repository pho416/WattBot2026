"""Minimal persistent cache for the two pure PDF extractors used by the BD_C2 build (Stage 13, experiment-scoped).

* table_records: cached PER PHYSICAL PAGE. The extractor's page loop is page-local (each page's tables depend only
  on that page and its parsed page record), so a multi-page call is the in-order concatenation of single-page calls.
  Equivalence is additionally verified end-to-end (frozen request hashes; cold vs warm).
* extract_boundary_pairs: cached PER DOCUMENT (pairs join adjacent pages, so the document is the natural unit).

Identity (sha256 over canonical JSON): schema version, extractor name, document id, PDF sha256, sha256 of the parsed
document record, physical page (tables), extraction arguments, extractor implementation hash (sha256 of
src/wattbot/retrieval/source_spans.py) and PyMuPDF version. Entry files: E:/.../<kind>/<k[:2]>/<k>.pkl, written atomically
(temp file + os.replace); payload = pickle (preserves tuples/types exactly) guarded by a sha256 header; the stored
identity is re-checked on load. Missing / stale / corrupted / unreadable entries are recomputed and rewritten. Only
requested entries are read (no bulk load). A page whose find_tables() raised (the extractor swallows it) is NEVER
cached, so a transient failure (e.g. memory) cannot persist. Results are returned as fresh objects per call.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import pickle
import tempfile

SCHEMA = 'wattbot-stage13-extraction-cache-v1'
# Portable override (e.g. Linux hosts); the Windows default is unchanged. Entries are content-keyed (no paths).
DEFAULT_ROOT = Path(os.environ.get('WATTBOT_EXTRACTION_CACHE') or 'E:/GPU154_Export/stage13_extraction_cache')


def _sha(b):
    return hashlib.sha256(b).hexdigest()


class ExtractionCache:
    def __init__(self, root=DEFAULT_ROOT, *, src=None, fitz_module=None):
        import fitz
        if src is None:
            import wattbot.retrieval.source_spans as src
        self.root = Path(root)
        self.src = src
        self.fitz = fitz_module or fitz
        self.orig_tables = src.table_records
        self.orig_pairs = src.extract_boundary_pairs
        self.impl = _sha(Path(src.__file__).read_bytes())
        self.pymupdf = getattr(self.fitz, 'VersionBind', None) or getattr(self.fitz, '__version__', 'unknown')
        self.stats = {'tables_hit': 0, 'tables_miss': 0, 'tables_uncacheable': 0, 'pairs_hit': 0, 'pairs_miss': 0,
                      'invalid_entries': 0}
        self._pdf_hash = {}

    # ---- identity
    @staticmethod
    def _doc_sha(document):
        # Hashed once per extractor call (no id()-keyed memo: callers reload documents per build).
        return _sha(json.dumps(document, sort_keys=True, ensure_ascii=False, default=str).encode())

    def _pdf_sha(self, pdf):
        p = Path(pdf)
        st = p.stat()
        k = (str(p.resolve()), st.st_size, st.st_mtime_ns)
        if k not in self._pdf_hash:
            self._pdf_hash[k] = _sha(p.read_bytes())
        return self._pdf_hash[k]

    def identity(self, kind, document, pdf, *, doc_sha=None, **extra):
        return {'schema': SCHEMA, 'extractor': kind, 'document_id': document.get('doc_id'),
                'pdf_sha256': self._pdf_sha(pdf), 'document_record_sha256': doc_sha or self._doc_sha(document),
                'extractor_impl_sha256': self.impl, 'pymupdf_version': str(self.pymupdf), **extra}

    def _path(self, ident):
        key = _sha(json.dumps(ident, sort_keys=True).encode())
        return self.root / ident['extractor'] / key[:2] / f'{key}.pkl'

    # ---- storage
    def _load(self, path, ident):
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError:
            self.stats['invalid_entries'] += 1
            return None
        try:
            head, body = raw[:64].decode('ascii'), raw[65:]
            if raw[64:65] != b'\n' or _sha(body) != head:
                raise ValueError('digest')
            entry = pickle.loads(body)
            if entry.get('identity') != ident:
                raise ValueError('identity')
            return entry['payload']
        except Exception:  # corrupted / stale / foreign -> recompute
            self.stats['invalid_entries'] += 1
            return None

    def _store(self, path, ident, payload):
        body = pickle.dumps({'identity': ident, 'payload': payload}, protocol=pickle.HIGHEST_PROTOCOL)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.tmp-', suffix='.pkl')
        try:
            with os.fdopen(fd, 'wb') as h:
                h.write(_sha(body).encode('ascii') + b'\n' + body)
                h.flush()
                os.fsync(h.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ---- guarded extractor call (detect swallowed find_tables failures)
    def _guarded_tables(self, document, pdf, page):
        failed = []
        real = self.fitz

        class Page:
            def __init__(self, p):
                self._p = p

            def find_tables(self, *a, **k):
                try:
                    return self._p.find_tables(*a, **k)
                except Exception:
                    failed.append(True)
                    raise

            def __getattr__(self, name):
                return getattr(self._p, name)

        class Doc:
            def __init__(self, d):
                self._d = d

            def __getitem__(self, i):
                return Page(self._d[i])

            def __getattr__(self, name):
                return getattr(self._d, name)

        class Module:
            @staticmethod
            def open(*a, **k):
                return Doc(real.open(*a, **k))

        records = self.orig_tables(document, pdf, pdf_module=Module, physical_pages={page})
        return records, bool(failed)

    # ---- cached extractors (same signatures as the originals)
    def table_records(self, document, pdf_path, *, pdf_module=None, physical_pages=None):
        if pdf_module is not None:
            return self.orig_tables(document, pdf_path, pdf_module=pdf_module, physical_pages=physical_pages)
        expected = document.get('source_sha256')
        if self._pdf_sha(pdf_path) != expected:  # same contract check as the original, before any cache use
            return self.orig_tables(document, pdf_path, physical_pages=physical_pages)
        n_pages = len(document.get('pages', []))
        pages = range(1, n_pages + 1) if physical_pages is None else sorted(p for p in physical_pages if 1 <= p <= n_pages)
        out = []
        doc_sha = self._doc_sha(document)
        for page in pages:
            ident = self.identity('table_records', document, pdf_path, doc_sha=doc_sha, physical_page=page, args={})
            path = self._path(ident)
            payload = self._load(path, ident)
            if payload is None:
                payload, failed = self._guarded_tables(document, pdf_path, page)
                if failed:
                    self.stats['tables_uncacheable'] += 1
                else:
                    self.stats['tables_miss'] += 1
                    self._store(path, ident, payload)
            else:
                self.stats['tables_hit'] += 1
            out.extend(pickle.loads(pickle.dumps(payload)))
        return out

    def extract_boundary_pairs(self, document, pdf_path, *, pdf_module=None):
        if pdf_module is not None:
            return self.orig_pairs(document, pdf_path, pdf_module=pdf_module)
        ident = self.identity('extract_boundary_pairs', document, pdf_path, args={})
        path = self._path(ident)
        payload = self._load(path, ident)
        if payload is None:
            payload = self.orig_pairs(document, pdf_path)
            self.stats['pairs_miss'] += 1
            self._store(path, ident, payload)
        else:
            self.stats['pairs_hit'] += 1
        return pickle.loads(pickle.dumps(payload))

    def install(self, runner):
        """Rebind the two module attributes the pinned runner resolves at call time (no runner edit)."""
        self.src.table_records = self.table_records
        runner.s8dq.extract_boundary_pairs = self.extract_boundary_pairs
        return self
