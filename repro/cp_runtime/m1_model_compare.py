"""Controlled M1 model comparison on B's enriched exposed contexts (no retrieval rebuild, no new evidence).

  prep                                    -> cohort.json: the hash-verified production-sample (m1:2) request of every exposed B record
  run   --arm NAME --model M --provider P --max-in X --max-out Y [--perm none|reverse|gold_last|shuffle17] [--ids q1 q2 ..]
        [--system-append FILE]            -> arms/NAME.jsonl (resume-safe; one sample per question)
  score [--arms a b ..]                   -> per-arm metrics with IDENTICAL post-processing

Identity guarantees: the dispatched body is the saved B production-sample body with ONLY `model` and `provider` replaced (temperature 0,
reasoning effort, max_tokens, messages unchanged). A permutation reorders whole context blocks (split on the production separator; every
block keeps its [ref_id=..] header and text byte-for-byte) and never adds, drops or edits evidence. Post-processing for every arm and for the
reused DeepSeek sample: parse_native_answer(deterministic_v2) -> validate_and_ground_citations(visible refs of the dispatched body) ->
numeric normalization -> strict ref list -> official scorer fields (0.75 value + 0.20 citation F1 + 0.05 NA).

Budget: own SharedCap file (default cap USD 0.20); each call reserves prompt_bytes/3 * max_in + max_tokens * max_out, settles the provider
usage cost; a transport failure or missing usage settles the full reservation and is never retried.
"""
from __future__ import annotations

import argparse
import copy
import glob
import hashlib
import json
import os
import random
import re
import sys
import time
from decimal import Decimal
from pathlib import Path

W = Path(__file__).resolve().parents[2]
ROOT = Path(os.environ.get('WATTBOT_ASSET_ROOT', '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'))
OUT = ROOT / 'outputs/research/m1_model_compare_20261203'
B_EXPOSED = ROOT / 'outputs/research/abc_matched_20261202/B'
COHORT = {  # category labels are analysis strata only (never sent to a model)
    'q103': 'binding_failure', 'q291': 'answer_form_failure', 'q432': 'answer_form_failure', 'q441': 'answer_form_failure',
    'q045': 'competing_numeric', 'q548': 'competing_numeric', 'q022': 'competing_numeric', 'q203': 'competing_numeric',
    'q426': 'competing_numeric', 'q083': 'cross_source_numeric', 'q215': 'cross_source_numeric', 'q072': 'cross_source_numeric',
    'q044': 'control_year_distractor', 'q046': 'control_year_distractor'}
SEP = '\n---\n'


def _paths():
    os.chdir(ROOT)
    for p in (str(ROOT / 'outputs/research/phase2_failure_analysis_20261202'), str(ROOT / 'data/raw'), str(ROOT), str(W)):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prep(a):
    _paths()
    import allowlist as al
    G = al.gold()
    recs, reqs = {}, {}
    for f in glob.glob(str(B_EXPOSED / 'worker_*/predictions.jsonl')):
        for l in open(f):
            r = json.loads(l); recs[r['question_id']] = r
    for f in glob.glob(str(B_EXPOSED / 'worker_*/requests.jsonl')):
        for l in open(f):
            x = json.loads(l); reqs.setdefault(x['question_id'], []).append(x)
    out = {}
    for q in sorted(recs):
        s0 = recs[q]['samples'][0]
        assert s0['strategy'] == 'production'
        hit = [x for x in reqs[q] if x['stage'].startswith('m1') and x['response']['choices'][0]['message']['content'] == s0['raw']]
        assert len(hit) >= 1, q
        h = hit[0]
        assert _sha(h['request']) == h['request_sha256'], q
        g = G[q]
        out[q] = {'qid': q, 'category': COHORT.get(q, 'exposed_control_extra'), 'in_cohort': q in COHORT, 'question': g['question'],
                  'answer_unit': (g.get('answer_unit') or 'is_blank').strip() or 'is_blank', 'request': h['request'],
                  'request_sha256': h['request_sha256'], 'deepseek_sample0': {'raw': s0['raw'], 'usage': h['usage'], 'cost_usd': h['cost_usd'],
                                                                             'stage': h['stage'], 'model': h['response'].get('model'),
                                                                             'provider': h['response'].get('provider')}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'cohort.json').write_text(json.dumps(out, ensure_ascii=False))
    print('cohort', sum(v['in_cohort'] for v in out.values()), 'of', len(out), 'exposed records ->', OUT / 'cohort.json')


