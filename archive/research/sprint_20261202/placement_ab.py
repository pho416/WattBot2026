"""Paired placement experiment on ALL affected exposed questions: arm A = unchanged request, arm B = evidence relocated into the Context block.
Both arms freshly sampled with the production answer stage (Scope v2 request as saved, E5 tolerance, verifier, Layer 2). Replicates r=0,1.
Usage: placement_ab.py run SHARD NSHARDS  |  placement_ab.py score. Each shard has its own ledger with a disjoint allowance slice."""
import os, sys, json, re, glob
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, W); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M)
import allowlist as al
from decimal import Decimal
from pathlib import Path
from wattbot.cp_evidence_placement import relocate_trailing_evidence
from wattbot.cp_scope_v2 import make_scope_v2_request
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/placement_ab')
F0 = Decimal('1.878752'); SLICE = Decimal('0.20'); REPS = 2


def items():
    out = {}
    for f in sorted(glob.glob(str(D / 'sl_run*/requests.jsonl'))):
        for l in open(f):
            x = json.loads(l)
            if x['stage'] == 'm1:1' and x['question_id'] in G: out.setdefault(x['question_id'], x['request'])
    for f in sorted(glob.glob(str(D / 'intervention_a/*/checkpoint_validate_dry_run.jsonl'))):
        for l in open(f):
            r = json.loads(l); q = r['question_id']
            if q in G and q not in out: out[q] = make_scope_v2_request(r['final_request'], enabled=True)
    res = []
    for q in sorted(out):
        new, rc = relocate_trailing_evidence(out[q])
        if rc['status'] == 'moved': res.append((q, out[q], new))
    return res


def run(shard, nshards, items_shard=None):
    import repro.stage15.stage15_runner as s15
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
    from repro.cp_runtime.verifier_stage import apply_verifier
    from wattbot.cp_inference import run_cp_answer_stage
    from wattbot.cp_api_verifier import CITATION_VERIFIER_SYSTEM
    _o = s15.ROOT; s15.ROOT = Path(M); KEY = s15._load_openrouter_key(); s15.ROOT = _o
    meta = load_metadata_index(); od = OUT / f'shard_{shard}'; od.mkdir(parents=True, exist_ok=True)
    floor = F0 + SLICE * shard
    runner = CPProfileRun(out_dir=od, cap=floor + SLICE + Decimal('0.041845'), transport=http_transport(KEY), existing_reservation=floor)
    rp = od / 'results.jsonl'
    done = set()
    for f in glob.glob(str(OUT / 'shard_*/results.jsonl')):          # never repeat an arm-run completed by any shard (incl. a crashed one)
        done |= {(json.loads(l)['qid'], json.loads(l)['arm'], json.loads(l)['rep']) for l in open(f)}
    its = items()[(shard if items_shard is None else items_shard)::nshards]
    for rep in range(REPS):
        for q, a_req, b_req in its:
            for arm, req in (('A', a_req), ('B', b_req)):
                if (q, arm, rep) in done: continue
                spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
                if spent > SLICE - Decimal('0.012'): print('STOP slice budget', spent, flush=True); return
                g = G[q]; unit = g.get('answer_unit') or 'is_blank'; n = {'n': 0}; tag = f'{arm}{rep}'
                def dispatch(body, q=q, tag=tag):
                    n['n'] += 1; l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
                    return runner._dispatch(body, qid=q, stage=f"{tag}:{'layer2' if l2 else 'm1'}:{n['n']}")[0]
                def vfn(eff, raw, g=g, unit=unit):
                    return apply_verifier(eff, raw, g['question'], unit, parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                          visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
                out = run_cp_answer_stage(req, g['question'], unit, candidate_v2=True, metadata_index=meta, dispatch=dispatch, parse_native_answer=parse_native_answer,
                                          validate_and_ground_citations=validate_and_ground_citations, serialize=lambda x: x, verifier=vfn)
                with open(rp, 'a') as f:
                    f.write(json.dumps({'qid': q, 'arm': arm, 'rep': rep, 'pred': out['output'], 'samples': [str(s['parsed'].get('answer_value')) for s in out['samples']]}, default=str) + '\n')
                print(shard, rep, q, arm, out['output'].get('answer_value'), flush=True)
    print('DONE', json.dumps(runner.ledger.summary()), flush=True)


def score():
    import Score as sc
    from repro.stage17.submit_pipeline import parse_ref_id_list
    def s(q, p):
        g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; r = 'is_blank' if (blank or not rl) else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
        return 0.75 * float(b['val']) + 0.20 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0)), bool(b['val']), sc.ref_prf(g['ref_id'], r)[2]
    rows = []
    for f in glob.glob(str(OUT / 'shard_*/results.jsonl')): rows += [json.loads(l) for l in open(f)]
    by = {}
    for r in rows: by.setdefault((r['qid'], r['rep']), {})[r['arm']] = r
    pairs = [(k, v) for k, v in by.items() if 'A' in v and 'B' in v]
    agg = {'A': [0, 0, 0], 'B': [0, 0, 0]}; diff = []; cohort = {}
    for (q, rep), v in sorted(pairs):
        for arm in 'AB':
            sc_, ok, f1 = s(q, v[arm]['pred']); agg[arm][0] += sc_; agg[arm][1] += ok; agg[arm][2] += f1
        d = s(q, v['B']['pred'])[0] - s(q, v['A']['pred'])[0]; diff.append(d); cohort.setdefault(G[q].get('Cohort'), []).append(d)
        if abs(d) > 1e-9: print(f"  {q} rep{rep} {G[q].get('Cohort')} gold {G[q]['answer_value']!r:20} A {v['A']['pred'].get('answer_value')!r:28} B {v['B']['pred'].get('answer_value')!r:28} d={d:+.3f}")
    n = len(pairs)
    print(f"pairs {n} (questions {len({q for (q, r), _ in pairs})}) | A mean {agg['A'][0]/n:.4f} acc {agg['A'][1]}/{n} F1 {agg['A'][2]/n:.3f} | B mean {agg['B'][0]/n:.4f} acc {agg['B'][1]}/{n} F1 {agg['B'][2]/n:.3f} | mean diff {sum(diff)/n:+.4f} | B better {sum(d>1e-9 for d in diff)} worse {sum(d<-1e-9 for d in diff)}")
    for c, v in cohort.items(): print(f"  cohort {c}: pairs {len(v)} mean diff {sum(v)/len(v):+.4f}")
    import statistics
    if n > 2: print(f"  diff sd {statistics.stdev(diff):.4f} -> s.e. {statistics.stdev(diff)/n**0.5:.4f}")
    spent = 0
    for f in glob.glob(str(OUT / 'shard_*/mock_ledger.json')):
        spent += sum(float(e.get('actual_cost_usd') or 0) for e in json.load(open(f))['entries'] if e['status'] == 'completed')
    print('spend', round(spent, 6))


if __name__ == '__main__':
    run(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else None) if sys.argv[1] == 'run' else score()
