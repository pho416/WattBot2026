"""Zero-cost, gold-free diagnosis of unresolved evidence requirements in B records (test + exposed)."""
import csv, glob, json, re, sys, collections
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M))
import wattbot; wattbot.__path__.append('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint/wattbot')
from repro.stage17.submit_pipeline import build_cached_v6_receipt_provider, RAFR_OUT_DIR, parse_ref_id_list
from repro.stage14_rafr.figure_inventory import build_figure_inventory
from repro.stage14_rafr.rafr_adapter import rafr_enrich_or_fallback
from repro.stage13 import lexical_ranking as lr
from wattbot.cp_source_local import source_local_recover
from wattbot import cp_evirag_retrieval as er
SEED = M / 'outputs/research/stage18_rafr_reconciliation_20261127/v6_live_cache'
inv = build_figure_inventory(M, cache_path=RAFR_OUT_DIR / 'figure_inventory_v1.json')
prov = build_cached_v6_receipt_provider(M, extra_receipt_dirs=[SEED / 'a1_e0_receipts'], perception_method='a1_e0')
REF = re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)\]')
def recs(pattern):
    out = {}
    for f in glob.glob(pattern):
        for l in open(f):
            r = json.loads(l); out[r['question_id']] = r
    return out
SETS = {'test': recs(str(M / 'outputs/submission_evirag_retrieval_20261202/worker_*/predictions.jsonl')),
        'exposed': recs(str(M / 'outputs/research/abc_matched_20261202/B/worker_*/predictions.jsonl'))}
plans = {}
for p in (M / 'outputs/submission_evirag_retrieval_20261202/PLAN.jsonl', M / 'outputs/research/abc_matched_20261202/B/PLAN.jsonl'):
    for l in open(p):
        x = json.loads(l); plans[x['qid']] = x
out = []
for split, R in SETS.items():
    for q, r in sorted(R.items()):
        it = plans[q]; orig = it['request']; enr = r.get('enriched_request') or orig
        rr = r['role_retrieval']; ans = (r.get('prediction') or {})
        orig_docs = set(REF.findall(orig['messages'][1]['content']))
        new_docs = sorted({a['ref_id'] for a in rr.get('admitted') or []} - orig_docs)
        row = {'split': split, 'qid': q, 'status': r['status'], 'build_error': bool(rr.get('build_error')), 'tier': it.get('tier'),
               'unit': it['answer_unit'], 'blank': str(ans.get('answer_value')) == 'is_blank' if r['status'] == 'completed' else None,
               'answer': ans.get('answer_value'), 'cited': parse_ref_id_list(ans.get('ref_id')), 'admitted': len(rr.get('admitted') or []),
               'new_docs': new_docs, 'cites_new_doc': bool(set(parse_ref_id_list(ans.get('ref_id'))) & set(new_docs))}
        for tag, body in (('orig', orig), ('enr', enr)):
            try:
                v = rafr_enrich_or_fallback(body, [], M, inv, prov, answer_unit=it['answer_unit'], fts_db_path=lr.FTS)
                ret = v.get('retrieval') or {}
                row[f'vis_{tag}'] = {'status': v['status'], 'triggered': bool(ret.get('triggered')), 'need': (ret.get('visual_need') or {}).get('need_level'),
                                     'cands': [(c.get('document_id'), c.get('page')) for c in ret.get('candidates') or []],
                                     'cached': sum(prov(c) is not None for c in ret.get('candidates') or []),
                                     'selected': (v.get('selected') or {}).get('figure') if v.get('selected') else None}
            except Exception as ex:
                row[f'vis_{tag}'] = {'error': f'{type(ex).__name__}: {ex}'[:160]}
        if new_docs:   # source-local recovery restricted to the newly retrieved relevant documents
            sl_body = enr; qs = list(dict.fromkeys(rr['role_queries'].values())) + [it['question']]
            import wattbot.cp_source_local as sl
            msg = sl_body['messages'][1]['content']; ctx = msg[:msg.index(sl._TAIL)] if sl._TAIL in msg else msg
            # put new docs first by repeating their tag count virtually: call with a body restricted view
            fake = {'messages': [sl_body['messages'][0], {'role': 'user', 'content': ''.join(f'[ref_id={d}] x\n---\n' * 50 for d in new_docs) + ctx + msg[len(ctx):]}]}
            _, slr = source_local_recover(fake, qs, fts_db_path=lr.FTS, top_docs=min(2, len(new_docs)))
            row['sl_new'] = {'status': slr['status'], 'docs': slr.get('top_docs'), 'n': len(slr.get('admitted_node_ids') or []), 'bytes': slr.get('added_bytes')}
        out.append(row)
Path(__file__).with_name('DIAGNOSIS.jsonl').write_text(''.join(json.dumps(r, default=str) + '\n' for r in out))
for split in SETS:
    rows = [r for r in out if r['split'] == split]; c = collections.Counter()
    for r in rows:
        c['n'] += 1; c['blank'] += bool(r['blank']); c['no_new_evidence'] += r['status'] == 'no_new_evidence'; c['build_error'] += r['build_error']
        c['has_new_docs'] += bool(r['new_docs']); c['cites_new_doc'] += r['cites_new_doc']
        vo, ve = r.get('vis_orig', {}), r.get('vis_enr', {})
        c['vis_err'] += 'error' in ve; c['vis_trig_enr'] += bool(ve.get('triggered')); c['vis_admit_orig'] += ve.get('status') != 'fallback' and vo.get('status') != 'fallback' and 'error' not in ve
        c['vis_admit_enr_only'] += (ve.get('status') not in ('fallback', None)) and vo.get('status') == 'fallback'
        new_c = set(map(tuple, ve.get('cands') or [])) - set(map(tuple, vo.get('cands') or []))
        c['vis_new_candidates'] += bool(new_c)
        c['sl_new_applied'] += (r.get('sl_new') or {}).get('status') == 'applied'
    print(split, dict(c))
