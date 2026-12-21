"""Deterministic, gold-independent numeric serialization for submission answer_value (export-level only).

  python -m wattbot.submission.numeric_normalize --in submission.csv --questions data/raw/test_Q.csv --out normalized.csv [--log changes.json]

Applies only to questions with a measurement unit (answer_unit not is_blank) that are not 'True or False'. Rules:
  1. Thousands separators inside a number are removed: '1,247.61' -> '1247.61', '[1,200,1,500]' is NOT touched (ambiguous inside a range).
  2. A comparison operator is kept; only the number after it is normalized: '>10,000' -> '>10000'.
  3. A magnitude suffix (K/M/B/T, thousand/million/billion/trillion) is expanded only when the unit is a plain count unit (no physical
     dimension, currency, percent or byte unit, and no magnitude word of its own): '8B' with unit 'parameters' -> '8000000000'.
Everything else (ranges, signs, decimals, units, non-numeric text) is left exactly as it is. Never reads gold.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from decimal import Decimal

_THOUSANDS = re.compile(r'^(?P<op>[<>]=?|~|≈)?\s*(?P<num>[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?)$')
_SUFFIX = re.compile(r'^(?P<op>[<>]=?|~|≈)?\s*(?P<num>[+-]?\d+(?:\.\d+)?)\s*(?P<suf>[KkMBT]|thousand|million|billion|trillion)$', re.I)
_MULT = {'k': 10**3, 'thousand': 10**3, 'm': 10**6, 'million': 10**6, 'b': 10**9, 'billion': 10**9, 't': 10**12, 'trillion': 10**12}
# a unit with any of these is not a plain count: the suffix could mean bytes, metres, tonnes, watts, money, etc.
_PHYSICAL = re.compile(r'(?i)(byte|\bb\b|\bgb|\btb|\bmb|\bkb|wh\b|watt|\bw\b|\bkw|\bmw|\bgw|joule|\bj\b|liter|litre|gallon|\bl\b|\btons?\b|tonne|co2|\bkg|gram|\bg\b|'
                       r'%|percent|usd|\$|dollar|\beur|\bhours?\b|\bseconds?\b|\bminutes?\b|\bdays?\b|\byears?\b|\bmiles?\b|\bkm|\bmeters?\b|\bmetres?\b|flop|\bhz|pue|wue|ratio|multiplier|'
                       r'thousand|million|billion|trillion)')


def _is_measurement(question: str, unit: str) -> bool:
    u = (unit or 'is_blank').strip() or 'is_blank'
    return u.lower() != 'is_blank' and not re.match(r'^\s*true\s+or\s+false\b', question or '', re.I)


def _fmt(d: Decimal) -> str:
    s = format(d.normalize(), 'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s


def normalize_value(value: str, unit: str, question: str = '') -> tuple[str, str | None]:
    """-> (normalized value, rule name or None when unchanged)."""
    v = (value or '').strip()
    if not v or v.lower() == 'is_blank' or not _is_measurement(question, unit):
        return value, None
    m = _THOUSANDS.match(v)
    if m:
        return (m.group('op') or '') + m.group('num').replace(',', ''), 'thousands_separator'
    m = _SUFFIX.match(v)
    if m and not _PHYSICAL.search(unit or ''):
        n = Decimal(m.group('num')) * _MULT[m.group('suf').lower()]
        return (m.group('op') or '') + _fmt(n), 'magnitude_suffix'
    return value, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--questions', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--log')
    a = ap.parse_args(argv)
    if a.out == a.inp:
        raise SystemExit('refusing to overwrite the input submission')
    qs = {r['id'].strip(): r for r in csv.DictReader(open(a.questions, encoding='utf-8-sig', newline=''))}
    with open(a.inp, encoding='utf-8', newline='') as fh:
        rd = csv.DictReader(fh); fields = rd.fieldnames; rows = list(rd)
    changes = []
    for r in rows:
        q = qs[r['id']]
        new, rule = normalize_value(r['answer_value'], q.get('answer_unit') or r.get('answer_unit'), q['question'])
        if rule:
            changes.append({'id': r['id'], 'unit': q.get('answer_unit'), 'original': r['answer_value'], 'normalized': new, 'rule': rule})
            r['answer_value'] = new
    with open(a.out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
    if a.log:
        json.dump(changes, open(a.log, 'w'), indent=1)
    for c in changes:
        print(c)
    print(f'{len(changes)} answer_value cells normalized; {len(rows)} rows written to {a.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