# ---------------------------------------------------------------- permutations (whole blocks only)
def split_blocks(msg: str):
    head_end = msg.index('Context:') + len('Context:')
    tail_at = msg.index('\n\nReturn STRICT JSON')
    head, body, tail = msg[:head_end], msg[head_end:tail_at], msg[tail_at:]
    lead = body[:len(body) - len(body.lstrip('\n'))]
    blocks = body[len(lead):].split(SEP)
    return head + lead, blocks, tail


def permute(request: dict, kind: str, gold_refs=()) -> dict:
    if kind == 'none':
        return request
    body = copy.deepcopy(request)
    msg = body['messages'][1]['content']
    head, blocks, tail = split_blocks(msg)
    if kind == 'reverse':
        new = blocks[::-1]
    elif kind == 'shuffle17':
        new = blocks[:]; random.Random(17).shuffle(new)
    elif kind == 'gold_last':                  # diagnostic only (uses exposed gold refs): decisive-source blocks moved to the end
        isg = [bool(re.match(r'\[ref_id=(' + '|'.join(map(re.escape, gold_refs)) + r')[\]\s,;]', b)) for b in blocks]
        new = [b for b, g in zip(blocks, isg) if not g] + [b for b, g in zip(blocks, isg) if g]
    else:
        raise ValueError(kind)
    assert sorted(new) == sorted(blocks)       # integrity: same multiset of byte-identical blocks
    body['messages'][1]['content'] = head + SEP.join(new) + tail
    assert len(body['messages'][1]['content']) == len(msg)
    return body


