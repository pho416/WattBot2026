import json, sys, re, csv
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M))
from repro.stage17.submit_pipeline import build_cached_v6_receipt_provider, RAFR_OUT_DIR
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
from repro.stage13 import lexical_ranking as lr
SEED = M / 'outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache'
inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
prov = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[SEED / 'a1_e0_receipts'], perception_method='a1_e0')
D = M / 'outputs/research/phase2_failure_analysis_20261202'
ctx, A = {}, {}
for run in ('sl_run', 'sl_run2'):
    for l in open(D / run / 'requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': ctx[x['question_id']] = x['request']
    for l in open(D / run / 'sl_predictions.jsonl'):
        r = json.loads(l); A[r['question_id']] = r['prediction']
units = {r['id']: r['answer_unit'] for r in csv.DictReader(open(M / 'data/raw/train_QA.csv', encoding='utf-8-sig'))}   # unit column only (question metadata)
out = []
for q in sorted(ctx):
    v = rafr_enrich_or_fallback(ctx[q], [], M, inv, prov, answer_unit=units.get(q, ''), fts_db_path=lr.FTS)
    ret = v.get('retrieval') or {}
    out.append({'qid': q, 'A_blank': str(A[q].get('answer_value')) == 'is_blank', 'triggered': bool(ret.get('triggered')),
                'need': (ret.get('visual_need') or {}).get('need_level'), 'status': v['status'],
                'cands': [(c.get('document_id'), c.get('page')) for c in ret.get('candidates') or []],
                'cached': sum(prov(c) is not None for c in ret.get('candidates') or [])})
Path(__file__).with_name('DIAGNOSIS_EXPOSED.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in out))
for r in out:
    if r['triggered']: print(r['qid'], r['need'], r['status'], 'cands', len(r['cands']), 'cached', r['cached'], 'A_blank', r['A_blank'])
print('n', len(out), 'triggered', sum(r['triggered'] for r in out), 'enriched', sum(r['status'] != 'fallback' for r in out), 'A blanks', sum(r['A_blank'] for r in out))
