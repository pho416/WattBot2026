"""M1 model capability check on IDENTICAL saved contexts (answer stage only, one sample per model). Baseline = the production model's first
sample (samples[0]) on the same effective request (sl_run / sl_run2 requests.jsonl, i.e. Phase 2 context + source-local recovery).
Own append-only ledger with a hard allowance; a call is reserved at its worst-case cost before dispatch and settled from usage.cost; any
transport error marks the reservation uncertain and stops (no retry). The key is loaded with the existing loader and never printed.
Usage: model_swap_eval.py run MODEL ALLOWANCE N | model_swap_eval.py score MODEL"""
import os, sys, json, copy, time, re, urllib.request
from decimal import Decimal
from pathlib import Path
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import allowlist as al
G = al.gold(); D = Path('outputs/research/phase2_failure_analysis_20261202'); OUT = Path('outputs/research/sprint_20261202/model_swap')
PRICES = {'anthropic/claude-haiku-5.5': (Decimal('0.10'), Decimal('0.50')), 'deepseek/deepseek-v4-pro-0813': (Decimal('0.111'), Decimal('4.3')), 'openai/gpt-oss-120b': (Decimal('0.03'), Decimal('0.187'))}
MAXTOK = 8192


def items():
    reqs, preds = {}, {}
    for run in ('sl_run', 'sl_run2'):
        for l in open(D / run / 'requests.jsonl'):
            x = json.loads(l)
            if x['stage'] == 'm1:1': reqs[x['question_id']] = x['request']
        for l in open(D / run / 'sl_predictions.jsonl'):
            r = json.loads(l); preds[r['question_id']] = r
    qs = [q for q in preds if q in reqs and q in G]
    qs = sorted(qs, key=lambda q: (G[q].get('Cohort') != '2026', q))   # 2026 cohort (weaker held-out) first
    # held-out dev questions (not used to design any intervention): dev production context rebuilt offline (hash-equal) + Scope v2 system block;
    # baseline = the dev production model's first sample on that same request
    from wattbot.common import digest
    from wattbot.cp_scope_v2 import make_scope_v2_request
    import glob as _g
    dev = {json.loads(l)['question_id']: json.loads(l) for l in open('outputs/research/canonical_candidate_v2_59q_dev_20261201/mock_predictions.jsonl')}
    used = set(qs)
    for f in sorted(_g.glob('outputs/research/phase2_failure_analysis_20261202/intervention_a/*/checkpoint_validate_dry_run.jsonl')):
        for l in open(f):
            r = json.loads(l); q = r['question_id']
            if q in used or q in reqs or q not in G or q not in dev or not dev[q].get('samples'): continue
            if digest(r['final_request']) == dev[q]['request_sha256'] and str(dev[q]['prediction'].get('answer_value')) != 'is_blank':
                reqs[q] = make_scope_v2_request(r['final_request'], enabled=True); preds[q] = dev[q]; qs.append(q)
    return qs, reqs, preds


