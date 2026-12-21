"""Slot-boundary verifier on SAVED final predictions (no M1/planner/retrieval rerun). Gold only through the 119-id allowlist.
Reads from the main tree, imports code from the sprint worktree (script dir / PYTHONPATH), writes only under sprint_20261202/."""
import os, sys, json, re
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
sys.path.insert(0, W); os.chdir(M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M)
import allowlist as al
from decimal import Decimal
from pathlib import Path
import importlib
assert importlib.import_module('wattbot.cp_slot_verifier').__file__.startswith(W), 'must import the worktree copy'
from wattbot.cp_slot_verifier import apply_slot_verifier, edge_trim, applies
G = al.gold(); OUT = Path(M + '/outputs/research/sprint_20261202/slot_run')
FLOOR = Decimal('1.366138'); ALLOW = Decimal(os.environ.get('SLOT_ALLOW', '0.03')); CAP = FLOOR + ALLOW + Decimal('0.041845')
REPS = int(os.environ.get('SLOT_REPS', '3'))

def saved():
    out = {}
    for f, src in (('outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl', 'p2'), ('outputs/research/canonical_candidate_v2_59q_dev_20261201/mock_predictions.jsonl', 'dev')):
        for l in open(f):
            r = json.loads(l)
            if r['question_id'] in G: out.setdefault(r['question_id'], (src, r))
    return out

def run():
    import repro.stage15.stage15_runner as s15
    _old = s15.ROOT; s15.ROOT = Path(M)          # the existing loader reads ROOT/.env.openrouter; the worktree has no copy of the credentials file
    KEY = s15._load_openrouter_key(); s15.ROOT = _old
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    pool = saved()
    # the M1 request body shape (model/params/provider) is taken from a saved Phase 2 request
    shape = None
    for l in open('outputs/research/phase2_live_eval_20261201/run/requests.jsonl'):
        r = json.loads(l)
        if r['stage'] == 'm1:1': shape = r['request']; break
    runner = CPProfileRun(out_dir=OUT, cap=CAP, transport=http_transport(KEY), existing_reservation=FLOOR)
    cases = []
    for q, (src, r) in sorted(pool.items()):
        g = G[q]; unit = g.get('answer_unit') or 'is_blank'
        if not applies(g['question'], unit): continue
        p = r['prediction']; raw = json.dumps({'explanation': p.get('explanation'), 'answer': p.get('answer'), 'answer_value': p.get('answer_value'), 'ref_id': p.get('ref_id')})
        if edge_trim(g['question'], str(p.get('answer_value') or '')) is None: continue
        cases.append((q, src, raw))
    print('gated cases', [c[0] for c in cases], flush=True)
    res = []
    for q, src, raw in cases:
        for k in range(REPS):
            n = {'n': 0}
            def dispatch(body, q=q, k=k):
                return runner._dispatch(body, qid=q, stage=f'slot:{k}')[0]
            out, rc = apply_slot_verifier(shape, raw, G[q]['question'], G[q].get('answer_unit') or 'is_blank', dispatch=dispatch)
            res.append({'qid': q, 'rep': k, 'status': rc['status'], 'choice': rc.get('choice'), 'a': rc.get('option_a'), 'b': rc.get('option_b'), 'applied': rc['applied'], 'reason': (rc.get('response') or '')[:300]})
            print(q, k, rc['status'], rc.get('choice'), flush=True)
    json.dump(res, open(OUT / 'slot_results.json', 'w'), indent=1)
    print(json.dumps(runner.ledger.summary()))

if __name__ == '__main__':
    run()
