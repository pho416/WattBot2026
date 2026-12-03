"""Portable re-run of frozen/submission_final_20261203/assemble.py (original kept byte-exact for provenance).

Usage: python frozen/assemble_portable.py OUT.csv   -> writes OUT.csv and checks sha256 == d7673bcd...
Zero API calls; input is the frozen evidence-completion CSV in this repository.
"""
import csv, hashlib, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / 'submission_evidence_completion_20261203/submission_evidence_completion.csv'
EXPECTED = 'd7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28'
CMP = re.compile(r'\s*(>=|<=|≥|≤|>|<|~|≈)\s*(-?[\d,]*\.?\d+)\s*')


def rule(value, unit):
    u = (unit or '').strip().lower()
    m = CMP.fullmatch(value or '')
    return m.group(2).replace(',', '') if (m and u and u != 'is_blank') else None


def main(out: Path):
    rows = list(csv.DictReader(open(BASE, encoding='utf-8-sig')))
    fields = list(rows[0].keys())
    for r in rows:
        new = rule(r['answer_value'], r['answer_unit'])
        if new is not None:
            r['answer_value'] = new
    with open(out, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    print('sha256', sha, 'MATCH' if sha == EXPECTED else 'MISMATCH')
    return sha == EXPECTED


if __name__ == '__main__':
    sys.exit(0 if main(Path(sys.argv[1])) else 1)
