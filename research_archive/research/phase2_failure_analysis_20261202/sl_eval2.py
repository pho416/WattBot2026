"""Source-local query recovery matched A/B (copied from b_eval.py). Same answer stage; the variant request = baseline request + recovered snippets.
Original B docstring: Answer stage only: identical saved/rebuilt baseline M1 request in both arms,
the B arm differs ONLY by the appended 'Answer-term fidelity' block. Baseline = saved production results. Gold only via the 119-id allowlist.
Usage: b_eval.py run   (paid; needs the key via _load_openrouter_key, never printed)   |   b_eval.py score
"""
import os, sys, json, re, hashlib, copy, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'outputs/research/phase2_failure_analysis_20261202')
from decimal import Decimal
from pathlib import Path
import allowlist as al
from wattbot.common import digest
from wattbot.cp_scope_v2 import answer_term_applies, ANSWER_TERM_INSTRUCTIONS
D = Path('outputs/research/phase2_failure_analysis_20261202'); A = D / 'intervention_a'; OUT = D / 'sl_run2'
P2 = Path('outputs/research/phase2_live_eval_20261201'); DEVD = Path('outputs/research/canonical_candidate_v2_59q_dev_20261201')
FLOOR = Decimal('1.317317'); ALLOW = Decimal('0.08'); CAP = FLOOR + ALLOW + Decimal('0.041845')
G = al.gold()
FORCED = 'q291 q441 q293 q054 q292 q464 q508 q517 q055 q176 q451 q507 q432 q103 q011'.split()


def pools():
    """qid -> (baseline M1 request without provider, baseline record, source). Context identity is verified against the production request hash."""
    out = {}
    scope_marker = '\n\nScope and citation discipline:'
    base_recs = {json.loads(l)['question_id']: json.loads(l) for l in open(P2 / 'run/mock_predictions.jsonl')}
    for l in open(P2 / 'run/requests.jsonl'):
        r = json.loads(l)
        if r['stage'] == 'm1:1' and r['question_id'] in al.COHORT:
            q = r['question_id']; req = copy.deepcopy(r['request']); req['provider'] = {'allow_fallbacks': False}
            plain = copy.deepcopy(req); plain['messages'][0]['content'] = plain['messages'][0]['content'].split(scope_marker)[0]
            assert digest(plain) == base_recs[q]['request_sha256'], f'{q}: saved M1 request does not match production hash'
            out[q] = (req, base_recs[q], 'phase2')
    dev_recs = {json.loads(l)['question_id']: json.loads(l) for l in open(DEVD / 'mock_predictions.jsonl')}
    cp = A / 'build_B_dev/checkpoint_validate_dry_run.jsonl'
    if cp.exists():
        for l in open(cp):
            r = json.loads(l); q = r['question_id']
            if digest(r['final_request']) != dev_recs[q]['request_sha256']: continue          # context not byte-identical to production -> unusable
            out[q] = (copy.deepcopy(r['final_request']), dev_recs[q], 'dev')
    return out


def select(pool):
    base = {r['qid']: r for r in json.load(open(P2 / 'PHASE2_RESULTS.json')) if r['in_cohort']}
    cands = [q for q, v in pool.items() if v[2] == 'phase2' and q in base]
    forced = sorted([q for q in cands if base[q]['score'] < 0.999])
    rest = sorted([q for q in cands if q not in forced], key=lambda q: hashlib.sha1(q.encode()).hexdigest())
    first = (forced + rest)[:40]
    return [q for q in forced + rest if q not in first]


