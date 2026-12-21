"""EviRAG role retrieval x WattBot: priority-ordered selective regeneration under a SHARED hard cap.

  plan     --out OUT                       frozen gold-free priority (abstentions -> gated cross-source/complex -> low evidence coverage)
  run      --out OUT --worker I --workers K --cap-usd C --embedder FILE --asset-root ROOT
  status   --out OUT
  assemble --out OUT                       complete 317-row candidate (base = scored 0.889 predictions for untouched questions)

Per question: (1) one batched call writes the four upstream role queries (wattbot.retrieval.role_retrieval); (2) the production Stage 17
builder (hybrid lexical+dense retrieval, Packer V2 with query top-1 protection, BD_C2 recovery; visual stages off - the original
context keeps its visual evidence) builds the role pool; (3) upstream role selection appends evidence the original context lacks; (4) the
EviRAG-E5 answer stage runs on the enriched request with graph reasoning (gated questions; new role passages forced into the graph).
Questions whose context gains nothing are not re-answered. Shared cap: every paid call reserves MAX_RESERVATION in a lock-protected
state file shared by all workers (committed + in-flight + reservation <= cap) and settles to the ledger's actual cost; a transport error
settles at the full reservation and stops the worker (no automatic retry).
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import glob
import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(os.environ.get('WATTBOT_ASSET_ROOT') or Path(__file__).resolve().parents[3])   # repo holding outputs/ and assets
MAX_RESERVATION = Decimal('0.041845')
EXISTING = ('submission_20261202/submission.csv', 'submission_20261202/final_numeric/submission_numeric.csv',
            'submission_20261202/candidate_attribution/submission_attribution.csv', 'submission_evirag_20261202/submission_evirag.csv',
            'submission_evirag_graph_20261202/submission_evirag_graph.csv')
BASE_CSV = 'submission_20261202/final_numeric/submission_numeric.csv'          # strongest scored candidate (0.889)


class CapReached(RuntimeError):
    pass


class SharedCap:
    def __init__(self, path: Path, cap: Decimal):
        self.path, self.cap, self.lock = Path(path), Decimal(cap), Path(str(path) + '.lock')

    def _rw(self, fn):
        with open(self.lock, 'a') as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                st = json.loads(self.path.read_text()) if self.path.exists() else {'committed': '0', 'inflight': '0', 'calls': 0}
                res = fn(st)
                tmp = self.path.with_suffix('.tmp'); tmp.write_text(json.dumps(st)); os.replace(tmp, self.path)
                return res
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def reserve(self, r: Decimal = MAX_RESERVATION):
        def f(st):
            c, i = Decimal(st['committed']), Decimal(st['inflight'])
            if c + i + r > self.cap:
                raise CapReached(f'shared cap: committed {c} + in-flight {i} + reservation {r} > {self.cap}')
            st['inflight'] = str(i + r)
        self._rw(f)

    def settle(self, actual: Decimal, r: Decimal = MAX_RESERVATION):
        def f(st):
            st['inflight'] = str(Decimal(st['inflight']) - r); st['committed'] = str(Decimal(st['committed']) + Decimal(actual)); st['calls'] += 1
        self._rw(f)


def _coverage(question: str, request: dict) -> float:
    """Best single-block coverage of the question's content terms (gold-free; low = no passage carries the asked combination)."""
    from wattbot.retrieval.claim_graph import _toks
    from wattbot.retrieval.role_retrieval import split_context
    q = _toks(question)
    _, blocks, _ = split_context(request)
    return max((len(q & _toks(b)) / max(1, len(q)) for b in blocks), default=0.0)


