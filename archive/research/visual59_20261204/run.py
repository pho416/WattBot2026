"""API visual re-extraction for the 59 answered test questions whose live A1-E0 extraction failed at run time (gpu_unavailable).

Set (IDS.txt): answered rows of submission_final_20261203 whose final record (partial_0899 FINAL_PREDICTIONS) has a
live_a1_e0_failed trace, minus q379/q412 (already recovered) and q346/q373 (already re-extracted for their own question) = 59.
Context: the exact final A context (submission_20261202 m1:1 request; visible ref_id sets verified equal for 59/59).
Per question: RAFR (unchanged) over that context with the API A1-E0 backend (a1e0_api: qwen/qwen3.5-9b, frozen prompt, receipts reused
only for the same question). If RAFR admits a figure: ONE production M1 call (same request parameters) on the enriched context.
Decision rule (fixed before running): audit only. No submission row is changed; changed values are reported as audit findings.
Budget: dedicated hard cap file SHARED_CAP.json (USD 0.10); per-call reservations; no paid retries.
  run.py --worker I --workers K --cap-usd 0.10
"""
import argparse, glob, json, os, re, sys
from decimal import Decimal
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
M1_RES = __import__('decimal').Decimal('0.01')   # strict bound: max_price prompt 0.036/M, completion 0.5/M, max_tokens 8192 -> <= 0.0064 even at 64k prompt tokens
HERE = M / 'outputs/research/visual59_20261204'; os.chdir(M); sys.path.insert(0, str(M)); os.environ['WATTBOT_ASSET_ROOT'] = str(M)
import wattbot
wattbot.__path__.append(str(W / 'wattbot'))


def _load(name, path):
    import importlib.util
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def main(argv):
    ap = argparse.ArgumentParser(); ap.add_argument('--worker', type=int, required=True); ap.add_argument('--workers', type=int, required=True)
    ap.add_argument('--cap-usd', required=True); a = ap.parse_args(argv)
    regen = _load('evirag_retrieval_regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py')
    api = _load('a1e0_api', W / 'repro/cp_runtime/a1e0_api.py')
    import repro.stage15.stage15_runner as s15
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, build_cached_v6_receipt_provider, RAFR_OUT_DIR
    from repro.stage14_rafr.figure_inventory import build_figure_inventory
    from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
    from repro.stage13 import lexical_ranking as lr
    import csv
    ids = [q for k, q in enumerate(open(HERE / 'IDS.txt').read().split()) if k % a.workers == a.worker]
    tq = {r['id']: r for r in csv.DictReader(open(M / 'data/raw/test_Q.csv', encoding='utf-8-sig'))}
    fin = {r['id']: r for r in csv.DictReader(open(M / 'outputs/submission_final_20261203/submission_final.csv'))}
    reqs = {}
    for f in glob.glob(str(M / 'outputs/submission_20261202/**/requests.jsonl'), recursive=True):
        for l in open(f):
            d = json.loads(l)
            if d['question_id'] in ids and d['stage'] == 'm1:1': reqs[d['question_id']] = d['request']
    wd = HERE / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    cap = regen.SharedCap(HERE / 'SHARED_CAP.json', Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=wd / 'calls', cap=Decimal(a.cap_usd), transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    send = http_transport(s15._load_openrouter_key()); meta = load_metadata_index()
    inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
    prov_cached = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[M / 'outputs/research/evidence_recovery_20261203/vcache/a1_e0_receipts'], perception_method='a1_e0')
    ck = wd / 'records.jsonl'
    done = {json.loads(l)['qid'] for f in HERE.glob('worker_*/records.jsonl') for l in open(f) if json.loads(l).get('status') == 'completed'}
    for q in ids:
        if q in done: continue
        question, unit = tq[q]['question'], (tq[q]['answer_unit'] or 'is_blank').strip() or 'is_blank'
        req = reqs[q]; rec = {'qid': q, 'final_value': fin[q]['answer_value'], 'final_ref': fin[q]['ref_id']}
        try:
            trace = []
            prov = api.make_provider(cached_provider=prov_cached, question=question, cache_dir=HERE / 'vcache_api', root=M, send=send, cap=cap, trace=trace, use_cache=True)
            v = rafr_enrich_or_fallback(req, [], M, inv, prov, answer_unit=unit, fts_db_path=lr.FTS)
            rec['visual'] = {'status': v['status'], 'reason': v.get('reason'), 'selected': (v.get('selected') or {}).get('figure') if v.get('selected') else None,
                             'trace': trace}
            if v['status'] != 'fallback':
                body = v['body']; cap.reserve(M1_RES); before = Decimal(runner.ledger.summary()['total_committed_usd'])
                try: resp = runner._dispatch(body, qid=q, stage='m1_visual')[0]
                except BaseException: cap.settle(M1_RES, M1_RES); raise
                cap.settle(Decimal(runner.ledger.summary()['total_committed_usd']) - before, M1_RES)
                raw = ((resp.get('choices') or [{}])[0].get('message') or {}).get('content') or ''
                p = parse_native_answer(raw, question, unit, deterministic_v2=True)
                visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', body['messages'][1]['content']))
                g, _ = validate_and_ground_citations(p, visible_refs=visible, metadata_index=meta)
                rec.update(visual_answer={'answer_value': g.get('answer_value'), 'ref_id': g.get('ref_id')}, raw=raw,
                           changed=str(g.get('answer_value')) != str(fin[q]['answer_value']))
            rec['status'] = 'completed'
        except regen.CapReached as ex:
            print('CAP REACHED', q, ex, flush=True); break
        except Exception as ex:
            rec.update(status='error', error=f'{type(ex).__name__}: {ex}'[:300])
        with open(ck, 'a') as f: f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
        print(q, rec['status'], (rec.get('visual') or {}).get('status'), (rec.get('visual') or {}).get('reason'), '|', rec['final_value'][:20], '->', (rec.get('visual_answer') or {}).get('answer_value'), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
