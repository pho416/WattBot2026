"""Targeted evidence completion on top of B records (frozen B untouched). See src/wattbot/evidence/completion.py.

  run      --set test|exposed --ids FILE --out OUT --worker I --workers K --cap-file F --cap-usd C --embedder E --asset-root R [--visual off|cached|live]
  assemble --base CSV --base-final JSONL --out OUT --dest DIR

Per question (gold-free, question-id free):
  1. requirement profile;
  2. requirement-targeted role-query repair (1 batched call);
  3. production builder over B's role queries + repaired queries, with the committed oversize trim (byte-limit recovery) and per-query
     fallback builds;
  4. role-aware, requirement-gated admission after the original (verbatim) context;
  5. source-local recovery within the newly admitted sources;
  6. RAFR visual recovery (cached A1-E0 receipts; optional live single-GPU A1-E0) over the recovered context;
  7. B's frozen answer stage (EviRAG-E5 + conditional claim graph, verifier, Layer 2).
"""
from __future__ import annotations

import argparse
import csv
import glob
import importlib.util
import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

W = Path(__file__).resolve().parents[3]
ROOT = Path(os.environ.get('WATTBOT_ASSET_ROOT', str(Path(__file__).resolve().parents[3])))
B_FULL = ROOT / 'outputs/submission_evirag_retrieval_20261202'
B_EXPOSED = ROOT / 'outputs/research/abc_matched_20261202/B'


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def _records(d):
    out = {}
    for f in glob.glob(str(d / 'worker_*/predictions.jsonl')):
        for l in open(f):
            if l.strip():
                r = json.loads(l); out[r['question_id']] = r
    return out


class _Skip(Exception):
    pass


