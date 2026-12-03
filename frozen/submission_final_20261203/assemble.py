"""Final candidate = two-answer visual-recovery candidate + one gold-independent serialization rule, applied to every row:

  comparator stripping - when answer_unit is a measurement unit (not is_blank) and answer_value is exactly
  <comparator><number> (>, <, >=, <=, ~, ≈, ≥, ≤), write the bare number (thousands separators removed).
  Basis: all 119 exposed gold numeric answers are bare numbers (e.g. source "more than 365 million gallons" -> 365);
  the official scorer compares a comparator-prefixed value as text, so it can never equal a numeric gold value.
No question ids, no gold, no paid calls. Every other field of every row is copied unchanged.
"""
import csv, hashlib, json, re, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026')
BASE = M / 'outputs/submission_evidence_completion_20261203/submission_evidence_completion.csv'
OUT = M / 'outputs/submission_final_20261203'
CMP = re.compile(r'\s*(>=|<=|≥|≤|>|<|~|≈)\s*(-?[\d,]*\.?\d+)\s*')


def rule(value, unit):
    u = (unit or '').strip().lower()
    m = CMP.fullmatch(value or '')
    if m and u and u != 'is_blank':
        return m.group(2).replace(',', '')
    return None


def main():
    rows = list(csv.DictReader(open(BASE, encoding='utf-8-sig')))
    fields = list(rows[0].keys())
    changes = []
    for r in rows:
        new = rule(r['answer_value'], r['answer_unit'])
        if new is not None and new != r['answer_value']:
            changes.append({'id': r['id'], 'from': r['answer_value'], 'to': new, 'unit': r['answer_unit'], 'rule': 'comparator_stripping'})
            r['answer_value'] = new
    dest = OUT / 'submission_final.csv'
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    # validation
    test_ids = [r['id'] for r in csv.DictReader(open(M / 'data/raw/test_Q.csv', encoding='utf-8-sig'))]
    out = list(csv.DictReader(open(dest, encoding='utf-8-sig')))
    base = list(csv.DictReader(open(BASE, encoding='utf-8-sig')))
    assert [r['id'] for r in out] == test_ids and len(out) == 317 and len({r['id'] for r in out}) == 317
    assert all(r['answer_value'].strip() and r['ref_id'].strip() for r in out)
    diff = [(a['id'], k) for a, b in zip(base, out) for k in fields if a[k] != b[k]]
    assert sorted(diff) == sorted((c['id'], 'answer_value') for c in changes), diff
    sha = hashlib.sha256(dest.read_bytes()).hexdigest()
    json.dump({'base': str(BASE), 'base_sha256': hashlib.sha256(BASE.read_bytes()).hexdigest(), 'final_sha256': sha, 'changes': changes},
              open(OUT / 'CHANGES.json', 'w'), indent=1, ensure_ascii=False)
    print('rows', len(out), 'changes', changes, 'sha256', sha)


if __name__ == '__main__':
    main()
