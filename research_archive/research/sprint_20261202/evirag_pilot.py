"""Matched answer-stage pilot: production E5 (saved source-local predictions on the identical request) vs EviRAG strategy-diverse E5 on the same
request; verifier + Layer 2 as production. 30 exposed questions: all imperfect + hash-ordered controls. Gold only for scoring (allowlist)."""
import os, sys, json, re, glob, hashlib, statistics as st
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, W); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M); sys.path.insert(3, M + '/data/raw')
import allowlist as al
from decimal import Decimal
from pathlib import Path
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/evirag_pilot')
F0 = Decimal('3.248940'); SLICE = Decimal('0.05')


def items():
    reqs, base = {}, {}
    for run in ('sl_run', 'sl_run2'):
        for l in open(D / run / 'requests.jsonl'):
            x = json.loads(l)
            if x['stage'] == 'm1:1': reqs.setdefault(x['question_id'], x['request'])
        for l in open(D / run / 'sl_predictions.jsonl'):
            r = json.loads(l); base[r['question_id']] = r['prediction']
    return reqs, base


def score_pred(q, p):
    import Score as sc
    from repro.stage17.submit_pipeline import parse_ref_id_list
    g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; rr = 'is_blank' if (blank or not rl) else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': rr,
                        'ref_url': 'is_blank' if blank else 'x', 'supporting_materials': 'is_blank' if blank else 'x'})
    return 0.75 * float(b['val']) + 0.20 * sc.ref_prf(g['ref_id'], rr)[2] + 0.05 * float(b.get('na', 0)), float(b['val'])


def selection():
    reqs, base = items()
    qs = sorted(q for q in reqs if q in base and q in G)
    bad = [q for q in qs if score_pred(q, base[q])[0] < 0.999]
    good = sorted((q for q in qs if q not in bad), key=lambda q: hashlib.sha1(q.encode()).hexdigest())[:30 - len(bad)]
    return bad + good


def run(shard, nshards):
    import repro.stage15.stage15_runner as s15
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
    from repro.cp_runtime.verifier_stage import apply_verifier
    from wattbot.cp_api_verifier import CITATION_VERIFIER_SYSTEM
    from wattbot.cp_evirag_e5 import run_evirag_answer_stage
    s15.ROOT = Path(M); meta = load_metadata_index(); reqs, base = items()
    od = OUT / f'shard_{shard}'; od.mkdir(parents=True, exist_ok=True); floor = F0 + SLICE * shard
    runner = CPProfileRun(out_dir=od, cap=floor + SLICE + Decimal('0.041845'), transport=http_transport(s15._load_openrouter_key()), existing_reservation=floor)
    done = {json.loads(l)['qid'] for f in glob.glob(str(OUT / 'shard_*/results.jsonl')) for l in open(f)}
    for q in selection()[shard::nshards]:
        if q in done: continue
        spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
        if spent > SLICE - Decimal('0.008'): print('STOP slice', flush=True); return
        g = G[q]; unit = g.get('answer_unit') or 'is_blank'; n = {'n': 0}
        def dispatch(body, q=q):
            n['n'] += 1; l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
            return runner._dispatch(body, qid=q, stage=f"{'layer2' if l2 else 'm1'}:{n['n']}")[0]
        def vfn(eff, raw, g=g, unit=unit):
            return apply_verifier(eff, raw, g['question'], unit, parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                  visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
        out = run_evirag_answer_stage(reqs[q], g['question'], unit, metadata_index=meta, dispatch=dispatch, parse_native_answer=parse_native_answer,
                                      validate_and_ground_citations=validate_and_ground_citations, serialize=lambda x: x, verifier=vfn)
        with open(od / 'results.jsonl', 'a') as fh:
            fh.write(json.dumps({'qid': q, 'pred': out['output'], 'selection': out['selection'], 'samples': [(s['strategy'], str(s['parsed'].get('answer_value'))) for s in out['samples']]}, default=str) + '\n')
        print(shard, q, out['output'].get('answer_value'), flush=True)
    print('DONE', json.dumps(runner.ledger.summary()), flush=True)


def score():
    reqs, base = items(); rows = [json.loads(l) for f in glob.glob(str(OUT / 'shard_*/results.jsonl')) for l in open(f)]
    d = []; ab = an = 0
    for r in rows:
        q = r['qid']; b, vb = score_pred(q, base[q]); n_, vn = score_pred(q, r['pred']); d.append(n_ - b); ab += vb; an += vn
        if abs(n_ - b) > 1e-9: print(f"  {q} {G[q].get('Cohort')} gold {G[q]['answer_value']!r:24} prod {base[q].get('answer_value')!r:26} {b:.2f} -> evirag {r['pred'].get('answer_value')!r:26} {n_:.2f} | samples {r['samples']}")
    k = len(d)
    print(f"n={k} | production E5 {sum(score_pred(r['qid'], base[r['qid']])[0] for r in rows)/k:.4f} -> EviRAG-E5 {sum(score_pred(r['qid'], r['pred'])[0] for r in rows)/k:.4f} | mean diff {st.mean(d):+.4f} (s.e. {st.stdev(d)/k**0.5:.4f}) | better {sum(x>1e-9 for x in d)} worse {sum(x<-1e-9 for x in d)} | value acc {int(ab)}/{k} -> {int(an)}/{k}")
    import collections
    print('selection decisions', collections.Counter(r['selection'].get('decision') for r in rows), '| calls per question', round(st.mean(len(r['samples']) for r in rows), 2))
    sp = sum(float(e.get('actual_cost_usd') or 0) for f in glob.glob(str(OUT / 'shard_*/mock_ledger.json')) for e in json.load(open(f))['entries'] if e['status'] == 'completed')
    print('spend', round(sp, 6))


if __name__ == '__main__':
    run(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == 'run' else score()
