"""Oracle context ladder (DIAGNOSTIC CEILING, never production). Same production model, same request body / system prompt / settings;
only the Context block differs. A = production context (Phase 2 + source-local saved request); B = production snippets whose source is a gold
source; C = gold-source snippets that print the gold value (numeric) or contain the gold answer text (categorical), falling back to B.
Two independent M1 samples per arm (no E5/verifier/Layer 2), scored with the official Score.py. Gold via the 119-id allowlist only."""
import os, sys, json, re, copy, glob
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import allowlist as al
from decimal import Decimal
from pathlib import Path
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/oracle_ladder')
F0 = Decimal('2.391543'); SLICE = Decimal('0.15'); REPS = 2
TAIL = '\n\nReturn STRICT JSON'


def gold_refs(q): return set(re.findall(r'[A-Za-z0-9_.-]+', G[q]['ref_id'])) - {'is_blank'}


def nums(s):
    out = []
    for x in re.findall(r'(?<![\w.])\d[\d,]*\.?\d*', s or ''):
        try: out.append(float(x.replace(',', '')))
        except ValueError: pass
    return out


def arms(req, q):
    msg = req['messages'][1]['content']
    head, rest = msg.split('Context:', 1)
    ctx, tail = (rest.split(TAIL, 1)[0], TAIL + rest.split(TAIL, 1)[1]) if TAIL in rest else (rest, '')
    snips = [s for s in ctx.split('\n---\n') if s.strip()]
    def src(s):
        m = re.match(r'\s*\[ref_id=([A-Za-z0-9_.-]+)', s); return m.group(1) if m else None
    gr = gold_refs(q)
    b = [s for s in snips if src(s) in gr]
    gv = G[q]['answer_value']; gvn = nums(gv)
    if gvn and (G[q].get('answer_unit') or 'is_blank') != 'is_blank':
        c = [s for s in b if any(abs(x - v) <= max(abs(v) * 1e-3, 1e-9) for v in gvn for x in nums(s))]
    else:
        key = re.sub(r'[^a-z0-9 ]', ' ', gv.lower()).split()
        c = [s for s in b if key and all(k in s.lower() for k in key)]
    if not c: c = b
    def build(sn):
        r = copy.deepcopy(req); r['messages'][1]['content'] = head + 'Context:' + '\n---\n'.join(sn) + tail; return r
    return {'A': req, 'B': build(b) if b else None, 'C': build(c) if c else None}, len(snips), len(b), len(c)


def items():
    reqs = {}
    for f in sorted(glob.glob(str(D / 'sl_run*/requests.jsonl'))):
        for l in open(f):
            x = json.loads(l)
            if x['stage'] == 'm1:1' and x['question_id'] in G: reqs.setdefault(x['question_id'], x['request'])
    return sorted(reqs.items())


def run(shard, nshards):
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    od = OUT / f'shard_{shard}'; od.mkdir(parents=True, exist_ok=True)
    floor = F0 + SLICE * shard
    runner = CPProfileRun(out_dir=od, cap=floor + SLICE + Decimal('0.041845'), transport=http_transport(s15._load_openrouter_key()), existing_reservation=floor)
    done = set()
    for f in glob.glob(str(OUT / 'shard_*/results.jsonl')):
        done |= {(json.loads(l)['qid'], json.loads(l)['arm'], json.loads(l)['rep']) for l in open(f)}
    for rep in range(REPS):
        for q, req in items()[shard::nshards]:
            A, n, nb, nc = arms(req, q)
            for arm in ('A', 'B', 'C'):
                body = A[arm]
                if body is None or (q, arm, rep) in done: continue
                spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
                if spent > SLICE - Decimal('0.01'): print('STOP slice', flush=True); return
                resp = runner._dispatch(body, qid=q, stage=f'{arm}{rep}')[0]
                ch = resp['choices'][0]
                with open(od / 'results.jsonl', 'a') as fh:
                    fh.write(json.dumps({'qid': q, 'arm': arm, 'rep': rep, 'finish': ch.get('finish_reason'), 'content': ch['message'].get('content'),
                                         'snips': {'A': n, 'B': nb, 'C': nc}, 'bytes': len(body['messages'][1]['content'])}) + '\n')
                print(shard, rep, q, arm, flush=True)
    print('DONE', json.dumps(runner.ledger.summary()), flush=True)


def score():
    import Score as sc
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.stage17.submit_pipeline import parse_ref_id_list
    rows = []
    for f in glob.glob(str(OUT / 'shard_*/results.jsonl')): rows += [json.loads(l) for l in open(f)]
    agg = {}
    for r in rows:
        q = r['qid']; g = G[q]
        try: p = parse_native_answer(r['content'] or '', g['question'], g.get('answer_unit') or 'is_blank', deterministic_v2=True)
        except Exception: p = {'answer_value': 'is_blank', 'ref_id': 'is_blank'}
        rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; rr = 'is_blank' if (blank or not rl) else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': rr})
        s = 0.75 * float(b['val']) + 0.20 * sc.ref_prf(g['ref_id'], rr)[2] + 0.05 * float(b.get('na', 0))
        agg.setdefault((q, r['rep']), {})[r['arm']] = (s, bool(b['val']), r['bytes'], str(p.get('answer_value'))[:30])
    full = [(k, v) for k, v in agg.items() if all(a in v for a in 'ABC')]
    n = len(full)
    for arm in 'ABC':
        print(f"arm {arm}: n={n} score {sum(v[arm][0] for _, v in full)/n:.4f} acc {sum(v[arm][1] for _, v in full)}/{n} mean context {sum(v[arm][2] for _, v in full)/n/1000:.1f} KB")
    for c in ('2026', '2025'):
        sub = [(k, v) for k, v in full if G[k[0]].get('Cohort') == c]
        if sub: print(f"  cohort {c} n={len(sub)}: " + ' | '.join(f"{a} {sum(v[a][0] for _, v in sub)/len(sub):.4f}" for a in 'ABC'))
    for (q, rep), v in sorted(full):
        if len({round(v[a][0], 3) for a in 'ABC'}) > 1 and (v['A'][1] != v['B'][1] or v['A'][1] != v['C'][1]):
            print(f"  {q} r{rep} gold {G[q]['answer_value']!r:22} A {v['A'][3]!r:22} B {v['B'][3]!r:22} C {v['C'][3]!r:22}")
    sp = 0
    for f in glob.glob(str(OUT / 'shard_*/mock_ledger.json')):
        sp += sum(float(e.get('actual_cost_usd') or 0) for e in json.load(open(f))['entries'] if e['status'] == 'completed')
    print('spend', round(sp, 6))


if __name__ == '__main__':
    run(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == 'run' else score()
