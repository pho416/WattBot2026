"""Matched A/B/C on the 20 exposed acceptance questions, official scorer fields, IDENTICAL post-processing for all architectures:
answer_value -> numeric normalization (submission rule); ref_id -> strict list parse; optional primary-source attribution (same resolver)
applied to every architecture or to none. Gold only via the 119-id allowlist. A = source-local production run (sl_run/sl_run2),
B = additive EviRAG role retrieval (this directory), C = unified (acceptance + retest records)."""
import glob, json, os, re, sys
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(0, M + '/data/raw')
import importlib.util as iu


def load(n, p):
    s = iu.spec_from_file_location(n, p); m = iu.module_from_spec(s); s.loader.exec_module(m); return m
nn = load('nn', W + '/repro/cp_runtime/numeric_normalize.py'); pa = load('pa', W + '/wattbot/cp_primary_attribution.py')
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
from repro.stage13 import lexical_ranking as lr
G = al.gold(); S = json.load(open('outputs/submission_unified_20261202/ACCEPTANCE_SET.json'))
IDS = S['exposed_A_wrong'] + S['exposed_gated'] + S['exposed_controls']
D = 'outputs/research/phase2_failure_analysis_20261202'
A, Areq = {}, {}
for run in ('sl_run', 'sl_run2'):
    for l in open(f'{D}/{run}/sl_predictions.jsonl'):
        r = json.loads(l); A[r['question_id']] = r
    for l in open(f'{D}/{run}/requests.jsonl'):
        x = json.loads(l)
        if x['stage'] == 'm1:1': Areq[x['question_id']] = x['request']
B = {json.loads(l)['question_id']: json.loads(l) for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl') for l in open(f)}
C = {json.loads(l)['question_id']: json.loads(l) for d in ('acceptance', 'retest') for f in sorted(glob.glob(f'outputs/submission_unified_20261202/{d}/worker_*/predictions.jsonl')) for l in open(f)}
res = pa.Resolver(M + '/data/raw/metadata.csv', lr.FTS)


def arch(q):
    a = (A[q]['prediction'], Areq[q], [s['parsed'] for s in A[q]['samples']], None)
    b = B.get(q)
    if b is not None:
        if b['status'] == 'completed':
            b = (b['prediction'], b['enriched_request'], [s['parsed'] for s in b['samples']], b)
        else:                                                    # no new evidence -> B keeps A's prediction (its frozen rule)
            b = (A[q]['prediction'], Areq[q], [], b)
    c = (C[q]['prediction'], C[q]['request'], [s['parsed'] for s in C[q]['samples']], C[q]) if q in C else None
    return {'A': a, 'B': b, 'C': c}


def official(q, p, req, attribution):
    g = G[q]
    if attribution:
        p, _ = pa.add_primary_sources(req, p, res)
    v, _ = nn.normalize_value(str(p.get('answer_value')), g.get('answer_unit') or '', g.get('question') or '')
    rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
    bits = sc.row_bits(g, {'answer_value': v, 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    f1 = float(sc.ref_prf(g['ref_id'], r)[2])
    return 0.75 * float(bits['val']) + 0.20 * f1 + 0.05 * float(bits.get('na', 0)), bool(bits['val']), f1, v


ctxkb = lambda req: round(len(req['messages'][1]['content'].encode()) / 1000, 1)  # noqa: E731
for attribution in (False, True):
    tot = {k: [0.0, 0, 0.0, 0] for k in 'ABC'}
    rows = []
    for q in IDS:
        ar = arch(q); line = [q]
        for k in 'ABC':
            if ar[k] is None: line.append(None); continue
            s, v, f1, val = official(q, ar[k][0], ar[k][1], attribution)
            tot[k][0] += s; tot[k][1] += v; tot[k][2] += f1; tot[k][3] += 1
            line.append((round(s, 3), v, val[:22], ctxkb(ar[k][1])))
        rows.append(line)
    print(f"\n==== attribution {'ON for all' if attribution else 'OFF for all'} ====")
    for k in 'ABC':
        n = tot[k][3]
        if n: print(f'{k}: n={n} official {tot[k][0]/n:.4f} | value acc {tot[k][1]}/{n} | citation F1 {tot[k][2]/n:.3f}')
    for x, y in (('B', 'A'), ('C', 'A'), ('C', 'B')):
        w = l = t = 0
        for line in rows:
            i, j = 'ABC'.index(x) + 1, 'ABC'.index(y) + 1
            if line[i] is None or line[j] is None: continue
            d = line[i][0] - line[j][0]; w += d > 1e-9; l += d < -1e-9; t += abs(d) <= 1e-9
        print(f'{x} vs {y}: wins {w} losses {l} ties {t}')
    if not attribution:
        print('\nqid   gold                    | A                      | B                      | C')
        for line in rows:
            g = str(G[line[0]]['answer_value'])[:22]
            fmt = lambda c: '-' if c is None else f"{c[0]:.3f} {'OK ' if c[1] else 'BAD'} {c[2]!r:24} {c[3]}KB"  # noqa: E731
            print(f'{line[0]} {g:<24}| {fmt(line[1])} | {fmt(line[2])} | {fmt(line[3])}')
costA = []
for run in ('sl_run', 'sl_run2'):
    for e in json.load(open(f'{D}/{run}/mock_ledger.json'))['entries']:
        if e['question_id'] in IDS and e['status'] == 'completed': costA.append(float(e.get('actual_cost_usd') or 0))
costB = sum(float(e.get('actual_cost_usd') or 0) for f in glob.glob('outputs/research/abc_matched_20261202/B/worker_*/mock_ledger.json') for e in json.load(open(f))['entries'] if e['status'] == 'completed')
costC = sum(float(C[q]['cost_usd']) for q in IDS if q in C)
nA = len(IDS)
print(f"\ncost per question (answer stage + retrieval calls): A {sum(costA)/nA:.5f} (answer stage only; planner/P1 of the original build not included) | "
      f"B {costB/max(1, len(B)):.5f} (incl. role-query call; graph on gated) | C {costC/len([q for q in IDS if q in C]):.5f} (incl. unified planner + P1)")
print('M1 samples/question: A', round(sum(len(A[q]['samples']) for q in IDS) / nA, 2), '| B', round(sum(len(B[q].get('samples') or []) for q in IDS if q in B) / max(1, len(B)), 2),
      '| C', round(sum(len(C[q]['samples']) for q in IDS if q in C) / len([q for q in IDS if q in C]), 2))