def run(a):
    sys.path.insert(0, str(ROOT))
    from wattbot.retrieval.role_depth import install_oversize_trim
    install_oversize_trim(ROOT)                                    # byte-limit recovery (committed builder fix ddf9a53), before builder import
    regen = _load('evirag_retrieval_regen', W / 'src/wattbot/pipeline/role_retrieval_pass.py')
    import wattbot.generation.native_answer as s15
    from wattbot.generation.native_answer import parse_native_answer
    from wattbot.pipeline.run import http_transport
    from wattbot.pipeline.runtime import CPProfileRun, stage17_builder_with_inputs
    from wattbot.pipeline.builder import validate_and_ground_citations, load_metadata_index, SubmissionPipelineConfig
    from wattbot.pipeline.builder import build_cached_v6_receipt_provider, RAFR_OUT_DIR
    from wattbot.visual.rafr.figure_inventory import build_figure_inventory
    from wattbot.visual.rafr.admission import rafr_enrich_or_fallback
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.grounding.verifier_stage import apply_verifier
    from wattbot.grounding.citation_packet import CITATION_VERIFIER_SYSTEM
    from wattbot.grounding.strategy_vote import run_evirag_answer_stage
    from wattbot.retrieval import role_retrieval as er
    ec = _load('cp_evidence_completion', W / 'src/wattbot/evidence/completion.py')
    out = Path(a.out); wd = out / f'worker_{a.worker}'; wd.mkdir(parents=True, exist_ok=True)
    src = B_FULL if a.set == 'test' else B_EXPOSED
    recs = _records(src)
    plan = {json.loads(l)['qid']: json.loads(l) for l in open(src / 'PLAN.jsonl')}
    if a.set == 'exposed':                                         # A production contexts of the exposed cohort (question metadata only)
        D = ROOT / 'outputs/research/phase2_failure_analysis_20261202'
        qrows = {r['id']: r for r in csv.DictReader(open(ROOT / 'data/raw/train_QA.csv', encoding='utf-8-sig'))}
        for run_ in ('sl_run', 'sl_run2'):
            for l in open(D / run_ / 'requests.jsonl'):
                x = json.loads(l)
                if x['stage'] == 'm1:1' and x['question_id'] not in plan:
                    qq = qrows[x['question_id']]
                    plan[x['question_id']] = {'qid': x['question_id'], 'question': qq['question'], 'answer_unit': (qq['answer_unit'] or 'is_blank').strip() or 'is_blank',
                                              'request': x['request'], 'request_sha256': x['request_sha256']}
    prior = _records(Path(a.from_recovered)) if a.from_recovered else {}
    ids = [q.strip() for q in open(a.ids) if q.strip()]
    ids = [q for k, q in enumerate(ids) if k % a.workers == a.worker]
    cap = regen.SharedCap(Path(a.cap_file), Decimal(a.cap_usd))
    runner = CPProfileRun(out_dir=wd, cap=Decimal(a.cap_usd) + regen.MAX_RESERVATION, transport=http_transport(s15._load_openrouter_key()),
                          existing_reservation=Decimal(0))
    meta = load_metadata_index()
    cfg = SubmissionPipelineConfig(enable_rafr_visual=False, enable_vl_reranker=False)     # B's builder configuration
    inv = prov_cached = None
    if a.visual != 'off':
        inv = build_figure_inventory(ROOT, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
        prov_cached = build_cached_v6_receipt_provider(ROOT, extra_receipt_dirs=[Path(a.vcache) / 'a1_e0_receipts'], perception_method='a1_e0')
    a1 = _load('a1e0_single_gpu', W / 'src/wattbot/visual/a1e0_gpu.py') if a.visual == 'live' else None
    api = _load('a1e0_api', W / 'src/wattbot/visual/a1e0_api.py') if a.visual in ('api', 'api_fresh') else None
    api_send = http_transport(s15._load_openrouter_key()) if api else None
    embed_box = {}

    def embed(texts):
        if 'fn' not in embed_box:
            m = _load('role_embedder', a.embedder); embed_box['fn'] = m.get_embed(Path(a.asset_root))
        return embed_box['fn'](texts)
    ck = wd / 'predictions.jsonl'
    done = {json.loads(l)['question_id'] for l in ck.read_text().splitlines() if l.strip()} if ck.exists() else set()
    for q in ids:
        if q in done or q not in plan:
            continue
        it, brec = plan[q], recs.get(q)
        n = {'n': 0}

        def dispatch(body, q=q, stage=None):
            n['n'] += 1
            st = stage or ('layer2' if body['messages'][0]['content'] == CITATION_VERIFIER_SYSTEM else 'm1')
            before = Decimal(runner.ledger.summary()['total_committed_usd'])
            cap.reserve()
            try:
                resp = runner._dispatch(body, qid=q, stage=f"{st}:{n['n']}")[0]
            except BaseException:
                cap.settle(regen.MAX_RESERVATION); raise
            cap.settle(Decimal(runner.ledger.summary()['total_committed_usd']) - before)
            return resp
        rec = {'question_id': q, 'set': a.set, 'b_status': brec and brec['status'], 'original_request_sha256': it['request_sha256']}
        try:
            prof = ec.profile(it['question'], it['answer_unit']); rec['profile'] = prof
            if a.from_recovered or a.context_only:                 # reuse a recovered (or the original) context: no repair/build/admission
                p0 = prior.get(q)
                enriched = p0['enriched_request'] if p0 and p0.get('status') == 'completed' else it['request']
                adm = (p0 or {}).get('admission') or {}
                rec.update(reused_from=a.from_recovered or 'original_context', admission=adm, source_local=(p0 or {}).get('source_local') or {})
            else:
                b_roles = (brec or {}).get('role_retrieval', {}).get('role_queries') or {name: it['question'] for name, _, _ in er.ROLES}
                ch = (dispatch(ec.repair_query_request(it['request'], it['question'], prof), stage='repair').get('choices') or [{}])[0]
                repaired = ec.parse_repair((ch.get('message') or {}).get('content') or '', it['question'])
                rec['repaired_queries'] = repaired
                queries = list(dict.fromkeys(list(repaired.values()) + list(b_roles.values())))
                row, visual = regen._inputs(q)
                build = stage17_builder_with_inputs(row, visual_record=visual, build_dir=wd / 'build', cfg=cfg, packer_top1=True)
                native = ROOT / 'data/phase2/models/hf_native'
                os.environ.update({'HF_HOME': str(native), 'HF_HUB_CACHE': str(native / 'hub'), 'HF_MODULES_CACHE': str(native / 'modules'),
                                   'HF_HUB_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1'})
                build_rc = {}
                try:
                    pool_req, _ = build(queries); build_rc['mode'] = 'joint'
                except Exception as ex:                                # per-query fallback (each query an independent search)
                    build_rc = {'mode': 'per_query', 'joint_error': f'{type(ex).__name__}: {ex}'[:200], 'per_query': {}}
                    parts = []
                    for qq in queries:
                        try:
                            p_, _ = build([qq]); parts.append(p_); build_rc['per_query'][qq] = 'ok'
                        except Exception as ex2:
                            build_rc['per_query'][qq] = type(ex2).__name__
                    h, _, t = er.split_context(it['request'])
                    blocks = [b for p_ in parts for b in er.split_context(p_)[1]]
                    pool_req = {'messages': [it['request']['messages'][0], {'role': 'user', 'content': h + '\n---\n'.join(blocks) + t}]} if blocks else it['request']
                rec['build'] = build_rc
                enriched, adm = ec.role_aware_admit(it['request'], pool_req, repaired, embed, prof)
                rec['admission'] = adm
                orig_docs = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', it['request']['messages'][1]['content']))
                new_docs = list(dict.fromkeys(x['ref_id'] for x in adm.get('admitted') or [] if x['ref_id'] not in orig_docs))[:2]
                enriched, slr = ec.source_local_docs(enriched, queries + [it['question']], new_docs, prof, fts_db_path=lr.FTS)
                rec['source_local'] = slr
            if a.visual != 'off':
                trace = []
                if a.visual in ('api', 'api_fresh'):         # api_fresh: question-specific extraction (no cross-question receipt reuse)
                    prov = api.make_provider(cached_provider=prov_cached, question=it['question'], cache_dir=Path(a.vcache_api), root=ROOT,
                                             send=api_send, cap=cap, trace=trace, use_cache=a.visual == 'api')
                else:
                    prov = a1.make_provider(cached_provider=prov_cached, question=it['question'], cache_dir=Path(a.vcache), root=ROOT, trace=trace) if a1 else prov_cached
                v = rafr_enrich_or_fallback(enriched, [], ROOT, inv, prov, answer_unit=it['answer_unit'], fts_db_path=lr.FTS)
                rec['visual'] = {'status': v['status'], 'reason': v.get('reason'), 'selected': (v.get('selected') or {}).get('figure') if v.get('selected') else None,
                                 'trace': trace}
                if v['status'] != 'fallback':
                    enriched = v['body']

            def vfn(eff, raw, it=it):
                return apply_verifier(eff, raw, it['question'], it['answer_unit'], parse_native_answer=parse_native_answer,
                                      validate_and_ground_citations=validate_and_ground_citations,
                                      visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', eff['messages'][1]['content'])), metadata_index=meta)
            boost = [x['head'] for x in adm.get('admitted') or []]
            res = run_evirag_answer_stage(enriched, it['question'], it['answer_unit'], metadata_index=meta, dispatch=dispatch,
                                          parse_native_answer=parse_native_answer, validate_and_ground_citations=validate_and_ground_citations,
                                          serialize=lambda x: x, verifier=vfn, graph_lite=True, embed=embed, graph_boost=boost)
            rec.update(status='completed', prediction=res['output'], selection=res['selection'], layer2=res['layer2'], samples=res['samples'],
                       graph=res.get('graph_lite'), enriched_request=enriched, support=ec.evidence_support(res['output'], enriched, prof),
                       receipt={'visible_ref_ids': sorted(set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', enriched['messages'][1]['content'])))})
        except regen.CapReached as ex:
            print('worker', a.worker, 'CAP REACHED before', q, ex, flush=True); break
        except Exception as ex:
            rec.update(status='error', error=f'{type(ex).__name__}: {ex}'[:400])
        with ck.open('a') as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + '\n')
        p = rec.get('prediction') or {}
        print(a.worker, q, rec['status'], 'adm', len((rec.get('admission') or {}).get('admitted') or []), 'sl', (rec.get('source_local') or {}).get('status'),
              'vis', (rec.get('visual') or {}).get('status'), '->', p.get('answer_value'), (rec.get('support') or {}).get('supported'), flush=True)
    print('worker', a.worker, 'DONE', json.dumps(runner.ledger.summary()), flush=True)


ACCEPT_TYPES = ('direct_numeric', 'computed', 'visual', 'list')   # exposed precision 57/57, 4/4, 1/1, 3/4; categorical 18/30 excluded


def assemble(a):
    """Base candidate unchanged except abstentions whose recovered answer passes the frozen acceptance rule; primary attribution on
    replaced rows; strict export; numeric normalization."""
    sys.path.insert(0, str(ROOT))
    ec = _load('cp_evidence_completion', W / 'src/wattbot/evidence/completion.py')
    pa = _load('pa', W / 'src/wattbot/grounding/primary_attribution.py'); nn = _load('nn', W / 'src/wattbot/submission/numeric_normalize.py')
    from wattbot.retrieval import lexical_ranking as lr
    from wattbot.pipeline.builder import export_submission_csv, load_metadata_index
    dest = Path(a.dest); dest.mkdir(parents=True, exist_ok=False)
    rows = list(csv.DictReader(open(ROOT / 'data/raw/test_Q.csv', encoding='utf-8-sig', newline='')))
    base = [json.loads(l) for l in open(a.base_final)]
    assert [b['question_id'] for b in base] == [r['id'] for r in rows]
    rec = {}
    for d in a.out.split(','):                                     # later directories (later recovery passes) take precedence
        rec.update(_records(Path(d)))
    res = pa.Resolver(str(ROOT / 'data/raw/metadata.csv'), ROOT / lr.FTS.relative_to(lr.ROOT))
    merged, decisions = [], {}
    for b in base:
        q = b['question_id']; r = rec.get(q)
        if str(b['prediction'].get('answer_value')) != 'is_blank' or not r or r.get('status') != 'completed':
            merged.append(b); continue
        v = ec.verify_answer(r['prediction'], r['enriched_request'], r['profile'])
        quorum = (r.get('selection') or {}).get('decision') in ('STOP_QUORUM', 'SINGLE_CALL')
        accept = quorum and v['verified'] and v['type'] in ACCEPT_TYPES
        decisions[q] = {'accept': accept, 'verify': v, 'quorum': quorum, 'decision': (r.get('selection') or {}).get('decision'),
                        'recovered': r['prediction'].get('answer_value'), 'pass': r.get('visual', {}).get('status') if r.get('visual') else None}
        if not accept:
            merged.append(b); continue
        p2, rc = pa.add_primary_sources(r['enriched_request'], r['prediction'], res)
        merged.append({**b, 'prediction': p2, 'evidence_completion': True, 'primary_attribution': rc if rc['added'] else None,
                       'receipt': {**(b.get('receipt') or {}), 'visible_ref_ids': r['receipt']['visible_ref_ids']}})
    (dest / 'FINAL_PREDICTIONS.jsonl').write_text(''.join(json.dumps(m, ensure_ascii=False, default=str) + '\n' for m in merged))
    (dest / 'DECISIONS.json').write_text(json.dumps(decisions, indent=1, default=str))
    export_submission_csv(dest / 'FINAL_PREDICTIONS.jsonl', rows, dest / 'submission_raw.csv', metadata_index=load_metadata_index(), strict_cp=True)
    nn.main(['--in', str(dest / 'submission_raw.csv'), '--questions', str(ROOT / 'data/raw/test_Q.csv'), '--out', str(dest / 'submission_evidence_completion.csv'),
             '--log', str(dest / 'numeric_changes.json')])
    print('abstentions examined', len(decisions), '| replaced', sum(d['accept'] for d in decisions.values()), [(q, d['recovered']) for q, d in decisions.items() if d['accept']])


def main(argv=None):
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest='cmd', required=True)
    r = s.add_parser('run')
    for k in ('--set', '--ids', '--out', '--cap-file', '--cap-usd', '--embedder', '--asset-root'):
        r.add_argument(k, required=True)
    r.add_argument('--worker', type=int, required=True); r.add_argument('--workers', type=int, required=True)
    r.add_argument('--visual', default='cached', choices=['off', 'cached', 'live', 'api', 'api_fresh'])
    r.add_argument('--vcache-api', default=str(ROOT / 'outputs/research/evidence_recovery_20261203/vcache_api'))
    r.add_argument('--from-recovered'); r.add_argument('--context-only', action='store_true')
    r.add_argument('--vcache', default=str(ROOT / 'outputs/research/evidence_recovery_20261203/vcache'))
    e = s.add_parser('assemble')
    for k in ('--base-final', '--out', '--dest'):
        e.add_argument(k, required=True)
    a = ap.parse_args(argv)
    return {'run': run, 'assemble': assemble}[a.cmd](a) or 0


if __name__ == '__main__':
    raise SystemExit(main())
