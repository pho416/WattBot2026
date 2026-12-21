"""Fidelity of API A1-E0 vs production A1-E0 receipts on the 13 test questions where cached production receipts admitted a figure."""
import json, sys, glob, importlib.util, re
from pathlib import Path
from decimal import Decimal
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
sys.path.insert(0, str(M)); import os; os.chdir(M)
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
regen = load('regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py'); api = load('a1api', W / 'repro/cp_runtime/a1e0_api.py')
import repro.stage15.stage15_runner as s15
from repro.cp_runtime.run_profile import http_transport
from repro.stage17.submit_pipeline import build_cached_v6_receipt_provider, RAFR_OUT_DIR
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
from repro.stage13 import lexical_ranking as lr
E = M / 'outputs/research/evidence_recovery_20261203'
cap = regen.SharedCap(E / 'SHARED_CAP_P2.json', Decimal('0.30'))
send = http_transport(s15._load_openrouter_key())
inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
cached = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[E / 'vcache/a1_e0_receipts'], perception_method='a1_e0')
D = [json.loads(l) for l in open(E / 'DIAGNOSIS.jsonl')]
targets = [r['qid'] for r in D if r['split'] == 'test' and (r.get('vis_enr') or {}).get('status') not in ('fallback', None) and 'error' not in r['vis_enr']]
recs = {}
for f in glob.glob(str(M / 'outputs/submission_evirag_retrieval_20261202/worker_*/predictions.jsonl')):
    for l in open(f): x = json.loads(l); recs[x['question_id']] = x
plan = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/submission_evirag_retrieval_20261202/PLAN.jsonl')}
out = []
for q in targets:
    it = plan[q]; body = recs[q].get('enriched_request') or it['request']
    a = rafr_enrich_or_fallback(body, [], M, inv, cached, answer_unit=it['answer_unit'], fts_db_path=lr.FTS)
    trace = []
    prov = api.make_provider(cached_provider=None, question=it['question'], cache_dir=E / 'vcache_api', root=M, send=send, cap=cap, trace=trace, use_cache=False)
    b = rafr_enrich_or_fallback(body, [], M, inv, prov, answer_unit=it['answer_unit'], fts_db_path=lr.FTS)
    tail = lambda v: v['body']['messages'][1]['content'][len(body['messages'][1]['content'].split('\n\nReturn STRICT JSON')[0]):][:600] if v['status'] != 'fallback' else ''
    nums = lambda t: set(re.findall(r'\d[\d,]*(?:\.\d+)?', t))
    ta, tb = tail(a), tail(b)
    row = {'qid': q, 'prod_status': a['status'], 'prod_fig': (a.get('selected') or {}).get('figure') if a.get('selected') else None,
           'api_status': b['status'], 'api_fig': (b.get('selected') or {}).get('figure') if b.get('selected') else None, 'api_reason': b.get('reason'),
           'num_overlap': f"{len(nums(ta) & nums(tb))}/{len(nums(ta))}", 'trace': trace}
    out.append(row); print(json.dumps({k: v for k, v in row.items() if k != 'trace'}), flush=True)
(E / 'VIS_API_FIDELITY.json').write_text(json.dumps(out, indent=1))
print(open(E / 'SHARED_CAP_P2.json').read())
