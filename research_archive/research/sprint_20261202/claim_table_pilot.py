"""EviRAG-inspired claim-table pilot (M1-stage, matched). Arm A = unchanged production M1 request (one sample). Arm CT = (1) one extraction call
over the SAME request context -> atomic claims with value/unit/entity/scope/time/ref_id/reported_by + conflicts with a cause label (EviRAG's claim
provenance + CDA-style reasons, adapted to exact answers; no multi-view synthesis); (2) the unchanged production M1 request with that claim table
appended to the system message. 2 replicates per arm. Questions: 60 Phase 2 source-local requests. Gold only for scoring (allowlist)."""
import os, sys, json, re, copy, glob, statistics as st
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202'); sys.path.insert(2, M + '/data/raw')
import allowlist as al
from decimal import Decimal
from pathlib import Path
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/claim_table')
F0 = Decimal('2.883118'); SLICE = Decimal('0.10'); REPS = 2
EXTRACT_SYS = ("Before anyone answers the question below, extract the evidence. From the context, list the atomic factual claims that are needed to "
               "answer it (at most 12). For each claim give: claim (near-verbatim), value, unit, entity, scope_or_population, time, ref_id (the "
               "[ref_id=...] of the passage it appears in), reported_by ('self' if the passage reports its own result, otherwise the work the passage "
               "attributes it to, as named in the passage). Then list conflicts between claims that seem to measure the same thing, each with a cause: "
               "methodology, population_or_scope, time, definition_or_measurement, statistical_role, or unit. Do NOT answer the question. "
               'Reply with JSON only: {"claims": [...], "conflicts": [{"claims": [i, j], "cause": "...", "note": "..."}]}')
CT_HEADER = ("\n\nStructured evidence extracted from the context (atomic claims with provenance and conflict causes). Use it to choose the claim "
             "whose entity, attribute, scope, time and statistical role match the question, and cite the source that reports the value:\n")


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
            for arm in ('A', 'CT'):
                if (q, arm, rep) in done: continue
                spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
                if spent > SLICE - Decimal('0.01'): print('STOP slice', flush=True); return
                body = copy.deepcopy(req); extracted = None
                if arm == 'CT':
                    ex = copy.deepcopy(req); ex['messages'] = [{'role': 'system', 'content': EXTRACT_SYS}, {'role': 'user', 'content': req['messages'][1]['content'].split('\n\nReturn STRICT JSON')[0]}]
                    ex['max_tokens'] = 4096
                    er = runner._dispatch(ex, qid=q, stage=f'X{rep}')[0]
                    extracted = (er['choices'][0]['message'].get('content') or '')[:9000]
                    body['messages'][0]['content'] += CT_HEADER + extracted
                resp = runner._dispatch(body, qid=q, stage=f'{arm}{rep}')[0]; ch = resp['choices'][0]
                with open(od / 'results.jsonl', 'a') as fh:
                    fh.write(json.dumps({'qid': q, 'arm': arm, 'rep': rep, 'finish': ch.get('finish_reason'), 'content': ch['message'].get('content'), 'claims': extracted}) + '\n')
                print(shard, rep, q, arm, flush=True)
    print('DONE', json.dumps(runner.ledger.summary()), flush=True)


def score():
    import Score as sc
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.stage17.submit_pipeline import parse_ref_id_list
    rows = [json.loads(l) for f in glob.glob(str(OUT / 'shard_*/results.jsonl')) for l in open(f)]
    cell = {}
    for r in rows:
        g = G[r['qid']]
        try: p = parse_native_answer(r['content'] or '', g['question'], g.get('answer_unit') or 'is_blank', deterministic_v2=True)
        except Exception: p = {'answer_value': 'is_blank', 'ref_id': 'is_blank'}
        rl = parse_ref_id_list(p.get('ref_id')); blank = str(p.get('answer_value')) == 'is_blank'; rr = 'is_blank' if (blank or not rl) else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': rr,
                            'ref_url': 'is_blank' if blank else 'x', 'supporting_materials': 'is_blank' if blank else 'x'})
        f1 = sc.ref_prf(g['ref_id'], rr)[2]
        cell[(r['qid'], r['arm'], r['rep'])] = (0.75 * float(b['val']) + 0.20 * f1 + 0.05 * float(b.get('na', 0)), float(b['val']), f1, str(p.get('answer_value'))[:28])
    qs = sorted({k[0] for k in cell})
    def paired(sub, field=0):
        d = []
        for q in sub:
            reps = [r for r in (0, 1) if (q, 'A', r) in cell and (q, 'CT', r) in cell]
            if reps: d.append(st.mean(cell[(q, 'CT', r)][field] - cell[(q, 'A', r)][field] for r in reps))
        if len(d) < 2: return f'n={len(d)}'
        return f"{st.mean(d):+.4f} (s.e. {st.stdev(d)/len(d)**0.5:.4f}, n_questions={len(d)}, better {sum(x>1e-9 for x in d)} worse {sum(x<-1e-9 for x in d)})"
    for name, sub in [('ALL', qs), ('2026', [q for q in qs if G[q].get('Cohort') == '2026'])] + [(t, [q for q in qs if str(G[q].get(t, '0')).strip() in ('1', '1.0')]) for t in ('Table', 'Math', 'CrossPaper', 'Reconcile')]:
        print(f'{name:10} CT-A score {paired(sub)} | value {paired(sub, 1)} | citation F1 {paired(sub, 2)}')
    for q in qs:
        for r in (0, 1):
            if (q, 'A', r) in cell and (q, 'CT', r) in cell and abs(cell[(q, 'A', r)][0] - cell[(q, 'CT', r)][0]) > 1e-9:
                print(f"  {q} r{r} gold {G[q]['answer_value']!r:22} A {cell[(q,'A',r)][3]!r:24} {cell[(q,'A',r)][0]:.2f} -> CT {cell[(q,'CT',r)][3]!r:24} {cell[(q,'CT',r)][0]:.2f}")
    sp = sum(float(e.get('actual_cost_usd') or 0) for f in glob.glob(str(OUT / 'shard_*/mock_ledger.json')) for e in json.load(open(f))['entries'] if e['status'] == 'completed')
    print('spend', round(sp, 6))


if __name__ == '__main__':
    run(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == 'run' else score()
