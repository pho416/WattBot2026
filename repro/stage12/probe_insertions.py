"""Post-mechanism offline label probe for the Stage 12 ablation (diagnostic only; never a runtime input).

Reads development reference fields (data/raw/train_QA.csv) AFTER all mechanisms produced their frozen
requests, and classifies each request change. Writes OFFLINE_ABLATION.csv and REQUEST_CHANGE_MANIFEST.json.
"""
from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.failure_candidate_comparison.probe_evidence import norm_words, probe, quotes, shingles  # noqa: E402

ORDER = {'ANSWER_EVIDENCE_IN_FINAL_REQUEST': 3, 'PARTIAL_ANSWER_EVIDENCE': 2, 'DOCUMENT_RETRIEVED': 1,
         'INSUFFICIENT_EVIDENCE': 0}


def gold_refs(ref):
    raw = ref['ref_id']
    ids = json.loads(raw.replace("'", '"')) if raw.startswith('[') else [raw]
    return {i for i in ids if i and i != 'is_blank'}


def text_support(text, ref):
    have = shingles(norm_words(text))
    cov = 0.0
    for q in quotes(ref['supporting_materials']):
        qs = shingles(norm_words(q))
        if qs:
            cov = max(cov, len(qs & have) / len(qs))
    flat = re.sub(r'\s+', ' ', text).replace(',', '')
    value = re.sub(r'[\[\]\s]', '', ref['answer_value'])
    parts = [p for p in value.split(',') if p] if value.startswith('[') is False and ',' in value else [value]
    literal = bool(value) and value != 'is_blank' and any(p and p in flat for p in parts)
    return round(cov, 3), literal


def main(out):
    out = Path(out)
    structural = list(csv.DictReader((out / 'ABLATION_STRUCTURAL.csv').open(encoding='utf-8')))
    receipts = {(r['cohort'], r['question_id']): r for r in json.loads((out / 'ABLATION_MECHANISM_RECEIPTS.json')
                                                                         .read_text(encoding='utf-8'))}
    bodies = {(b['cohort'], b['question_id'], b['arm']): b['body'] for b in
              map(json.loads, gzip.open(out / 'ABLATION_BODIES.jsonl.gz', 'rt', encoding='utf-8'))}
    qids = {r['question_id'] for r in structural}
    refs = {r['id']: r for r in csv.DictReader((ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig'))
            if r['id'] in qids}
    rows, changes = [], []
    for s in structural:
        key = (s['cohort'], s['question_id'])
        ref = refs[s['question_id']]
        ev = probe(bodies[key + (s['arm'],)], ref)
        base = probe(bodies[key + ('BD_C2',)], ref)
        row = dict(s, evidence_status=ev['evidence_status'], gold_quote_coverage=ev['quote_coverage'],
                   answer_literal_in_request=ev['answer_literal_in_request'],
                   gold_documents_in_request=ev['gold_documents_in_request'],
                   evidence_status_bd_c2=base['evidence_status'],
                   evidence_improved=ORDER.get(ev['evidence_status'], 0) > ORDER.get(base['evidence_status'], 0),
                   evidence_regressed=ORDER.get(ev['evidence_status'], 0) < ORDER.get(base['evidence_status'], 0))
        rec = receipts[key]
        inserted = []
        if s['arm'] in ('BD_C2_O', 'BD_C2_OV') and rec['O']['changed']:
            inserted.extend(('O', item) for item in rec['O']['inserted'])
        if s['arm'] in ('BD_C2_V', 'BD_C2_OV'):
            v = rec['V'] if s['arm'] == 'BD_C2_V' else rec['OV']
            if v.get('changed'):
                inserted.extend(('V', item) for item in v['inserted'])
        classes = []
        for mech, item in inserted:
            gold = item['document_id'] in gold_refs(ref)
            classes.append(f"{mech}:{item['document_id']}:{'GOLD_DOC' if gold else 'NON_GOLD_DOC'}")
        row['inserted'] = ';'.join(classes)
        rows.append(row)
    # Per-insertion detail for O uses the exact inserted node text (recovered from the KVault-checked receipt hash).
    fts_text = {}
    import sqlite3
    db = sqlite3.connect(f"file:{(ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro", uri=True)
    for (cohort, qid), rec in receipts.items():
        ref = refs[qid]
        for mech in ('O', 'V'):
            r = rec[mech]
            if not r.get('changed'):
                continue
            items = []
            for item in r['inserted']:
                gold = item['document_id'] in gold_refs(ref)
                d = {'mechanism': mech, **item, 'gold_document': gold}
                if mech == 'O':
                    text = db.execute('SELECT text FROM node_fts WHERE node_id=?', (item['node_id'],)).fetchone()[0]
                    cov, lit = text_support(text, ref)
                    d.update(gold_quote_coverage_of_inserted_text=cov, gold_answer_literal_in_inserted_text=lit,
                             classification='GOLD_ANSWER_EVIDENCE' if gold and (cov >= 0.5 or lit) else
                             ('GOLD_DOCUMENT_OTHER_CONTENT' if gold else 'NON_GOLD_DOCUMENT'))
                else:
                    sup = ref['supporting_materials'] or ''
                    fig = re.search(r'(?i)fig(?:ure)?\.?\s*(\d+)', sup)
                    d.update(gold_reference_figure=fig.group(1) if fig else None,
                             classification='GOLD_DOCUMENT_FIGURE' if gold else 'NON_GOLD_DOCUMENT')
                items.append(d)
            changes.append({'cohort': cohort, 'question_id': qid, 'mechanism': mech,
                            'arm': 'BD_C2_O' if mech == 'O' else 'BD_C2_V',
                            'baseline_sha256': r['baseline']['ledger_request_sha256'],
                            'final_sha256': r['final']['ledger_request_sha256'],
                            'growth_bytes': r.get('growth_bytes'), 'policy': r.get('policy'), 'inserted': items})
    with (out / 'OFFLINE_ABLATION.csv').open('w', encoding='utf-8', newline='') as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / 'REQUEST_CHANGE_MANIFEST.json').write_text(json.dumps({
        'note': 'Every request that differs from the unchanged BD_C2 control, with the exact mechanism and inserted '
                'evidence. Gold fields are offline diagnostics read after all requests were frozen.',
        'changes': changes}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return rows, changes


if __name__ == '__main__':
    rows, changes = main(sys.argv[1])
    for c in changes:
        print(c['cohort'], c['question_id'], c['mechanism'], c['policy'], c['growth_bytes'],
              [(i.get('node_id') or i.get('figure'), i['classification']) for i in c['inserted']])
