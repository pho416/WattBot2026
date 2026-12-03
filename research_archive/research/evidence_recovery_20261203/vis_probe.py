import json, sys, time, csv
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M))
from repro.stage17.submit_pipeline import build_cached_v6_receipt_provider, RAFR_OUT_DIR
from repro.stage17.live_visual_runtime import make_unified_v6_receipt_provider
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
from repro.stage13 import lexical_ranking as lr
E = M / 'outputs/research/evidence_recovery_20261203'
inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
cached = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[E / 'vcache/a1_e0_receipts'], perception_method='a1_e0')
q = sys.argv[1]
D = M / 'outputs/research/phase2_failure_analysis_20261202'
req = next(json.loads(l)['request'] for run in ('sl_run', 'sl_run2') for l in open(D / run / 'requests.jsonl') if json.loads(l)['question_id'] == q and json.loads(l)['stage'] == 'm1:1')
unit = {r['id']: r['answer_unit'] for r in csv.DictReader(open(M / 'data/raw/train_QA.csv', encoding='utf-8-sig'))}[q]
trace = []
prov = make_unified_v6_receipt_provider(cached_provider=cached, question=req['messages'][1]['content'].split('\n')[0], enable_live_v6=True, cache_dir=E / 'vcache', trace_out=trace)
t = time.time()
v = rafr_enrich_or_fallback(req, [], M, inv, prov, answer_unit=unit, fts_db_path=lr.FTS)
print(q, 'status', v['status'], v.get('reason'), 'secs', round(time.time() - t), 'selected', (v.get('selected') or {}).get('figure') if v.get('selected') else None)
print(json.dumps(trace, default=str)[:1500])
print([ (a.get('figure_id'), a.get('decision') or a.get('status'), a.get('reason')) for a in v.get('attempts') or []])