def plan(a):
    sys.path.insert(0, str(ROOT))
    from wattbot.retrieval import claim_graph as eg
    out = Path(a.out); out.mkdir(parents=True, exist_ok=False)
    reqs = {json.loads(l)['qid']: json.loads(l) for l in open(ROOT / 'outputs/submission_evirag_20261202/PLAN.jsonl')}
    blanks = {}
    for f in EXISTING:
        for r in csv.DictReader(open(ROOT / 'outputs' / f, encoding='utf-8')):
            if r['answer_value'] == 'is_blank':
                blanks.setdefault(r['id'], []).append(f)
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    items = []
    for r in rows:
        q = r['id']; it = reqs[q]; unit = (r.get('answer_unit') or 'is_blank').strip() or 'is_blank'
        tier = 0 if q in blanks else (1 if eg.applies(r['question'], unit) else 2)
        cov = _coverage(r['question'], it['request'])
        items.append({'qid': q, 'tier': tier, 'coverage': round(cov, 4), 'numeric_unit': unit != 'is_blank', 'question': r['question'],
                      'answer_unit': unit, 'request': it['request'], 'request_sha256': it['request_sha256'], 'abstained_in': blanks.get(q, [])})
    items.sort(key=lambda x: (x['tier'], x['coverage'], not x['numeric_unit'], x['qid']))
    for k, it in enumerate(items):
        it['priority'] = k
    (out / 'PLAN.jsonl').write_text(''.join(json.dumps(i, ensure_ascii=False) + '\n' for i in items))
    print('tiers', {t: sum(1 for i in items if i['tier'] == t) for t in (0, 1, 2)}, '| frozen', len(items))


def _inputs(q):
    f = glob.glob(str(ROOT / f'outputs/submission_20261202/shard_*/inputs/IN_{q}.json')) or \
        glob.glob(str(ROOT / f'outputs/research/phase2_live_eval_20261201/IN_one_{q}.json'))   # exposed (question-only) inputs for matched evaluation
    d = json.loads(Path(f[0]).read_text())
    return d['rows'][0], d['visual_receipts_by_q'][q]


