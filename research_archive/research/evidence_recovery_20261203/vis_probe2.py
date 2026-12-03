import json, sys, time, csv, re
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M))
from repro.stage17.submit_pipeline import build_cached_v6_receipt_provider, RAFR_OUT_DIR
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
from repro.stage13 import lexical_ranking as lr
import importlib.util
spec = importlib.util.spec_from_file_location('a1', '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint/repro/cp_runtime/a1e0_single_gpu.py'); a1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(a1)
E = M / 'outputs/research/evidence_recovery_20261203'
inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
cached = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[E / 'vcache/a1_e0_receipts'], perception_method='a1_e0')
q = sys.argv[1]
D = M / 'outputs/research/phase2_failure_analysis_20261202'
req = next(json.loads(l)['request'] for run in ('sl_run', 'sl_run2') for l in open(D / run / 'requests.jsonl') if json.loads(l)['question_id'] == q and json.loads(l)['stage'] == 'm1:1')
row = {r['id']: r for r in csv.DictReader(open(M / 'data/raw/train_QA.csv', encoding='utf-8-sig'))}[q]
trace = []
prov = a1.make_provider(cached_provider=cached, question=row['question'], cache_dir=E / 'vcache', root=M, trace=trace)
t = time.time()
v = rafr_enrich_or_fallback(req, [], M, inv, prov, answer_unit=row['answer_unit'], fts_db_path=lr.FTS)
print(q, 'status', v['status'], v.get('reason'), 'secs', round(time.time() - t), 'selected', (v.get('selected') or {}).get('figure') if v.get('selected') else None)
print(json.dumps(trace, default=str)[:1200])
