"""Oracle ladder v2 (DIAGNOSTIC, M1-stage only, never production). Fixes v1 contamination: evidence that the pipeline appended AFTER the answer
contract is first relocated into the Context block (verbatim) and only then filtered, so B/C/D contexts contain no unfiltered tail evidence.
B2 = gold-source snippets; C2 = gold-answer-conditioned filter of B2 (numeric value / answer text), fallback B2;
D  = complete-evidence oracle on a focus subset: B2 + gold-source passages from the corpus that print an OPERAND named in the gold explanation
     (final answer excluded; explanation text never injected).
v1 results stay in oracle_ladder/; v2 writes oracle_ladder2/. Gold only via the 119-id allowlist."""
import os, sys, json, re, copy, glob, sqlite3
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
os.chdir(M); sys.path.insert(0, M)
exec(open(M + '/outputs/research/sprint_20261202/oracle_ladder.py').read().split('def run(')[0])
sys.path.insert(0, W)
from wattbot.cp_evidence_placement import relocate_trailing_evidence
from repro.stage13 import lexical_ranking as lr
OUT2 = Path('outputs/research/sprint_20261202/oracle_ladder2'); F2 = Decimal('2.391543') + Decimal('0.60'); SLICE2 = Decimal('0.15')
FTS = Path(M) / lr.FTS.relative_to(lr.ROOT)
FOCUS = ['q045', 'q083', 'q103', 'q201', 'q203', 'q215', 'q291', 'q418', 'q424', 'q426', 'q432', 'q441', 'q507', 'q518', 'q538', 'q548', 'q557']


def operands(q):
    ans = set(nums(G[q]['answer_value']))
    return [v for v in dict.fromkeys(nums(G[q]['explanation'])) if v not in ans and not (1900 < v < 2100) and v not in (1, 2, 3, 10, 100, 1000)]


def arms2(req, q):
    req, _ = relocate_trailing_evidence(req)
    msg = req['messages'][1]['content']; head, rest = msg.split('Context:', 1)
    ctx, tail = rest.split(TAIL, 1); tail = TAIL + tail
    assert '[ref_id=' not in tail, 'tail still carries evidence'
    snips = [s for s in ctx.split('\n---\n') if s.strip()]
    src = lambda s: (re.match(r'\s*\[ref_id=([A-Za-z0-9_.-]+)', s) or [None, None])[1]
    gr = gold_refs(q); b = [s for s in snips if src(s) in gr]
    gv = G[q]['answer_value']; gvn = nums(gv); numeric = (G[q].get('answer_unit') or 'is_blank') != 'is_blank' and bool(gvn)
    if numeric: c = [s for s in b if any(abs(x - v) <= max(abs(v) * 1e-3, 1e-9) for v in gvn for x in nums(s))]
    else:
        key = re.sub(r'[^a-z0-9 ]', ' ', gv.lower()).split(); c = [s for s in b if key and all(k in s.lower() for k in key)]
    c_filtered = bool(c) and len(c) < len(b); c = c or b
    d = list(b); ops = operands(q); added = []
    if q in FOCUS:
        db = sqlite3.connect(f'file:{FTS.as_posix()}?mode=ro', uri=True)
        have = ' '.join(d)
        for doc in sorted(gr):
            for nid, t in db.execute("SELECT node_id, text FROM node_fts WHERE document_id=? AND kind='paragraph'", (doc,)):
                if any(abs(x - v) <= max(abs(v) * 1e-3, 1e-9) for v in ops for x in nums(t)) and t.strip()[:120] not in have and len(t) < 6000:
                    d.append(f'[ref_id={doc}] ' + t.strip()); added.append(nid); have += t
        db.close()
    ops_in = lambda sn: [v for v in ops if any(abs(x - v) <= max(abs(v) * 1e-3, 1e-9) for x in nums(' '.join(sn)))]
    build = lambda sn: (lambda r: (r['messages'][1].__setitem__('content', head + 'Context:' + '\n---\n'.join(sn) + tail), r)[1])(copy.deepcopy(req))
    meta = {'n_A': len(snips), 'n_B': len(b), 'n_C': len(c), 'c_filtered': c_filtered, 'n_D': len(d), 'd_added': added,
            'ops': ops, 'ops_in_B': ops_in(b), 'ops_in_C': ops_in(c), 'ops_in_D': ops_in(d)}
    return {'B': build(b) if b else None, 'C': build(c) if c else None, 'D': build(d) if q in FOCUS else None}, meta


def plan():
    contaminated = set()
    for q, req in items():
        msg = req['messages'][1]['content']
        if '[ref_id=' in msg[msg.find('Return STRICT JSON'):]: contaminated.add(q)
    jobs = []
    for rep in range(REPS):
        for q, req in items():
            if q in contaminated: jobs += [(q, 'B', rep), (q, 'C', rep)]
            if q in FOCUS: jobs.append((q, 'D', rep))
    return jobs, contaminated


def run(shard, nshards):
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    s15.ROOT = Path(M)
    od = OUT2 / f'shard_{shard}'; od.mkdir(parents=True, exist_ok=True)
    floor = F2 + SLICE2 * shard
    runner = CPProfileRun(out_dir=od, cap=floor + SLICE2 + Decimal('0.041845'), transport=http_transport(s15._load_openrouter_key()), existing_reservation=floor)
    reqs = dict(items()); jobs, _ = plan()
    done = set()
    for f in glob.glob(str(OUT2 / 'shard_*/results.jsonl')):
        done |= {(json.loads(l)['qid'], json.loads(l)['arm'], json.loads(l)['rep']) for l in open(f)}
    for q, arm, rep in jobs[shard::nshards]:
        if (q, arm, rep) in done: continue
        spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
        if spent > SLICE2 - Decimal('0.01'): print('STOP slice', flush=True); return
        A2, meta = arms2(reqs[q], q); body = A2[arm]
        if body is None: continue
        resp = runner._dispatch(body, qid=q, stage=f'{arm}{rep}v2')[0]; ch = resp['choices'][0]
        with open(od / 'results.jsonl', 'a') as fh:
            fh.write(json.dumps({'qid': q, 'arm': arm, 'rep': rep, 'finish': ch.get('finish_reason'), 'content': ch['message'].get('content'),
                                 'bytes': len(body['messages'][1]['content']), 'meta': meta}) + '\n')
        print(shard, q, arm, rep, flush=True)
    print('DONE', json.dumps(runner.ledger.summary()), flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'plan':
        jobs, cont = plan(); print(len(jobs), 'calls planned |', len(cont), 'contaminated questions re-run for B/C |', len([q for q, _ in items() if q in FOCUS]), 'focus questions for D')
        for q in FOCUS:
            r = dict(items()).get(q)
            if r: _, m = arms2(r, q); print('  ', q, {k: m[k] for k in ('n_B', 'n_C', 'c_filtered', 'n_D')}, 'operands', m['ops'][:5], '| in B', m['ops_in_B'][:5], '| in D', m['ops_in_D'][:5])
    else:
        run(int(sys.argv[2]), int(sys.argv[3]))
