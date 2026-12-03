"""Causal experiment: does better evidence representation prevent M1 measurement-binding failures?

Arms (identical evidence context = the logged M1 request body; ONE greedy sample each, temperature 0 / reasoning as in production; the same
closing answer instruction INSTR in every new arm; representation appended to the system message exactly as B appended its graph):
  P   saved production-prompt sample (no addendum)                          [free, saved]
  N   effective + INSTR (graph-free control, same instruction)
  G0  current B graph (boosted select_passages + graph.rs claims/labels)    [saved B sample where B built a graph; otherwise built]
  G1  origin-blind hybrid (dense+lexical RRF, MMR) passages + graph.rs claims/labels (only the selection differs from G0)
  T1  question-conditioned measurement table over ALL context blocks, untruncated (no selection, no graph)
  G2  the T1 claims + question-conditioned relations + signed communities
Gold-free: this script never reads answers. Budget: SharedCap SHARED_CAP_P2.json (cap 0.30), per-call reservation, no retries.
"""
import argparse, csv, glob, json, os, sys, importlib.util, traceback
from decimal import Decimal
from pathlib import Path

W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'; M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'
os.chdir(M); sys.path.insert(0, M); os.environ['WATTBOT_ASSET_ROOT'] = M
import wattbot
wattbot.__path__.insert(0, W + '/wattbot')
from wattbot import cp_measurement_binding as mb, cp_evirag_graph as eg
from wattbot.cp_evirag_e5 import EVIDENCE_CENTRIC, SKEPTIC

HERE = Path(M) / 'outputs/research/binding_experiment_20261203'
B_EXPOSED = Path(M) / 'outputs/research/abc_matched_20261202/B'
PROD_LOGS = [Path(M) / 'outputs/research/phase2_live_eval_20261201/run/requests.jsonl',
             Path(M) / 'outputs/research/phase2_failure_analysis_20261202/sl_dev_run/requests.jsonl']
