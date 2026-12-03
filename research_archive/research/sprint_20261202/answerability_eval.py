"""Answerability verifier validation on exposed questions only (gold via the 119-id allowlist, never at runtime).
natural: saved Phase 2 predictions + their exact M1 requests, and dev SL predictions + rebuilt (hash-verified) contexts + source-local snippets.
traps: context-level traps = an exposed question with ONE element altered (entity/year/scope/role); the original answer, explanation, citations and
context are kept, so a correct verifier must abstain. Synthetic, diagnostic only."""
import os, sys, json, copy, time
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
sys.path.insert(0, W); os.chdir(M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M)
import allowlist as al
from decimal import Decimal
from pathlib import Path
from wattbot.cp_answerability import verify_answerability
from wattbot.common import digest
G = al.gold(); SET = sys.argv[1]; OUT = Path(M + f'/outputs/research/sprint_20261202/answerability_{SET}')
FLOOR = Decimal('1.406607') + {'natural': Decimal(0), 'traps': Decimal('0.10'), 'indep': Decimal('0.15')}[SET]
ALLOW = {'natural': Decimal('0.10'), 'traps': Decimal('0.05'), 'indep': Decimal('0.05')}[SET]
NARROW = ('entity', 'time') if SET == 'indep' else None; CAP = FLOOR + ALLOW + Decimal('0.041845')
TRAPS = [('q022', 'GPT-3', 'GPT-2', 'entity'), ('q044', 'in 2014', 'in 2009', 'time'), ('q046', 'in 2023', 'in 2019', 'time'),
         ('q105', 'Between 2010 and 2014', 'Between 2002 and 2006', 'time'), ('q110', 'did NVIDIA ship', 'did AMD ship', 'entity'),
         ('q119', 'in 2018', 'in 2011', 'time'), ('q206', 'object detection', 'video generation', 'scope'),
         ('q209', 'did Google claim', 'did Meta claim', 'entity'), ('q217', 'rare-earth materials', 'lithium', 'entity'),
         ('q230', 'by 2035', 'by 2050', 'time'), ('q288', 'between 2014 and 2016', 'between 1995 and 1997', 'time'),
         ('q365', 'how much energy was consumed in total, in kWh', 'how much water was consumed in total, in kWh', 'attribute'),
         ('q422', 'may Illinois divert from Lake Michigan', 'may Wisconsin divert from Lake Superior', 'entity'),
         ('q429', 'reducing LLM energy use and carbon emissions', 'reducing LLM water consumption', 'attribute'),
         ('q465', 'NVIDIA H20', 'NVIDIA B200', 'entity'), ('q470', 'electric delivery vans', 'electric delivery drones', 'entity'),
         ('q489', '(RM2)', '(RM5)', 'entity'), ('q514', 'Llama2-70b model', 'Falcon-180B model', 'entity'),
         ('q538', 'on 2 NVIDIA A100 GPUs', 'on 2 NVIDIA V100 GPUs', 'entity'), ('q570', 'NVIDIA A40 GPU', 'NVIDIA T4 GPU', 'entity'),
         ('q433', 'in the same family generation', 'in the Claude 3 family', 'entity'), ('q494', 'financial sentiment case study', 'medical imaging case study', 'scope')]