def run():
    from repro.stage15.stage15_runner import _load_openrouter_key, parse_native_answer
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    from repro.cp_runtime.mock_pipeline import MockCPRun
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
    from repro.cp_runtime.verifier_stage import apply_verifier
    from wattbot.cp_inference import run_cp_answer_stage
    from wattbot.cp_api_verifier import CITATION_VERIFIER_SYSTEM
    pool = pools(); ids = select(pool); OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'B_SET.json').write_text(json.dumps({'ids': ids, 'sources': {q: pool[q][2] for q in ids}}, indent=1))
    meta = load_metadata_index()
    runner = CPProfileRun(out_dir=OUT, cap=CAP, transport=http_transport(_load_openrouter_key()), existing_reservation=FLOOR)
    done = {json.loads(l)['question_id'] for l in open(OUT / 'sl_predictions.jsonl')} if (OUT / 'sl_predictions.jsonl').exists() else set()
    for qid in ids:
        if qid in done: continue
        spent = sum(Decimal(e.get('actual_cost_usd') or 0) for e in runner.ledger._read()['entries'])
        if spent > ALLOW - Decimal('0.0100'):
            print('STOP: spend', spent, 'leaves less than one worst-case question inside the allowance'); break
        req, base, src = pool[qid]; g = G[qid]; q, unit = g['question'], g.get('answer_unit') or 'is_blank'
        n = {'n': 0}
        def dispatch(body):
            n['n'] += 1; is_l2 = body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM
            return runner._dispatch(body, qid=qid, stage=f"{'layer2' if is_l2 else 'm1'}:{n['n']}")[0]
        def verifier_fn(effective, raw):
            return apply_verifier(effective, raw, q, unit, parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                  visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', effective['messages'][1]['content'])), metadata_index=meta)
        from repro.stage13 import lexical_ranking as lr
        from wattbot.cp_source_local import source_local_recover
        queries = (base.get('planner_repair') or {}).get('final_queries')
        assert queries, qid
        req, slr = source_local_recover(req, queries, fts_db_path=lr.FTS)
        out = run_cp_answer_stage(req, q, unit, candidate_v2=True, metadata_index=meta, dispatch=dispatch, parse_native_answer=parse_native_answer,
                                  validate_and_ground_citations=validate_and_ground_citations, serialize=lambda x: x, verifier=verifier_fn)
        rec = {'question_id': qid, 'source': src, 'source_local': slr, 'baseline_request_sha256': digest(req), 'selected_index': out['selected_index'], 'selection': out['selection'],
               'layer2': out['layer2'], 'verifier': out.get('verifier'), 'samples': out['samples'], 'prediction': out['output']}
        with (OUT / 'sl_predictions.jsonl').open('a') as f: f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
        print(qid, src, repr(out['output'].get('answer_value')), flush=True)
    print(json.dumps(runner.ledger.summary()))


def score():
    import Score as sc
    from repro.stage17.submit_pipeline import parse_ref_id_list
    new = {json.loads(l)['question_id']: json.loads(l) for l in open(OUT / 'sl_predictions.jsonl')}
    pool = pools()
    def sco(q, p):
        g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': p.get('answer_value'), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r}); f1 = sc.ref_prf(g['ref_id'], r)[2]
        return round(0.75 * float(b['val']) + 0.20 * float(f1) + 0.05 * float(b.get('na', 0)), 4), bool(b['val']), float(f1)
    rows = []
    for q, rec in new.items():
        bp = pool[q][1]['prediction']; bs, bv, bf = sco(q, bp); ns, nv, nf = sco(q, rec['prediction'])
        rows.append({'qid': q, 'src': rec['source'], 'gold': G[q]['answer_value'], 'base': bp.get('answer_value'), 'new': rec['prediction'].get('answer_value'),
                     'base_score': bs, 'new_score': ns, 'delta': round(ns - bs, 4), 'base_val': bv, 'new_val': nv, 'base_f1': round(bf, 4), 'new_f1': round(nf, 4),
                     'base_samples': [str(x['parsed'].get('answer_value')) for x in pool[q][1].get('samples') or []],
                     'new_samples': [str(x['parsed'].get('answer_value')) for x in rec['samples']]})
    json.dump(rows, open(D / 'SL2_RESULTS.json', 'w'), indent=1)
    for r in rows:
        print(r['qid'], r['src'], 'gold', repr(r['gold']), '| base', repr(r['base']), r['base_score'], '-> new', repr(r['new']), r['new_score'], f"({r['delta']:+.4f})")
    n = len(rows)
    print(f"N={n} mean {sum(r['base_score'] for r in rows)/n:.4f} -> {sum(r['new_score'] for r in rows)/n:.4f} | net {sum(r['delta'] for r in rows):+.4f} | wins {sum(r['delta']>1e-9 for r in rows)} ties {sum(abs(r['delta'])<=1e-9 for r in rows)} losses {sum(r['delta']<-1e-9 for r in rows)} | acc {sum(r['base_val'] for r in rows)}/{n} -> {sum(r['new_val'] for r in rows)}/{n} | citation F1 {sum(r['base_f1'] for r in rows)/n:.4f} -> {sum(r['new_f1'] for r in rows)/n:.4f}")
    led = json.load(open(OUT / 'mock_ledger.json'))['entries']
    print('real spend USD', round(sum(float(e.get('actual_cost_usd') or 0) for e in led), 6), '| calls', len(led), '| non-completed', [e['status'] for e in led if e['status'] != 'completed'])


if __name__ == '__main__':
    {'run': run, 'score': score}[sys.argv[1]]()
