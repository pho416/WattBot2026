"""Rebuild the submitted CSV offline from the frozen per-question predictions (no model calls, no competition data).

    wattbot finalize [--out DIR]

Steps, the same ones that produced the submission:
1. strict export of ``FINAL_PREDICTIONS.jsonl`` (citation validation and grounding against the corpus metadata);
2. numeric serialization (``wattbot.submission.numeric_normalize``);
3. comparator stripping: when ``answer_unit`` is a measurement unit and ``answer_value`` is ``<comparator><number>``,
   write the bare number (the official scorer compares a comparator-prefixed value as text, so it never matches a number).

Question text and ``answer_unit`` are read from the frozen submission itself, so ``data/raw/test_Q.csv`` is not needed.
Each intermediate file is compared byte for byte with the frozen copy.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FROZEN = ROOT / 'frozen'
PREDICTIONS = FROZEN / 'submission_evidence_completion_20261203' / 'FINAL_PREDICTIONS.jsonl'
FROZEN_RAW = FROZEN / 'submission_evidence_completion_20261203' / 'submission_raw.csv'
FROZEN_NORMALIZED = FROZEN / 'submission_evidence_completion_20261203' / 'submission_evidence_completion.csv'
FROZEN_FINAL = FROZEN / 'submission_final_20261203' / 'submission_final.csv'
METADATA = FROZEN / 'corpus' / 'metadata.csv'
FINAL_SHA256 = 'd7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28'

COMPARATOR = re.compile(r'\s*(>=|<=|≥|≤|>|<|~|≈)\s*(-?[\d,]*\.?\d+)\s*')


def strip_comparator(value: str, unit: str) -> str | None:
    """Bare number for ``<comparator><number>`` under a measurement unit; None when the rule does not apply."""
    u = (unit or '').strip().lower()
    m = COMPARATOR.fullmatch(value or '')
    if m and u and u != 'is_blank':
        return m.group(2).replace(',', '')
    return None


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _rows(p: Path) -> list[dict]:
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def apply_comparator_rule(src: Path, dest: Path) -> list[dict]:
    rows = _rows(src)
    fields = list(rows[0].keys())
    changes = []
    for r in rows:
        new = strip_comparator(r['answer_value'], r['answer_unit'])
        if new is not None and new != r['answer_value']:
            changes.append({'id': r['id'], 'from': r['answer_value'], 'to': new, 'unit': r['answer_unit']})
            r['answer_value'] = new
    with open(dest, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return changes


def rebuild(out: Path, predictions: Path = PREDICTIONS) -> dict:
    from wattbot.pipeline.builder import export_submission_csv, load_metadata_index
    from wattbot.submission import numeric_normalize

    out.mkdir(parents=True, exist_ok=True)
    questions = [{'id': r['id'], 'question': r['question'], 'answer_unit': r['answer_unit']} for r in _rows(FROZEN_FINAL)]
    with tempfile.TemporaryDirectory() as td:
        qcsv = Path(td) / 'questions.csv'
        with open(qcsv, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['id', 'question', 'answer_unit'])
            w.writeheader()
            w.writerows(questions)
        raw, normalized, final = out / 'submission_raw.csv', out / 'submission_normalized.csv', out / 'submission_final.csv'
        export_submission_csv(predictions, questions, raw, metadata_index=load_metadata_index(METADATA), strict_cp=True)
        numeric_normalize.main(['--in', str(raw), '--questions', str(qcsv), '--out', str(normalized),
                                '--log', str(out / 'numeric_changes.json')])
    changes = apply_comparator_rule(normalized, final)
    report = {
        'raw_matches_frozen': raw.read_bytes() == FROZEN_RAW.read_bytes(),
        'normalized_matches_frozen': normalized.read_bytes() == FROZEN_NORMALIZED.read_bytes(),
        'final_matches_frozen': final.read_bytes() == FROZEN_FINAL.read_bytes(),
        'final_sha256': _sha(final),
        'comparator_changes': changes,
    }
    report['ok'] = report['final_sha256'] == FINAL_SHA256 and report['raw_matches_frozen'] and report['normalized_matches_frozen']
    (out / 'FINALIZE_REPORT.json').write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, default=Path('outputs/finalize'))
    ap.add_argument('--predictions', type=Path, default=PREDICTIONS)
    a = ap.parse_args(argv)
    report = rebuild(a.out, a.predictions)
    print(json.dumps({k: v for k, v in report.items() if k != 'comparator_changes'}, indent=1))
    print('comparator stripping:', ', '.join(f"{c['id']} {c['from']} -> {c['to']}" for c in report['comparator_changes']) or 'none')
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
