"""Freeze the Stage 13A retrieval evaluation manifest BEFORE any experimental configuration runs.

Questions: every exposed development question with a genuine frozen planner (response id + question hash).
Judgments (offline diagnostics, never runtime inputs):
  * QUOTE: gold-document nodes whose whitespace-normalised text covers >= 80% of a gold quote's 5-shingles.
  * MANUAL operand groups: reviewed value-bound nodes (the value AND its entity in the same node text).
    A multi-operand question is fully covered only when every group has a node in the request.
  * UNJUDGED: no source-verifiable answer node (figure-only, or quote not present in text) -> document recall only.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from repro.failure_candidate_comparison.probe_evidence import norm_words, quotes, shingles  # noqa: E402
from wattbot.common import file_hash  # noqa: E402

FTS = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite'
NATIVE = ROOT / 'outputs/research/native_a_vs_bd_c2_failure_eval/a_vs_bd_c2_2aeaacdc_916e0bcb'
MANUAL = {  # operand groups reviewed by hand from value-anchored candidates (see TABLE_RETRIEVAL_VALIDATION.md)
    'q085': [['patterson2021:sec7:p13:s169', 'patterson2021:sec6:p12:s161'],
             ['patterson2021:sec6:p12:s152', 'patterson2021:sec15:p36:s383', 'patterson2021:sec6:p12:s161']],
    'q096': [['han2024:sec9:p10:s260', 'han2024:sec9:p10:s251']],
    'q107': [['ebert2024:sec2:p2:s93']],
    'q214': [['luccioni2025c:sec4:p5:s84'], ['patterson2021:sec6:p12:s161', 'luccioni2025c:sec11:p12:s506']],
    'q216': [['strubell2019:sec2:p5:s46'], ['patterson2021:sec4:p10:s91', 'patterson2021:sec3:p8:s73']],
    'q222': [['gao2025:sec21:p44:s275']],
    'q286': [['dodge2022:sec13:p15:s316']],
    'q435': [['jegham2025:sec8:p9:s181'], ['jegham2025:sec1:p1:s6', 'jegham2025:sec7:p8:s173', 'jegham2025:sec8:p9:s190']],
    'q467': [['strubell2019:sec3:p12:s81']],
    'q469': [['argerich2026:sec7:p9:s199'], ['wattgpu2026:sec2:p2:s37', 'wattgpu2026:sec1:p1:s22']],
    'q478': [['li2025a:sec3:p5:s135']],
    'q482': [['shen2024:sec1:p1:s2', 'shen2024:sec2:p2:s32'], ['shen2024:sec6:p8:s121']],
    'q496': [['luccioni2024:sec12:p18:s228']],
    'q516': [['greenserv2026:sec8:p9:s359']],
    'q536': [['zschache2025:sec19:p26:s348']],
}
TABLE_NODES = {'q085', 'q096', 'q214', 'q216', 'q222', 'q286', 'q435', 'q469', 'q478', 'q496', 'q536'}
DIAGNOSTIC = ['q222']
CONTROLS = ['q085', 'q389', 'q214', 'q496', 'q511']


def main(out):
    out = Path(out)
    target = out / 'EVAL_MANIFEST.json'
    if target.exists():
        raise SystemExit('Manifest already frozen; never overwrite')
    qa = {r['id']: r for r in csv.DictReader((ROOT / 'data/raw/train_QA.csv').open(encoding='utf-8-sig'))}
    plans = {}
    for f in sorted(glob.glob(str(ROOT / 'outputs/research/**/PLANNER_FREEZE.json'), recursive=True)) + \
            sorted(glob.glob(str(ROOT / 'outputs/research/**/planner/q*.json'), recursive=True)):
        try:
            d = json.loads(Path(f).read_text(encoding='utf-8-sig'))
        except Exception:
            continue
        for p in d.get('plans', [d]):
            q = p.get('question_id')
            if q in qa and p.get('response_id') and p.get('queries') and \
                    p.get('question_sha256') == hashlib.sha256(qa[q]['question'].encode()).hexdigest():
                plans.setdefault(q, {'queries': p['queries'], 'source': str(Path(f).relative_to(ROOT)),
                                     'source_sha256': file_hash(Path(f)), 'response_id': p['response_id']})
    db = sqlite3.connect(f'file:{FTS.as_posix()}?mode=ro', uri=True)
    cohort17 = {q['id'] for q in json.loads((NATIVE / 'FROZEN_QUESTION_MANIFEST.json').read_text())['questions']}
    items = []
    for q in sorted(plans):
        r = qa[q]
        refs = json.loads(r['ref_id'].replace("'", '"')) if r['ref_id'].startswith('[') else [r['ref_id']]
        refs = [x for x in refs if x and x != 'is_blank']
        if q in MANUAL:
            groups, method = MANUAL[q], 'MANUAL_OPERAND_GROUPS'
        else:
            qs = [s for s in (shingles(norm_words(x)) for x in quotes(r['supporting_materials'])) if s]
            judged = []
            for d in refs:
                for n, t in db.execute("SELECT node_id, text FROM node_fts WHERE document_id=?", (d,)):
                    have = shingles(norm_words(t))
                    if qs and max(len(x & have) / len(x) for x in qs) >= 0.8:
                        judged.append(n)
            groups, method = ([judged], 'QUOTE_SHINGLE_0.8') if judged else ([], 'UNJUDGED_DOCUMENT_RECALL_ONLY')
        role = 'diagnostic' if q in DIAGNOSTIC else ('regression_control' if q in CONTROLS else 'independent')
        items.append({'question_id': q, 'role': role, 'in_native_cohort17': q in cohort17,
                      'table_evidence': q in TABLE_NODES or 'table' in r['supporting_materials'].lower(),
                      'planner': plans[q], 'gold_documents': refs, 'judgment_method': method,
                      'answer_node_groups': groups})
    manifest = {'schema': 'wattbot-stage13-retrieval-eval-v1', 'frozen_before_any_configuration_run': True,
                'questions': items, 'counts': {
                    'total': len(items), 'judged': sum(bool(i['answer_node_groups']) for i in items),
                    'table_evidence': sum(i['table_evidence'] for i in items),
                    'independent': sum(i['role'] == 'independent' for i in items)},
                'labels_used_for': 'offline judgments only; never retrieval inputs'}
    out.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(manifest['counts']))


if __name__ == '__main__':
    main(sys.argv[1])