def run(model, allowance, n):
    import repro.stage15.stage15_runner as s15
    key = s15._load_openrouter_key()
    pin, pout = PRICES[model]
    OUT.mkdir(parents=True, exist_ok=True)
    tag = model.split('/')[-1]; led = OUT / f'ledger_{tag}.jsonl'; res = OUT / f'results_{tag}.jsonl'
    entries = [json.loads(l) for l in open(led)] if led.exists() else []
    if any(e['status'] == 'reserved' or e['status'] == 'uncertain' for e in entries):
        raise SystemExit('unresolved reservation in this ledger; no retry')
    done = {json.loads(l)['qid'] for l in open(res)} if res.exists() else set()
    qs, reqs, preds = items()
    for q in qs[:n]:
        if q in done: continue
        body = copy.deepcopy(reqs[q]); body.pop('provider', None)
        body.update(model=model, max_tokens=MAXTOK, temperature=0, usage={'include': True}, reasoning={'effort': 'medium'})
        est_in = Decimal(len(json.dumps(body)) // 3)            # conservative token estimate (>= chars/4)
        reserve = (est_in * pin + Decimal(MAXTOK) * pout) / Decimal(1_000_000)
        spent = sum(Decimal(e['cost']) for e in entries if e['status'] == 'completed')
        if spent + reserve > Decimal(allowance):
            print('STOP: next reservation would exceed allowance', spent, reserve); break
        entries.append({'qid': q, 'status': 'reserved', 'reserve': str(reserve), 'cost': '0'})
        led.write_text(''.join(json.dumps(e) + '\n' for e in entries))
        t0 = time.time()
        try:
            req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', data=json.dumps(body).encode(), method='POST',
                                         headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.loads(r.read().decode())
            cost = Decimal(str(resp['usage']['cost']))
            entries[-1].update(status='completed', cost=str(cost), model_served=resp.get('model'), provider=resp.get('provider'))
        except BaseException as ex:
            entries[-1].update(status='uncertain', error=type(ex).__name__)
            led.write_text(''.join(json.dumps(e) + '\n' for e in entries)); raise
        led.write_text(''.join(json.dumps(e) + '\n' for e in entries))
        ch = resp['choices'][0]
        with open(res, 'a') as f:
            f.write(json.dumps({'qid': q, 'finish': ch.get('finish_reason'), 'content': ch['message'].get('content'), 'seconds': round(time.time() - t0, 1),
                                'usage': resp.get('usage')}) + '\n')
        print(q, ch.get('finish_reason'), round(time.time() - t0, 1), 's', str(cost), flush=True)
    print('spent', sum(Decimal(e['cost']) for e in entries if e['status'] == 'completed'))


def score(model):
    import Score as sc
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, parse_ref_id_list
    meta = load_metadata_index(); qs, reqs, preds = items(); tag = model.split('/')[-1]
    def official(q, p):
        g = G[q]; rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
        b = sc.row_bits(g, {'answer_value': str(p.get('answer_value')), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
        return 0.75 * float(b['val']) + 0.20 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0)), bool(b['val']), sc.ref_prf(g['ref_id'], r)[2]
    rows = []
    for l in open(OUT / f'results_{tag}.jsonl'):
        x = json.loads(l); q = x['qid']; g = G[q]; unit = g.get('answer_unit') or 'is_blank'
        visible = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', reqs[q]['messages'][1]['content']))
        try:
            new, _ = validate_and_ground_citations(parse_native_answer(x['content'] or '', g['question'], unit, deterministic_v2=True), visible_refs=visible, metadata_index=meta)
        except Exception:
            new = {'answer_value': 'is_blank', 'ref_id': 'is_blank'}
        base = preds[q]['samples'][0]['parsed']
        sb, vb, fb = official(q, base); sn, vn, fn = official(q, new)
        rows.append((q, g.get('Cohort'), sb, sn, vb, vn, fb, fn, str(base.get('answer_value'))[:30], str(new.get('answer_value'))[:30], x['finish'], x['seconds']))
    n = len(rows)
    for r in rows:
        if abs(r[3] - r[2]) > 1e-9: print('  ', r[0], r[1], 'base', r[8], round(r[2], 3), '->', model.split('/')[-1], r[9], round(r[3], 3))
    for coh in ('2026', '2025', None):
        rr = [r for r in rows if coh is None or r[1] == coh]
        if rr: print(f"{coh or 'ALL'} n={len(rr)} production-model sample1 {sum(r[2] for r in rr)/len(rr):.4f} -> {tag} {sum(r[3] for r in rr)/len(rr):.4f} | acc {sum(r[4] for r in rr)}/{len(rr)} -> {sum(r[5] for r in rr)}/{len(rr)} | F1 {sum(r[6] for r in rr)/len(rr):.3f} -> {sum(r[7] for r in rr)/len(rr):.3f}")
    print('non-stop finishes', sum(r[10] != 'stop' for r in rows), '| mean latency s', round(sum(r[11] for r in rows) / n, 1))


if __name__ == '__main__':
    if sys.argv[1] == 'run': run(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else: score(sys.argv[2])