def run(a):
    sys.path.insert(0, str(ROOT))
    import wattbot.generation.native_answer as s15
    from wattbot.generation.native_answer import parse_native_answer
    from wattbot.pipeline.run import http_transport
    from wattbot.pipeline.runtime import CPProfileRun, stage17_builder_with_inputs
    from wattbot.pipeline.builder import validate_and_ground_citations, load_metadata_index, SubmissionPipelineConfig
    from wattbot.grounding.verifier_stage import apply_verifier
    from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
    from wattbot.grounding.strategy_vote import run_evirag_answer_stage
    from wattbot.retrieval import role_retrieval as er
    import importlib.util
    out = Path(a.out)
    items = [json.loads(l) for l in (out / 'PLAN.jsonl').read_text().splitlines() if l.strip()]
    items = [i for i in items if i['priority'] % a.workers == a.worker]
    if a.max_priority is not None:
        items = [i for i in items if i['priority'] <= a.max_priority]
    wd = out / f'worker_{a.worker}{a.dir_suffix}'; wd.mkdir(parents=True, exist_ok=True)
    excluded = set(a.exclude or [])                      # e.g. a question with an uncertain (already fully counted) reservation: never retried
    items = [i for i in items if i['qid'] not in excluded]
    for f in out.glob('worker_*/predictions.jsonl'):    # never redo a question another worker directory already finished
        if f.parent != wd:
            excluded |= {json.loads(l)['question_id'] for l in f.read_text().splitlines() if l.strip()}
    items = [i for i in items if i['qid'] not in excluded]
    cap = SharedCap(Path(a.cap_file) if a.cap_file else out / 'SHARED_CAP.json', Decimal(a.cap_usd))   # optional campaign-wide cap file
    runner = CPProfileRun(out_dir=wd, cap=Decimal(a.cap_usd) + MAX_RESERVATION, transport=http_transport(s15._load_openrouter_key()),
                          existing_reservation=Decimal(0))
    meta = load_metadata_index()
    cfg = SubmissionPipelineConfig(enable_rafr_visual=False, enable_vl_reranker=False)
    embed_box = {}

    def embed(texts):
        if 'fn' not in embed_box:
            spec = importlib.util.spec_from_file_location('role_embedder', a.embedder); mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod); embed_box['fn'] = mod.get_embed(Path(a.asset_root))
        return embed_box['fn'](texts)
    ck = wd / 'predictions.jsonl'
    done = {json.loads(l)['question_id'] for l in ck.read_text().splitlines() if l.strip()} if ck.exists() else set()
    for it in items:
        q = it['qid']
        if q in done:
            continue
        n = {'n': 0}

        def dispatch(body, q=q, stage=None):
            n['n'] += 1
            st = stage or ('layer2' if body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM else 'm1')
            before = Decimal(runner.ledger.summary()['total_committed_usd'])
            cap.reserve()
            try:
                resp = runner._dispatch(body, qid=q, stage=f"{st}:{n['n']}")[0]
            except BaseException:
                cap.settle(MAX_RESERVATION); raise                     # uncertain transport: count the full reservation, stop
            cap.settle(Decimal(runner.ledger.summary()['total_committed_usd']) - before)
            return resp
        try:
            rq_resp = dispatch(er.role_query_request(it['request'], it['question']), stage='roles')
            ch = (rq_resp.get('choices') or [{}])[0]
            role_queries = er.parse_role_queries((ch.get('message') or {}).get('content') or '', it['question'])
            row, visual = _inputs(q)
            build = stage17_builder_with_inputs(row, visual_record=visual, build_dir=wd / 'build', cfg=cfg, packer_top1=True)
            queries = list(dict.fromkeys(role_queries[name] for name, _, _ in er.ROLES))
            native = ROOT / 'data/phase2/models/hf_native'          # re-assert the production builder's own native cache settings
            os.environ.update({'HF_HOME': str(native), 'HF_HUB_CACHE': str(native / 'hub'), 'HF_MODULES_CACHE': str(native / 'modules'),
                               'HF_HUB_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1'})
            try:
                pool_req, pool_rc = build(queries)
            except Exception as ex:                                   # offline builder refusal (e.g. hard byte limit with 4 queries):
                pool_req, pool_rc = None, {'build_error': f'{type(ex).__name__}: {ex}', 'per_role_builds': {}}
                parts = []                                            # fall back to one build per role query (upstream: independent searches)
                for rq in queries:
                    try:
                        preq, _ = build([rq]); parts.append(preq); pool_rc['per_role_builds'][rq] = 'ok'
                    except Exception as ex2:
                        pool_rc['per_role_builds'][rq] = f'{type(ex2).__name__}'
                if parts:
                    h, _, t = er.split_context(it['request'])
                    blocks = [b for p_ in parts for b in er.split_context(p_)[1]]
                    pool_req = {'messages': [it['request']['messages'][0], {'role': 'user', 'content': h + '\n---\n'.join(blocks) + t}]}
                else:
                    pool_req = it['request']
            enriched, rrc = er.role_select(it['request'], pool_req, role_queries, embed)
            if 'build_error' in pool_rc:
                rrc['build_error'] = pool_rc['build_error']
            rec = {'question_id': q, 'priority': it['priority'], 'tier': it['tier'], 'role_retrieval': rrc,
                   'pool_visible_ref_ids': pool_rc.get('visible_ref_ids'), 'original_request_sha256': it['request_sha256']}
            if rrc['status'] != 'applied':
                rec['status'] = 'no_new_evidence'
            else:
                def vfn(eff, raw, it=it):
                    return apply_verifier(eff, raw, it['question'], it['answer_unit'], parse_native_answer=parse_native_answer,
                                          validate_and_ground_citations=validate_and_ground_citations,
                                          visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
                res = run_evirag_answer_stage(enriched, it['question'], it['answer_unit'], metadata_index=meta, dispatch=dispatch,
                                              parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                              serialize=lambda x: x, verifier=vfn, graph_lite=True, embed=embed, graph_boost=er.admitted_texts(rrc))
                rec.update(status='completed', prediction=res['output'], selection=res['selection'], layer2=res['layer2'], verifier=res.get('verifier'),
                           samples=res['samples'], graph=res.get('graph_lite'), enriched_request=enriched,
                           receipt={'visible_ref_ids': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', enriched['messages'][1]['content'])))})
        except CapReached as ex:
            print('worker', a.worker, 'CAP REACHED before', q, '|', ex, flush=True); break
        with ck.open('a') as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n'); f.flush()
        print(a.worker, q, 'tier', it['tier'], rec['status'], 'added', len(rrc.get('admitted') or []), (rec.get('prediction') or {}).get('answer_value'), flush=True)
    print('worker', a.worker, 'DONE', json.dumps(runner.ledger.summary()), flush=True)


def status(a):
    out = Path(a.out)
    st = json.loads((out / 'SHARED_CAP.json').read_text()) if (out / 'SHARED_CAP.json').exists() else {}
    recs = [json.loads(l) for f in out.glob('worker_*/predictions.jsonl') for l in f.read_text().splitlines() if l.strip()]
    print(json.dumps({'shared': st, 'done': len(recs), 'answered': sum(r['status'] == 'completed' for r in recs),
                      'no_new_evidence': sum(r['status'] == 'no_new_evidence' for r in recs)}))


def assemble(a):
    """Base = the merged predictions behind the scored 0.889 CSV; regenerated questions replace them except new-blank-over-answer
    (frozen gold-free rule: added evidence never justifies dropping an answer); primary attribution on regenerated questions; strict
    export; numeric normalization; validation."""
    sys.path.insert(0, str(ROOT))
    import importlib.util as iu
    def load(n, p):
        s = iu.spec_from_file_location(n, p); m = iu.module_from_spec(s); s.loader.exec_module(m); return m
    W = Path(__file__).resolve().parents[3]
    pa = load('pa', W / 'src/wattbot/grounding/primary_attribution.py'); nn = load('nn', W / 'src/wattbot/submission/numeric_normalize.py')
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.pipeline.builder import export_submission_csv, load_metadata_index
    out = Path(a.out)
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    base = {json.loads(l)['question_id']: json.loads(l) for l in open(ROOT / 'outputs/submission_20261202/MERGED_PREDICTIONS.jsonl')}
    new = {}
    for f in out.glob('worker_*/predictions.jsonl'):
        for l in f.read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                if r['question_id'] in new: raise SystemExit(f"duplicate {r['question_id']}")
                if r['status'] == 'completed': new[r['question_id']] = r
    res = pa.Resolver(str(ROOT / 'data/raw/metadata.csv'), ROOT / lr.FTS.relative_to(lr.ROOT))
    merged, decisions = [], {}
    for r in rows:
        q = r['id']
        if q in new:
            nb = str(new[q]['prediction'].get('answer_value')) == 'is_blank'; ob = str(base[q]['prediction'].get('answer_value')) == 'is_blank'
            if nb and not ob:
                decisions[q] = 'kept_base_new_blank'; merged.append(base[q]); continue
            p2, rc = pa.add_primary_sources(new[q]['enriched_request'], new[q]['prediction'], res)
            decisions[q] = 'regenerated'
            merged.append({**base[q], 'prediction': p2, 'regenerated': True, 'primary_attribution': rc if rc['added'] else None,
                           'receipt': {**(base[q].get('receipt') or {}), 'visible_ref_ids': new[q]['receipt']['visible_ref_ids']}})   # B's answer saw the enriched context
        else:
            merged.append(base[q])
    (out / 'FINAL_PREDICTIONS.jsonl').write_text(''.join(json.dumps(m, ensure_ascii=False, default=str) + '\n' for m in merged))
    (out / 'DECISIONS.json').write_text(json.dumps(decisions, indent=1))
    export_submission_csv(out / 'FINAL_PREDICTIONS.jsonl', rows, out / 'submission_raw.csv', metadata_index=load_metadata_index(), strict_cp=True)
    nn.main(['--in', str(out / 'submission_raw.csv'), '--questions', str(ROOT / 'data/raw/test_Q.csv'), '--out', str(out / 'submission_evirag_retrieval.csv'),
             '--log', str(out / 'numeric_changes.json')])
    print('regenerated', sum(v == 'regenerated' for v in decisions.values()), '| kept base (new blank)', sum(v != 'regenerated' for v in decisions.values()))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    p = s.add_parser('plan'); p.add_argument('--out', required=True)
    r = s.add_parser('run'); r.add_argument('--out', required=True); r.add_argument('--worker', type=int, required=True)
    r.add_argument('--workers', type=int, required=True); r.add_argument('--cap-usd', required=True)
    r.add_argument('--embedder', required=True); r.add_argument('--asset-root', required=True); r.add_argument('--max-priority', type=int)
    r.add_argument('--dir-suffix', default=''); r.add_argument('--exclude', nargs='*')
    r.add_argument('--cap-file')
    t = s.add_parser('status'); t.add_argument('--out', required=True)
    e = s.add_parser('assemble'); e.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    return {'plan': plan, 'run': run, 'status': status, 'assemble': assemble}[a.cmd](a) or 0


if __name__ == '__main__':
    raise SystemExit(main())
