"""Matched answer-stage test of the evidence-placement fix. Baseline = saved production-like predictions on the SAME request; variant = that
request with post-contract evidence moved into the Context block. Gold only via the 119-id allowlist (scoring only)."""
import os, sys, json, re
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, W); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M)
import allowlist as al
from decimal import Decimal
from pathlib import Path
from wattbot.cp_evidence_placement import relocate_trailing_evidence
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/placement_run')
FLOOR = Decimal('1.845125'); CAP = Decimal('1.912354'); ALLOW = CAP - FLOOR
RV = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_run/outputs/research/sprint_20261202/retry_validation/run')


def items():
    reqs, base = {}, {}
    for run in ('sl_run', 'sl_run2'):
        for l in open(D / run / 'requests.jsonl'):
            x = json.loads(l)
            if x['stage'] == 'm1:1': reqs[x['question_id']] = x['request']
        for l in open(D / run / 'sl_predictions.jsonl'):
            r = json.loads(l); base[r['question_id']] = r['prediction']
    for l in open(RV / 'requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1' and x['question_id'] == 'q221': reqs['q221'] = x['request']
    for l in open(RV / 'mock_predictions.jsonl'):
        r = json.loads(l)
        if r['question_id'] == 'q221': base['q221'] = r['prediction']
    out = []
    for q in ['q221'] + sorted(k for k in reqs if k != 'q221'):
        if q not in G or q not in base: continue
        new, rc = relocate_trailing_evidence(reqs[q])
        if rc['status'] == 'moved': out.append((q, new, base[q]))
    return out


def run():
    import repro.stage15.stage15_runner as s15
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
    from repro.cp_runtime.verifier_stage import apply_verifier
    from wattbot.cp_inference import run_cp_answer_stage
    from wattbot.cp_api_verifier import CITATION_VERIFIER_SYSTEM
    _o = s15.ROOT; s15.ROOT = Path(M); KEY = s15._load_openrouter_key(); s15.ROOT = _o
    meta = load_metadata_index()
    runner = CPProfileRun(out_dir=OUT, cap=CAP, transport=http_transport(KEY), existing_reservation=FLOOR)
    done = {json.loads(l)['qid'] for l in open(OUT / 'results.jsonl')} if (OUT / 'results.jsonl').exists() else set()
    for q, req, base in items():
        if q in done: continue
        spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
        if spent > ALLOW - Decimal('0.008'): print('STOP budget', spent); break
        g = G[q]; unit = g.get('answer_unit') or 'is_blank'; n = {'n': 0}
        def dispatch(body, q=q):
            n['n'] += 1; l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
            return runner._dispatch(body, qid=q, stage=f"{'layer2' if l2 else 'm1'}:{n['n']}")[0]
        def vfn(eff, raw, q=q, unit=unit):
            return apply_verifier(eff, raw, g['question'], unit, parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                  visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
        out = run_cp_answer_stage(req, g['question'], unit, candidate_v2=True, metadata_index=meta, dispatch=dispatch, parse_native_answer=parse_native_answer,
                                  validate_and_ground_citations=validate_and_ground_citations, serialize=lambda x: x, verifier=vfn)
        with open(OUT / 'results.jsonl', 'a') as f:
            f.write(json.dumps({'qid': q, 'base': base, 'new': out['output'], 'samples': [str(s['parsed'].get('answer_value')) for s in out['samples']]}, default=str) + '\n')
        print(q, 'base', base.get('answer_value'), '-> new', out['output'].get('answer_value'), flush=True)
    print(json.dumps(runner.ledger.summary()))


def score():
    import Score as sc
    from repro.stage17.submit_pipeline import parse_ref_id_list
    def s(q, p):
        g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; r = 'is_blank' if (blank or not rl) else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
        return 0.75 * float(b['val']) + 0.20 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0)), bool(b['val']), sc.ref_prf(g['ref_id'], r)[2]
    rows = [json.loads(l) for l in open(OUT / 'results.jsonl')]
    tb = tn = 0; ab = an = 0; fb = fn = 0; w = l = 0
    for r in rows:
        b, vb, f1b = s(r['qid'], r['base']); n, vn, f1n = s(r['qid'], r['new']); tb += b; tn += n; ab += vb; an += vn; fb += f1b; fn += f1n
        if n > b + 1e-9: w += 1
        if n < b - 1e-9: l += 1
        if abs(n - b) > 1e-9: print('  ', r['qid'], G[r['qid']].get('Cohort'), 'gold', G[r['qid']]['answer_value'], '| base', r['base'].get('answer_value'), round(b, 3), '-> new', r['new'].get('answer_value'), round(n, 3))
    k = len(rows); print(f'N={k} mean {tb/k:.4f} -> {tn/k:.4f} | net {tn-tb:+.4f} | wins {w} losses {l} | acc {ab}/{k} -> {an}/{k} | F1 {fb/k:.3f} -> {fn/k:.3f}')
    led = json.load(open(OUT / 'mock_ledger.json'))['entries']
    print('spend', round(sum(float(e.get('actual_cost_usd') or 0) for e in led), 6), '| non-completed', [e['status'] for e in led if e['status'] != 'completed'])


if __name__ == '__main__':
    {'run': run, 'score': score}[sys.argv[1]]()
