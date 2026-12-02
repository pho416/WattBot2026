"""Primary-source attribution (deterministic, no LLM call, citation-only).

A cited snippet often restates a figure and attributes it to the work that reported it ("... consumed 1.29 GWh of electricity [5]" where
reference [5] is Patterson et al. 2021). The gold citation set names the reporting work. For each number in the final answer / explanation:
  1. find it in the snippets of the cited sources;
  2. take the citation markers that FOLLOW it in the same sentence (numeric brackets "[5]", "[6], [7]", "[5, 6]", or a parenthetical
     "(Patterson et al., 2021)");
  3. resolve a numeric marker through the citing document's own reference list (read-only FTS5 paragraphs of that document), and resolve the
     reference entry to a corpus document by arXiv id, then exact title, then first-author surname + year (metadata.csv);
  4. ADD the resolved document to ref_id only if it is visible in the request context (citation grounding contract) and not already cited.
Nothing else changes. Gold, question ids and leaderboard data are never used.
"""
from __future__ import annotations

import csv
import re
import sqlite3
import unicodedata
from pathlib import Path

_SNIP = '\n---\n'
_REF = re.compile(r'^\s*\[ref_id=([A-Za-z0-9_.-]+)')
_ARXIV = re.compile(r'(\d{4}\.\d{4,5})')


def _fold(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)).lower()


def _words(s: str) -> list:
    return re.findall(r'[a-z0-9]+', _fold(s))


class Resolver:
    def __init__(self, metadata_csv, fts_db_path):
        self.meta = list(csv.DictReader(open(metadata_csv, encoding='utf-8-sig', newline='')))
        self.by_arxiv = {}
        self.by_author = {}
        for r in self.meta:
            m = _ARXIV.search(r.get('url') or '')
            if m: self.by_arxiv[m.group(1)] = r['id']
            first = re.split(r'[,(]', (r.get('citation') or '').strip(), 1)[0].strip()
            if first:
                self.by_author.setdefault(_fold(first.split()[-1]), []).append((r['id'], str(r.get('year') or '')))
        self.db = sqlite3.connect(f"file:{Path(fts_db_path).as_posix()}?mode=ro", uri=True)
        self._bib = {}

    def bibliography(self, doc: str) -> dict:
        if doc not in self._bib:
            paras = [t for (t,) in self.db.execute("SELECT text FROM node_fts WHERE document_id=? AND kind='paragraph'", (doc,))]
            text = ' '.join(t for t in paras if len(re.findall(r'\[\d{1,3}\]\s+[A-Z]', t)) >= 3)
            text = re.sub(r'\s+', ' ', text)
            bib = {}
            for m in re.finditer(r'\[(\d{1,3})\]\s+(.*?)(?=\s\[\d{1,3}\]\s|$)', text):
                bib.setdefault(int(m.group(1)), m.group(2)[:400])
            self._bib[doc] = bib
        return self._bib[doc]

    def resolve_entry(self, entry: str):
        m = _ARXIV.search(entry)
        if m and m.group(1) in self.by_arxiv:
            return self.by_arxiv[m.group(1)], 'arxiv_id'
        ew = ' '.join(_words(entry))
        for r in self.meta:
            tw = ' '.join(_words(r.get('title')))
            if len(tw) > 25 and tw in ew:
                return r['id'], 'title'
        first = re.match(r"\s*(?:[A-Z]\.\s*)*([A-Z][A-Za-z'\-]+)", entry)
        year = re.search(r'\b(19|20)\d{2}\b', entry)
        if first and year:
            c = [d for d, y in self.by_author.get(_fold(first.group(1)), []) if y == year.group(0)]
            if len(c) == 1:
                return c[0], 'author_year'
        return None, None

    def resolve_author_year(self, name: str, year: str):
        c = [d for d, y in self.by_author.get(_fold(name), []) if y == year]
        return (c[0], 'author_year') if len(c) == 1 else (None, None)


def _numbers(text: str) -> set:
    out = set()
    for x in re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?', text or ''):
        v = x.replace(',', '')
        if len(v.replace('.', '')) >= 2 and not re.fullmatch(r'(19|20)\d{2}', v):
            out.add(v)
    return out


_MARK = re.compile(r'\[(\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*)\]|\(([A-Z][A-Za-z\'\-]+)(?:\s+et\s+al\.|\s+(?:and|&)\s+[A-Z][A-Za-z\'\-]+)?,?\s*((?:19|20)\d{2})\)')


def add_primary_sources(m1_request: dict, pred: dict, resolver: Resolver, follow: int = 90):
    """-> (prediction', receipt)."""
    rc = {'added': [], 'evidence': []}
    refs = pred.get('ref_id')
    cited = [str(x) for x in refs] if isinstance(refs, list) else re.findall(r'[A-Za-z0-9_.-]+', str(refs or ''))
    if not cited or str(pred.get('answer_value')) == 'is_blank':
        return pred, rc
    ctx = m1_request['messages'][1]['content']
    visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', ctx))
    nums = _numbers(str(pred.get('answer_value'))) | _numbers(str(pred.get('explanation') or ''))
    found = []
    for snip in ctx.split(_SNIP):
        m = _REF.match(snip)
        if not m or m.group(1) not in cited:
            continue
        src = m.group(1); flat = re.sub(r'\s+', ' ', snip).replace(',', '¸') if False else re.sub(r'\s+', ' ', snip)
        plain = flat.replace(',', '')
        for n in nums:
            for hit in re.finditer(r'(?<![\d.])' + re.escape(n) + r'(?![\d])', plain):
                tail = plain[hit.end(): hit.end() + follow]
                tail = re.split(r'(?<=[a-z\)\]])\.\s+[A-Z]', tail, 1)[0]          # stay inside the sentence
                for mk in _MARK.finditer(tail):
                    if mk.group(1):
                        ids = []
                        for part in re.split(r'\s*,\s*', mk.group(1)):
                            rng = re.split(r'\s*[–\-]\s*', part)
                            if len(rng) == 2 and rng[0].isdigit() and rng[1].isdigit() and 0 < int(rng[1]) - int(rng[0]) < 6:
                                ids += list(range(int(rng[0]), int(rng[1]) + 1))
                            elif part.isdigit():
                                ids.append(int(part))
                        bib = resolver.bibliography(src)
                        for i in ids:
                            if i in bib:
                                d, how = resolver.resolve_entry(bib[i])
                                if d and d != src: found.append((d, src, n, how, f'[{i}] ' + bib[i][:120]))
                    else:
                        d, how = resolver.resolve_author_year(mk.group(2), mk.group(3))
                        if d and d != src: found.append((d, src, n, how, mk.group(0)))
    new = [d for d in dict.fromkeys(f[0] for f in found) if d in visible and d not in cited]
    rc['candidates'] = [{'primary': f[0], 'via': f[1], 'number': f[2], 'how': f[3], 'ref': f[4]} for f in found][:8]
    if not new:
        return pred, rc
    out = dict(pred); out['ref_id'] = cited + new
    rc['added'] = new
    return out, rc