R_ANS, R_AUX = Decimal('0.008'), Decimal('0.007')


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def contexts(ids):
    """qid -> {effective, P_raw, G0_raw|None, source}. B contexts for B-exposed questions, production contexts otherwise."""
    out = {}
    for f in sorted(glob.glob(str(B_EXPOSED / 'worker_*/requests.jsonl'))):
        for l in open(f):
            x = json.loads(l); q = x['question_id']
            if q not in ids:
                continue
            sysm = x['request']['messages'][0]['content']; usr = x['request']['messages'][-1]['content']
            if 'Context:' not in usr:
                continue
            raw = x['response']['choices'][0]['message']['content']
            d = out.setdefault(q, {'source': 'B_enriched', 'G0_raw': None})
            if 'EviRAG claim graph of the context' in sysm:
                d['G0_raw'] = raw; d['G0_request_sha256'] = x['request_sha256']
            elif EVIDENCE_CENTRIC not in sysm and SKEPTIC not in sysm and 'effective' not in d:
                d['effective'] = x['request']; d['P_raw'] = raw; d['request_sha256'] = x['request_sha256']
    for p in PROD_LOGS:
        for l in open(p):
            x = json.loads(l); q = x['question_id']
            if q in ids and q not in out and x['stage'] == 'm1:1':
                out[q] = {'source': 'production', 'effective': x['request'], 'P_raw': x['response']['choices'][0]['message']['content'],
                          'request_sha256': x['request_sha256'], 'G0_raw': None}
    from wattbot import cp_evirag_retrieval as er
    for f in sorted(glob.glob(str(B_EXPOSED / 'worker_*/predictions.jsonl'))):
        for l in open(f):
            r = json.loads(l)
            if r['question_id'] in out and out[r['question_id']]['source'] == 'B_enriched':
                out[r['question_id']]['boost'] = er.admitted_texts(r.get('role_retrieval'))     # B's graph boost (supplemental blocks)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', required=True); ap.add_argument('--worker', type=int, default=0); ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--cap-usd', default='0.30'); ap.add_argument('--arms', default='N,G1,T1,G2,G0')
    a = ap.parse_args(argv)
    regen = _load('evirag_retrieval_regen', W + '/repro/cp_runtime/evirag_retrieval_regen.py')
    import repro.stage15.stage15_runner as s15
    from repro.cp_runtime.run_profile import http_transport
    from repro.cp_runtime.profiles import CPProfileRun
    _raw = _load('role_embedder', str(Path(M) / 'outputs/research/abc_matched_20261202/embedder_cpu.py')).get_embed(Path(M)); _cache = {}

    def emb(texts):
        miss = [t for t in dict.fromkeys(texts) if t not in _cache]
        if miss:
            for t, v in zip(miss, _raw(miss)):
                _cache[t] = v
        return [_cache[t] for t in texts]
    qrows = {r['id']: r for r in csv.DictReader(open(Path(M) / 'data/raw/train_QA.csv', encoding='utf-8-sig'))}
    ids = [q.strip() for q in open(a.ids) if q.strip()]
    ids = [q for k, q in enumerate(ids) if k % a.workers == a.worker]
    ctx = contexts(set(ids))
    cap = regen.SharedCap(Path(M) / 'outputs/research/evidence_recovery_20261203/SHARED_CAP_P2.json', Decimal(a.cap_usd))
    wd = HERE / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    runner = CPProfileRun(out_dir=wd, cap=Decimal(a.cap_usd), transport=http_transport(s15._load_openrouter_key()), existing_reservation=Decimal(0))
    ck = wd / 'records.jsonl'
    done = {json.loads(l)['question_id'] for l in ck.read_text().splitlines() if l.strip()} if ck.exists() else set()
    arms = a.arms.split(',')
    pilot = {}                                                     # arms unaffected by the selection change (N, G0) from the pilot run
    for f in glob.glob(str(HERE / 'pilot_*/records.jsonl')):
        for l in open(f):
            r = json.loads(l)
            if r.get('status') == 'completed':
                pilot[r['question_id']] = r
    for q in ids:
        if q in done or q not in ctx:
            continue
        c = ctx[q]; eff = c['effective']
        question = qrows[q]['question']; unit = (qrows[q]['answer_unit'] or 'is_blank').strip() or 'is_blank'
        n = {'n': 0}; costs = {}

        def dispatch(body, stage, r):
            n['n'] += 1
            before = Decimal(runner.ledger.summary()['total_committed_usd'])
            cap.reserve(r)
            try:
                resp = runner._dispatch(body, qid=q, stage=f"{stage}:{n['n']}")[0]
            except BaseException:
                cap.settle(r, r); raise
            spent = Decimal(runner.ledger.summary()['total_committed_usd']) - before
            cap.settle(spent, r); costs[stage] = str(Decimal(costs.get(stage, '0')) + spent)
            return resp
        aux = lambda stage: (lambda body: dispatch(body, stage, R_AUX))
        rec = {'question_id': q, 'context_source': c['source'], 'request_sha256': c['request_sha256'], 'P_raw': c['P_raw'], 'arms': {}, 'costs': costs,
               'gated': eg.applies(question, unit)}
        try:
            passages = mb.select_passages_hybrid(eff, question, emb)           # G1: origin-blind relevance + complementary utility
            rec['unbiased_passages'] = [(p['chunk_id'], p['ref_id'], p['relevance'], p['text'][:200]) for p in passages]
            full = mb.all_passages(eff)                                          # T1/G2: every context block, no selection

            def answer(arm, body):
                resp = dispatch(body, f'answer_{arm}', R_ANS)
                ch = (resp.get('choices') or [{}])[0]
                rec['arms'][arm] = {'raw': (ch.get('message') or {}).get('content'), 'finish': ch.get('finish_reason'),
                                    'system_addendum': body['messages'][0]['content'][len(eff['messages'][0]['content']):]}
            if 'N' in arms and q in pilot and 'N' in pilot[q]['arms']:
                rec['arms']['N'] = {**pilot[q]['arms']['N'], 'reused_from_pilot': True}
            elif 'N' in arms:
                answer('N', mb.with_addendum(eff, mb.INSTR))
            if 'G1' in arms:
                g1 = mb.build_graph_on(eff, passages, dispatch=aux('g1_graph'), embed=emb)
                rec['G1_graph'] = {'claims': g1['claims'], 'edges': g1['edges'], 'communities': g1['communities']}
                r1 = eg.render(g1)
                answer('G1', mb.with_addendum(eff, r1 if r1 else mb.INSTR))
            if 'T1' in arms or 'G2' in arms:
                sr = aux('structured')(mb.structured_request(eff, question, unit, full))
                st = mb.parse_structured(((sr.get('choices') or [{}])[0].get('message') or {}).get('content') or '', full)
                rec['structured'] = st
                if 'T1' in arms:
                    answer('T1', mb.with_addendum(eff, mb.render_table(st) or mb.INSTR))
                if 'G2' in arms:
                    g2 = mb.build_scoped_graph(eff, question, st, dispatch=aux('g2_labels'), embed=emb)
                    rec['G2_graph'] = {'edges': g2['edges'], 'communities': g2['communities']}
                    answer('G2', mb.with_addendum(eff, mb.render_scoped_graph(g2) or mb.INSTR))
            if 'G0' in arms:
                if q in pilot and 'G0' in pilot[q]['arms']:
                    rec['arms']['G0'] = {**pilot[q]['arms']['G0'], 'reused_from_pilot': True}; rec['G0_graph'] = pilot[q].get('G0_graph')
                elif c['G0_raw']:
                    rec['arms']['G0'] = {'raw': c['G0_raw'], 'saved': True}
                else:                                      # current B graph code on this context, with B's boost (none for production contexts)
                    g0 = eg.build_graph(eff, question, dispatch=aux('g0_graph'), embed=emb, boost=c.get('boost') or ())
                    rec['G0_graph'] = {'passages': [(p['chunk_id'], p['ref_id']) for p in g0['passages']], 'claims': g0['claims'], 'edges': g0['edges']}
                    r0 = eg.render(g0)
                    answer('G0', mb.with_addendum(eff, r0 if r0 else mb.INSTR))
            rec['status'] = 'completed'
        except regen.CapReached as ex:
            rec.update(status='cap_reached', error=str(ex))
        except Exception as ex:
            rec.update(status='error', error=f'{type(ex).__name__}: {ex}', tb=traceback.format_exc()[-1500:])
        with open(ck, 'a') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(q, rec['status'], {k: v for k, v in costs.items()}, flush=True)
        if rec['status'] == 'cap_reached':
            break


if __name__ == '__main__':
    main(sys.argv[1:])
