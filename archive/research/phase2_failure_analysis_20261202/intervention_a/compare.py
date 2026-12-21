"""Compare baseline (rule off) vs variant (rule on) offline builds over the 119 allowlisted exposed ids. Gold only via allowlist."""
import json, sys, re, sqlite3, collections
sys.path.insert(0, 'outputs/research/phase2_failure_analysis_20261202'); import allowlist as al
A = 'outputs/research/phase2_failure_analysis_20261202/intervention_a/'
G = al.gold()
b = json.load(open(A + 'build_off_obs/BUILD_SUMMARY.json')); v = json.load(open(A + 'build_on_obs/BUILD_SUMMARY.json'))
po = {r['qid']: r for r in map(json.loads, open(A + 'build_off_obs/PACKER_OBS.jsonl'))}; pv = {r['qid']: r for r in map(json.loads, open(A + 'build_on_obs/PACKER_OBS.jsonl'))}
assert set(b) == set(v) == al.ALLOW and len(b) == 119, (len(b), len(v))
# production hashes
prod = {}
for l in open('outputs/research/phase2_live_eval_20261201/run/mock_predictions.jsonl'):
    r = json.loads(l)
    if r['question_id'] in al.COHORT: prod[r['question_id']] = r['receipt']['final_request_sha256']
for r in json.load(open('outputs/research/canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json')):
    if r['qid'] in al.DEV: prod[r['qid']] = r['request_sha256']
score = {}
for r in json.load(open('outputs/research/phase2_live_eval_20261201/PHASE2_RESULTS.json')):
    if r['qid'] in al.COHORT: score[r['qid']] = r['score']
for r in json.load(open('outputs/research/canonical_candidate_v2_59q_dev_20261201/DEV_59Q_RESULTS.json')):
    if r['qid'] in al.DEV: score[r['qid']] = r['score']
db = sqlite3.connect('file:outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13/authenticated_kohaku_nodes_fts5.sqlite?mode=ro', uri=True)
text = lambda n: (db.execute('select text from node_fts where node_id=?', (n,)).fetchone() or [''])[0]
norm = lambda s: re.sub(r'[^a-z0-9.]+', ' ', s.lower())
gold_docs = lambda q: set(re.findall(r'[a-z]+\d{4}[a-z]*', G[q]['ref_id']))
def has_gold_value(q, n):
    gv = G[q]['answer_value'].strip()
    if gv.lower() in ('is_blank', '0', '1') or gv.startswith(('[', '(')): return None
    t = norm(text(n)); g = norm(gv).strip()
    return bool(g) and (g in t or g.replace(',', '') in t.replace(',', ''))
rows = []
for q in sorted(b):
    changed = b[q]['final_request_sha256'] != v[q]['final_request_sha256']
    added = [n for n in v[q]['d_p_node_ids'] if n not in set(b[q]['d_p_node_ids'])]
    removed = [n for n in b[q]['d_p_node_ids'] if n not in set(v[q]['d_p_node_ids'])]
    pa = [a for a in pv[q]['audit'] if a['reason'] == 'query_top1_admission']
    rows.append({'qid': q, 'set': 'phase2_cohort' if q in al.COHORT else 'dev59', 'baseline_matches_production': b[q]['final_request_sha256'] == prod.get(q),
                 'changed': changed, 'added': added, 'removed': removed, 'score_now': score.get(q),
                 'top1_admitted_included': [a['node_id'] for a in pa if a['decision'] == 'included'],
                 'top1_admitted_omitted': [(a['node_id'], a['reason']) for a in pa if a['decision'] != 'included'],
                 'included_count': (po[q]['included_count'], pv[q]['included_count']), 'span_limit': pv[q]['span_limit'],
                 'supp_bytes': (po[q]['supplemental_request_bytes'], pv[q]['supplemental_request_bytes']), 'supp_budget': pv[q]['supplemental_byte_budget'],
                 'wire_bytes': (b[q]['wire_bytes'], v[q]['wire_bytes']), 'recovery_changed': (b[q]['recovery'] or {}).get('selected_node_ids') != (v[q]['recovery'] or {}).get('selected_node_ids'),
                 'added_in_gold_doc': [n for n in added if n.split(':')[0] in gold_docs(q)], 'removed_in_gold_doc': [n for n in removed if n.split(':')[0] in gold_docs(q)],
                 'added_has_gold_value': [n for n in added if has_gold_value(q, n)], 'removed_has_gold_value': [n for n in removed if has_gold_value(q, n)]})
json.dump(rows, open(A + 'REBUILD_RESULTS.json', 'w'), indent=1)
ch = [r for r in rows if r['changed']]; idn = [r for r in rows if not r['changed']]
print('baseline == production:', sum(r['baseline_matches_production'] for r in rows), '/ 119; mismatches:', [r['qid'] for r in rows if not r['baseline_matches_production']])
print(f'CHANGED {len(ch)} / 119 (phase2 {sum(r["set"]=="phase2_cohort" for r in ch)}/60, dev {sum(r["set"]=="dev59" for r in ch)}/59); IDENTICAL {len(idn)}')
print('changed ids:', [r['qid'] for r in ch]); print('identical ids:', [r['qid'] for r in idn])
print('admitted-per-changed:', collections.Counter(len(r['added']) for r in ch), '| removed-per-changed:', collections.Counter(len(r['removed']) for r in ch))
print('cap check: max included (off,on)', max(r['included_count'][0] for r in rows), max(r['included_count'][1] for r in rows), 'limit', {r['span_limit'] for r in rows}, '| supp bytes max on', max(r['supp_bytes'][1] for r in rows), 'budget', {r['supp_budget'] for r in rows}, '| wire bytes max off/on', max(r['wire_bytes'][0] for r in rows), max(r['wire_bytes'][1] for r in rows))
print('top1 omitted by existing checks:', collections.Counter(x[1] for r in rows for x in r['top1_admitted_omitted']))
print('recovery selection changed on', sum(r['recovery_changed'] for r in rows), 'questions')
print('changed with score_now==1.0 (regression exposure):', [(r['qid']) for r in ch if (r['score_now'] or 0) >= 0.9999], '| changed with score<1:', [(r['qid'], r['score_now']) for r in ch if (r['score_now'] or 0) < 0.9999])
print('removed passages in a gold source doc:', [(r['qid'], r['removed_in_gold_doc']) for r in ch if r['removed_in_gold_doc']])
print('removed passages containing the gold value (non-list numeric/categorical golds):', [(r['qid'], r['removed_has_gold_value']) for r in ch if r['removed_has_gold_value']])
print('added passages containing the gold value:', [(r['qid'], r['added_has_gold_value']) for r in ch if r['added_has_gold_value']])
for r in ch: print(' ', r['qid'], r['set'], 'score', r['score_now'], '+', r['added'], '-', r['removed'])