# ---------------------------------------------------------------- dispatch
def run(a):
    _paths()
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    regen = _ld('evirag_retrieval_regen', W / 'repro/cp_runtime/evirag_retrieval_regen.py')
    cohort = json.loads((OUT / 'cohort.json').read_text())
    import allowlist as al
    G = al.gold()
    ids = a.ids or [q for q, v in cohort.items() if v['in_cohort']]
    cap = regen.SharedCap(OUT / 'SHARED_CAP.json', Decimal(a.cap_usd))
    send = http_transport(_ld('s15_main', ROOT / 'repro/stage15/stage15_runner.py')._load_openrouter_key())   # sanctioned loader, asset-root copy
    arm_path = OUT / 'arms' / f'{a.arm}.jsonl'; arm_path.parent.mkdir(exist_ok=True)
    done = {json.loads(l)['qid'] for l in open(arm_path)} if arm_path.exists() else set()
    sys_append = Path(a.system_append).read_text() if a.system_append else None
    addenda = {}
    if a.addendum_from:   # representation arms of the binding experiment, replayed byte-identically (never rebuilt here)
        for f in a.addendum_from:
            for l in open(f):
                r = json.loads(l)
                arm = (r.get('arms') or {}).get(a.addendum_arm)
                if arm and arm.get('system_addendum') is not None:
                    addenda[r['question_id']] = (r['request_sha256'], arm['system_addendum'])
    for q in ids:
        if q in done:
            continue
        c = cohort[q]
        gold_refs = json.loads(G[q]['ref_id'].replace("'", '"')) if G[q]['ref_id'].startswith('[') else [G[q]['ref_id']]
        body = permute(c['request'], a.perm, gold_refs)
        if sys_append:
            body = copy.deepcopy(body); body['messages'][0]['content'] += '\n\n' + sys_append
        if a.addendum_from:
            if q not in addenda:
                print('no recorded', a.addendum_arm, 'addendum for', q, '- skipped', flush=True); continue
            src_sha, add = addenda[q]
            if src_sha != c['request_sha256']:
                print('base request mismatch for', q, '- skipped', flush=True); continue
            body = copy.deepcopy(body); body['messages'][0]['content'] += add        # addendum already carries its leading separator
        body = copy.deepcopy(body)
        body['model'] = a.model
        body['provider'] = {'allow_fallbacks': False, 'only': a.provider,
                            'max_price': {'prompt': float(a.max_in), 'completion': float(a.max_out), 'request': 0}}
        if a.reasoning:
            body['reasoning'] = {'enabled': True} if a.reasoning == 'enabled' else {'effort': a.reasoning}
        nbytes = sum(len(m['content'].encode()) for m in body['messages'])
        reserve = (Decimal(nbytes) / 3 * Decimal(a.max_in) + Decimal(body['max_tokens']) * Decimal(a.max_out)) / Decimal(10 ** 6)
        reserve = reserve.quantize(Decimal('0.000001'))
        try:
            cap.reserve(reserve)
        except regen.CapReached as ex:
            print('CAP REACHED before', q, ex, flush=True); break
        t0 = time.time(); resp, err = None, None
        try:
            resp = send(body)
        except BaseException as ex:  # noqa: BLE001  (never retried)
            err = f'{type(ex).__name__}: {ex}'[:300]
        usage = (resp or {}).get('usage') or {}
        cost = usage.get('cost')
        settled = Decimal(str(cost)) if cost is not None else reserve
        cap.settle(settled, reserve)
        rec = {'qid': q, 'arm': a.arm, 'model': a.model, 'provider_pin': a.provider, 'perm': a.perm, 'reasoning': body.get('reasoning'), 'system_append': bool(sys_append), 'addendum_arm': a.addendum_arm if a.addendum_from else None,
               'request_sha256': _sha(body), 'base_request_sha256': c['request_sha256'], 'latency_s': round(time.time() - t0, 2),
               'reserved_usd': str(reserve), 'cost_usd': str(settled), 'cost_uncertain': cost is None, 'usage': usage, 'error': err,
               'served_model': (resp or {}).get('model'), 'served_provider': (resp or {}).get('provider'),
               'finish_reason': ((resp or {}).get('choices') or [{}])[0].get('finish_reason'),
               'raw': (((resp or {}).get('choices') or [{}])[0].get('message') or {}).get('content'),
               'visible_refs': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', body['messages'][1]['content'])))}
        with open(arm_path, 'a') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(a.arm, q, rec['finish_reason'], rec['cost_usd'], usage.get('prompt_tokens'), usage.get('completion_tokens'),
              (usage.get('completion_tokens_details') or {}).get('reasoning_tokens'), err or '', flush=True)
    st = json.loads((OUT / 'SHARED_CAP.json').read_text()); print('cap state', st)


def _ld(n, p):
    import importlib.util as iu
    s = iu.spec_from_file_location(n, p); m = iu.module_from_spec(s); s.loader.exec_module(m); return m


# ---------------------------------------------------------------- scoring (identical for every arm)
_NUM = re.compile(r'-?\d[\d,]*\.?\d*')


def _nums(text: str) -> set:
    out = set()
    for t in _NUM.findall(text):
        try:
            out.add(float(t.replace(',', '')))
        except ValueError:
            pass
    return out


def score(a):
    _paths()
    from repro.stage15.stage15_runner import parse_native_answer
    from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, parse_ref_id_list
    import allowlist as al, Score as sc
    nn = _ld('nn', W / 'repro/cp_runtime/numeric_normalize.py')
    G = al.gold(); meta = load_metadata_index()
    cohort = json.loads((OUT / 'cohort.json').read_text())

    def evaluate(q, raw, visible, ctx_text):
        g, c = G[q], cohort[q]
        failed = not raw
        if not failed:
            try:   # production parser; a rejection = contract failure of the sample (production raises on the production sample)
                p = parse_native_answer(raw, c['question'], c['answer_unit'], deterministic_v2=True)
                p, _ = validate_and_ground_citations(p, visible_refs=set(visible), metadata_index=meta)
            except Exception:  # noqa: BLE001
                failed = True
        if failed:
            p = {'answer_value': 'is_blank', 'ref_id': 'is_blank'}
        v, _ = nn.normalize_value(str(p.get('answer_value')), g.get('answer_unit') or '', g.get('question') or '')
        rl = parse_ref_id_list(p.get('ref_id')); r = 'is_blank' if not rl else json.dumps(rl)
        bits = sc.row_bits(g, {'answer_value': v, 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
        f1 = float(sc.ref_prf(g['ref_id'], r)[2])
        s = 0.75 * float(bits['val']) + 0.20 * f1 + 0.05 * float(bits.get('na', 0))
        blank = str(v).strip().lower() == 'is_blank'
        pv = _nums(str(v)); numeric_q = bool(_nums(g['answer_value'])) and c['answer_unit'] != 'is_blank'
        distractor = (numeric_q and not bits['val'] and not blank and bool(pv) and pv <= _nums(ctx_text))
        return {'score': s, 'val': bool(bits['val']), 'f1': f1, 'value': str(v), 'refs': rl, 'blank': blank, 'failed': failed,
                'numeric_q': numeric_q, 'distractor': distractor}

    arms = {}
    base = {}
    for q, c in cohort.items():
        if True:   # saved DeepSeek production sample for every exposed B record (cohort + extra controls)
            vis = sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', c['request']['messages'][1]['content'])))
            base[q] = {'raw': c['deepseek_sample0']['raw'], 'visible_refs': vis, 'cost_usd': c['deepseek_sample0']['cost_usd'], 'perm': 'none',
                       'usage': c['deepseek_sample0']['usage'], 'ctx': c['request']['messages'][1]['content']}
    arms['deepseek_v4.1_flash_saved'] = base
    for f in sorted(glob.glob(str(OUT / 'arms/*.jsonl'))):
        name = Path(f).stem
        if a.arms and name not in a.arms:
            continue
        d = {}
        for l in open(f):
            r = json.loads(l); r['ctx'] = cohort[r['qid']]['request']['messages'][1]['content']; d[r['qid']] = r
        arms[name] = d
    table = {}
    for name, d in arms.items():
        rows = {q: {**evaluate(q, r['raw'], r['visible_refs'], r['ctx']), 'cost': float(r['cost_usd']),
                    'ctok': (r.get('usage') or {}).get('completion_tokens'), 'cat': cohort[q]['category']} for q, r in d.items()}
        table[name] = rows
    common = set.intersection(*[set(v) for v in table.values()]) if table else set()
    summary = {}
    for name, rows in table.items():
        rs = [rows[q] for q in sorted(rows)]
        num = [x for x in rs if x['numeric_q']]
        summary[name] = {'n': len(rs), 'official': sum(x['score'] for x in rs) / len(rs), 'acc': sum(x['val'] for x in rs),
                         'citation_f1': sum(x['f1'] for x in rs) / len(rs), 'numeric_n': len(num), 'numeric_acc': sum(x['val'] for x in num),
                         'context_distractor_picks': sum(x['distractor'] for x in rs), 'abstentions': sum(x['blank'] for x in rs),
                         'failed_calls': sum(x['failed'] for x in rs), 'cost_usd': round(sum(x['cost'] for x in rs), 6),
                         'mean_completion_tokens': round(sum((x['ctok'] or 0) for x in rs) / len(rs), 1)}
        bq = [q for q in rows if q in table['deepseek_v4.1_flash_saved']]       # matched vs the saved DeepSeek sample on the same qids
        d = [rows[q]['score'] - table['deepseek_v4.1_flash_saved'][q]['score'] for q in bq]
        summary[name]['matched_vs_deepseek'] = {'n': len(bq), 'delta_official': round(sum(d) / len(d), 4), 'wins': sum(x > 1e-9 for x in d),
                                                'losses': sum(x < -1e-9 for x in d), 'ties': sum(abs(x) <= 1e-9 for x in d)}
    print(json.dumps(summary, indent=1))
    print('\nper question (score value):')
    names = list(table)
    for q in sorted(set().union(*[set(v) for v in table.values()])):
        line = f'{q} {cohort[q]["category"][:18]:18s} gold={G[q]["answer_value"][:18]:18s}'
        for n in names:
            x = table[n].get(q)
            line += f' | {n[:14]}:{x["score"]:.2f} {x["value"][:16]}' if x else f' | {n[:14]}:-'
        print(line)
    (OUT / 'score_latest.json').write_text(json.dumps({'summary': summary, 'rows': table}, indent=1, default=str))


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('prep')
    r = sp.add_parser('run')
    r.add_argument('--arm', required=True); r.add_argument('--model', required=True); r.add_argument('--provider', nargs='+', required=True)
    r.add_argument('--max-in', required=True); r.add_argument('--max-out', required=True)
    r.add_argument('--perm', default='none', choices=['none', 'reverse', 'gold_last', 'shuffle17'])
    r.add_argument('--ids', nargs='*'); r.add_argument('--cap-usd', default='0.20'); r.add_argument('--system-append')
    r.add_argument('--addendum-from', nargs='*', help='binding_experiment records.jsonl files'); r.add_argument('--addendum-arm')
    r.add_argument('--reasoning', help='override reasoning effort (default: keep the production body value)')
    s = sp.add_parser('score'); s.add_argument('--arms', nargs='*')
    a = ap.parse_args()
    {'prep': prep, 'run': run, 'score': score}[a.cmd](a)


if __name__ == '__main__':
    main()
