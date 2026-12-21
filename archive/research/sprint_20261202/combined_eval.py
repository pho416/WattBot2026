"""Combined challenger (source-local recovery [already in predictions] + slot-boundary verifier) on the saved source-local final predictions.
Baseline arm = those same predictions without the slot verifier (so the slot verifier's effect is isolated). Gold only via allowlist."""
import os, sys, json, re
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
sys.path.insert(0, W); os.chdir(M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M)
import allowlist as al
from decimal import Decimal
from pathlib import Path
from wattbot.cp_slot_verifier import apply_slot_verifier, edge_trim, applies
import Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
G = al.gold(); D = M + '/outputs/research/phase2_failure_analysis_20261202/'
OUT = Path(M + '/outputs/research/sprint_20261202/combined_run')
FLOOR = Decimal('1.406098'); ALLOW = Decimal('0.03'); CAP = FLOOR + ALLOW + Decimal('0.041845')

def preds():
    out = {}
    for f in ('sl_run/sl_predictions.jsonl', 'sl_run2/sl_predictions.jsonl', 'sl_dev_run/sl_predictions.jsonl'):
        for l in open(D + f):
            r = json.loads(l); out[r['question_id']] = r
    return out

def score(q, p):
    g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': p.get('answer_value'), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r}); f1 = sc.ref_prf(g['ref_id'], r)[2]
    return round(0.75 * float(b['val']) + 0.20 * float(f1) + 0.05 * float(b.get('na', 0)), 4), bool(b['val']), float(f1)

def run():
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    _old = s15.ROOT; s15.ROOT = Path(M); KEY = s15._load_openrouter_key(); s15.ROOT = _old
    shape = None
    for l in open(M + '/outputs/research/phase2_live_eval_20261201/run/requests.jsonl'):
        r = json.loads(l)
        if r['stage'] == 'm1:1': shape = r['request']; break
    runner = CPProfileRun(out_dir=OUT, cap=CAP, transport=http_transport(KEY), existing_reservation=FLOOR)
    P = preds(); rows = []
    for q, r in sorted(P.items()):
        g = G[q]; p = r['prediction']; unit = g.get('answer_unit') or 'is_blank'
        raw = json.dumps({'explanation': p.get('explanation'), 'answer': p.get('answer'), 'answer_value': p.get('answer_value'), 'ref_id': p.get('ref_id')})
        out, rc = apply_slot_verifier(shape, raw, g['question'], unit, dispatch=lambda body, q=q: runner._dispatch(body, qid=q, stage='slot:0')[0])
        newp = json.loads(out); b = score(q, p); n = score(q, newp)
        rows.append({'qid': q, 'status': rc['status'], 'choice': rc.get('choice'), 'a': rc.get('option_a'), 'b': rc.get('option_b'), 'base': b[0], 'new': n[0], 'gold': g['answer_value']})
        if rc['status'] != 'not_applicable': print(q, rc['status'], rc.get('choice'), repr(rc.get('option_a')), '->', repr(newp.get('answer_value')), b[0], '->', n[0], flush=True)
    json.dump(rows, open(OUT / 'combined_results.json', 'w'), indent=1)
    n = len(rows); print(f"N={n} slot-verifier off mean {sum(r['base'] for r in rows)/n:.4f} -> on {sum(r['new'] for r in rows)/n:.4f} | applied {sum(r['status']=='trimmed' for r in rows)}")
    print(json.dumps(runner.ledger.summary()))

if __name__ == '__main__':
    run()