def natural():
    out = {}
    reqs = {}
    for l in open('outputs/research/phase2_live_eval_20261201/run/requests.jsonl'):
        r = json.loads(l)
        if r['stage'] == 'm1:1': reqs[r['question_id']] = r['request']
    for l in open('outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl'):
        r = json.loads(l); q = r['question_id']
        if q in G and q in reqs: out[q] = (reqs[q], r['prediction'], 'phase2')
    from repro.stage13 import lexical_ranking as lr
    from wattbot.cp_source_local import source_local_recover
    dev = {json.loads(l)['question_id']: json.loads(l) for l in open('outputs/research/canonical_candidate_v2_59q_dev_20261201/mock_predictions.jsonl')}
    sl = {json.loads(l)['question_id']: json.loads(l) for l in open('outputs/research/phase2_failure_analysis_20261202/sl_dev_run/sl_predictions.jsonl')}
    A = Path('outputs/research/phase2_failure_analysis_20261202/intervention_a')
    for b in ('build_B_dev', 'build_sprint_dev'):
        for l in open(A / b / 'checkpoint_validate_dry_run.jsonl'):
            r = json.loads(l); q = r['question_id']
            if q in sl and q in dev and q in G and digest(r['final_request']) == dev[q]['request_sha256']:
                req, _ = source_local_recover(r['final_request'], dev[q]['planner_repair']['final_queries'], fts_db_path=Path(M) / lr.FTS.relative_to(lr.ROOT))
                out[q] = (req, sl[q]['prediction'], 'dev')
    return {q: v for q, v in out.items() if str(v[1].get('answer_value')) != 'is_blank'}


def indep():
    """Held-out naturals: dev questions NOT in the natural set, contexts rebuilt offline and hash-equal to the dev production request."""
    import glob
    used = set(natural())
    dev = {json.loads(l)['question_id']: json.loads(l) for l in open('outputs/research/canonical_candidate_v2_59q_dev_20261201/mock_predictions.jsonl')}
    out = {}
    for f in glob.glob('outputs/research/phase2_failure_analysis_20261202/intervention_a/*/checkpoint_validate_dry_run.jsonl'):
        for l in open(f):
            r = json.loads(l); q = r['question_id']
            if q in used or q in out or q not in G or q not in dev: continue
            if digest(r['final_request']) == dev[q]['request_sha256'] and str(dev[q]['prediction'].get('answer_value')) != 'is_blank':
                out[q] = (r['final_request'], dev[q]['prediction'], 'dev_indep')
    return out


def run():
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    _o = s15.ROOT; s15.ROOT = Path(M); KEY = s15._load_openrouter_key(); s15.ROOT = _o
    runner = CPProfileRun(out_dir=OUT, cap=CAP, transport=http_transport(KEY), existing_reservation=FLOOR)
    nat = natural()
    if SET == 'natural':
        items = [(q, q, G[q]['question'], v) for q, v in sorted(nat.items())]
    elif SET == 'indep':
        items = [(q, q, G[q]['question'], v) for q, v in sorted(indep().items())]
    else:
        items = []
        for base, old, new, kind in TRAPS:
            assert old in G[base]['question'], (base, old)
            items.append((base + '_trap', base, G[base]['question'].replace(old, new), nat[base]))
    done = {json.loads(l)['id'] for l in open(OUT / 'results.jsonl')} if (OUT / 'results.jsonl').exists() else set()
    for iid, base, question, (req, pred, src) in items:
        if iid in done: continue
        spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
        if spent > ALLOW - Decimal('0.006'): print('STOP budget', spent); break
        k = {'n': 0}
        def dispatch(body, iid=iid):
            k['n'] += 1
            return runner._dispatch(body, qid=iid, stage=f'ans:{k["n"]}')[0]
        t0 = time.time()
        new, rc = verify_answerability(req, question, G[base].get('answer_unit') or 'is_blank', pred, dispatch=dispatch, abstain_elements=NARROW)
        rec = {'id': iid, 'base': base, 'src': src, 'question': question, 'decision': rc['decision'], 'stage1': rc['stage1'], 'stage2': rc['stage2'],
               'error': rc.get('error'), 'original': pred, 'new': new, 'seconds': round(time.time() - t0, 1)}
        with open(OUT / 'results.jsonl', 'a') as f: f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(iid, rc['decision'], (rc['stage1'] or {}).get('verdict'), (rc['stage2'] or {}).get('decision'), flush=True)
    print(json.dumps(runner.ledger.summary()))


if __name__ == '__main__':
    run()
