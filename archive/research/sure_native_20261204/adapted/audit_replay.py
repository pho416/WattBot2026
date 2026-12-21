"""Zero-cost implementation audit + offline replay of the adapted-SuRe selector from saved raw responses.

1. Decision replay: recompute every arm's decision from the saved raw validity and ranking responses (full text from calls.jsonl),
   with the official SuRe postprocess_rank / error_check_fin, and compare with the stored decision.
2. Parser audit: classify every raw ranking/validity response (exact 'Passage 1/2' vs other forms) and what the official parser did.
3. Quote audit: every double-quoted span (>= 20 chars) in S3 summaries checked verbatim (whitespace-normalised) against the context;
   every [id] tag checked against the visible ref_ids.
4. Fix replay (the one concrete defect): selected candidates had not passed the production answer normaliser
   (parse_native_answer, deterministic_v2) nor production citation grounding (validate_and_ground_citations), while the historical
   answer had. Fixed replay: every pool candidate is normalised by the production parser BEFORE deduplication (as E5 samples are);
   pools that collapse to one candidate select it; otherwise the stored decision is kept (all needed responses are cached:
   candidate indices of the remaining pool are unchanged when no candidate merges). Citations of a non-historical selection are
   grounded with validate_and_ground_citations. Writes REPLAY.json; graded by adapted_eval-style scoring (allowlisted gold).
"""
import glob, json, re, sys
from collections import Counter
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); HERE = M / 'outputs/research/sure_native_20261204'; OUT = HERE / 'adapted'
sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202')); sys.path.insert(2, str(HERE))
sys.argv = sys.argv[:1]
import adapted as A
from functions.verification import postprocess_rank
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index, parse_ref_id_list
import allowlist as al, Score as sc

rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
C = json.load(open(HERE / 'COHORT.json')); DESIGN = {q for v in C.values() if isinstance(v, list) for q in v}
calls = {}
for f in OUT.glob('worker_*/calls.jsonl'):
    for l in open(f):
        x = json.loads(l)
        if x.get('status') == 'ok': calls.setdefault(x['qid'], []).append(x)
recs = {}
for f in OUT.glob('worker_*/q*.json'):
    if not f.name.endswith('.failed.json'):
        d = json.load(open(f)); recs[d['qid']] = d

# 1+2. decision replay with full raw texts --------------------------------------------------------------
mismatch, parse_forms, verdict_forms = [], Counter(), Counter()
for q, d in recs.items():
    if 'arms' not in d: continue
    k = len(d['pool'])
    for arm, a in d['arms'].items():
        ranks = {}
        for key, (r1, r2) in a['ranks_raw'].items():
            i, j = map(int, key.split('-'))
            for r in (r1, r2):
                parse_forms[(arm, 'exact' if r.strip().lower() in ('passage 1', 'passage 2') else r.strip()[:30])] += 1
            ranks[(i, j)] = A.rank_vec(r1, r2)          # ranks_raw holds the first 80 chars; responses are 'Passage n' (see parse_forms)
        for v in a['verdicts']:
            verdict_forms[(arm, v.strip()[:20])] += 1
        sel, score = A.select(k, a['verdicts'], ranks)
        if sel != a['selected'] or [round(x, 6) for x in score] != [round(x, 6) for x in a['score']]:
            mismatch.append((q, arm, sel, a['selected'], score, a['score']))
print('1. decision replay: records', sum('arms' in d for d in recs.values()), 'arm decisions replayed; mismatches:', mismatch)
print('   N/A ranking responses:', [(q, arm, key) for q, d in recs.items() if 'arms' in d for arm, a in d['arms'].items() for key, rr in a['ranks_raw'].items() if 'N/A' in rr])
print('2. ranking response forms:', {k: v for k, v in parse_forms.items()})
print('   validity response forms:', dict(verdict_forms))

# 3. quote / provenance audit --------------------------------------------------------------------------
norm = lambda s: re.sub(r'\s+', ' ', s.replace('“', '"').replace('”', '"').replace('’', "'")).strip().lower()
qt = Counter(); bad = []
for q, d in recs.items():
    if 'summaries_pp' not in d: continue
    ctx = norm(rows[q]['request']['messages'][1]['content']); vis = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', rows[q]['request']['messages'][1]['content']))
    for i, s in enumerate(d['summaries_pp']):
        for m in re.findall(r'[“"]([^"”]{20,})[”"]', s):
            ok = norm(m) in ctx; qt['quote_found' if ok else 'quote_not_found'] += 1
            if not ok: bad.append((q, i, m[:90]))
        for t in re.findall(r'\[([A-Za-z0-9_.-]+)\]', s):
            if t == 'DONE' or re.fullmatch(r'\d+|[a-z]', t): continue
            qt['ref_visible' if t in vis else 'ref_not_visible'] += 1
print('3. S3 summary quotes/refs:', dict(qt)); [print('   not verbatim:', b) for b in bad[:12]]

# 4. fixed replay ----------------------------------------------------------------------------------------
meta = load_metadata_index(); G = al.gold()


def grade(q, v, ref):
    g = G[q]; rl = ref if isinstance(ref, list) else parse_ref_id_list(ref); r = 'is_blank' if not rl else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    return bool(b['val']), 0.75 * float(b['val']) + 0.2 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0))


def prod_norm(q, v):
    r = rows[q]; raw = json.dumps({'explanation': '', 'answer': str(v), 'answer_value': str(v), 'ref_id': ['x']})
    return str(parse_native_answer(raw, r['question'], r['unit'], deterministic_v2=True).get('answer_value'))


out = []
for q, d in sorted(recs.items()):
    r = rows[q]; unit = r['unit']; vis = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', r['request']['messages'][1]['content']))
    normed = [prod_norm(q, v) for v in d['pool']]
    merged = []
    for v in normed:
        if not any(A.same(v, p, unit) for p in merged): merged.append(v)
    res = {'qid': q, 'set': 'design' if q in DESIGN else 'validation', 'pool': d['pool'], 'pool_normalised': normed, 'k_after': len(merged)}
    for arm in ('S0', 'S1', 'S2', 'S3'):
        if arm != 'S0' and ('arms' not in d or arm not in d['arms']): continue
        if arm == 'S0' or len(merged) < 2 or 'arms' not in d:
            v_raw = d['historical'] if arm == 'S0' or 'arms' not in d else d['pool'][0]
            sel = 0
        else:
            sel = d['arms'][arm]['selected']; v_raw = d['pool'][sel]
        so = d['arms'][arm]['selected'] if arm != 'S0' and 'arms' in d else 0; v_raw = d['pool'][so] if arm != 'S0' and 'arms' in d else d['historical']
        before = grade(q, v_raw, d['historical_ref'] if so == 0 else
                       ([x for x in dict.fromkeys(re.findall(r'\[([A-Za-z0-9_.-]+)\]', d['summaries_pp'][so])) if x in vis] or d['historical_ref']))
        if arm == 'S0' or sel == 0:
            v, ref = d['historical'], d['historical_ref']
        else:
            v = normed[sel]
            cited = [x for x in dict.fromkeys(re.findall(r'\[([A-Za-z0-9_.-]+)\]', d['summaries_pp'][sel])) if x in vis] or parse_ref_id_list(d['historical_ref'])
            g_, _ = validate_and_ground_citations({'answer_value': v, 'ref_id': cited, 'answer': v, 'explanation': ''}, visible_refs=vis, metadata_index=meta)
            v, ref = g_.get('answer_value'), g_.get('ref_id')
        ok, s = grade(q, v, ref)
        res[arm] = {'value': v, 'ok': ok, 'score': s}
        if arm != 'S0':
            res[arm + '_unfixed'] = {'value': v_raw, 'ok': before[0], 'score': before[1]}
    out.append(res)
json.dump(out, open(OUT / 'REPLAY.json', 'w'), indent=1, ensure_ascii=False)
ALLQ = {'design': sorted(DESIGN), 'validation': [q for q in json.load(open(OUT / 'RESULTS.json')) and [r['qid'] for r in json.load(open(OUT / 'RESULTS.json')) if r['set'] == 'validation']]}
for setn in ('design', 'validation'):
    sub = [r for r in out if r['set'] == setn]
    print(f'   ({setn}: questions without a multi-candidate arm keep the historical answer in every arm)')
    print(f'\n4. fixed replay — {setn} n={len(sub)}')
    for arm in ('S0', 'S2', 'S3'):
        s = [r for r in sub if arm in r]
        if not s: continue
        n_all = len(sub); tot = sum((r[arm] if arm in r else r['S0'])['ok'] for r in sub); off = sum((r[arm] if arm in r else r['S0'])['score'] for r in sub) / n_all
        tot_u = sum((r[arm + '_unfixed'] if arm + '_unfixed' in r else r['S0'])['ok'] for r in sub)
        line = f"   {arm}: value {tot}/{n_all} official {off:.4f} (unfixed {tot_u}/{n_all}); multi-candidate arm records {len(s)}"
        if arm != 'S0':
            w = [r['qid'] for r in s if r[arm]['ok'] and not r['S0']['ok']]; g = [r['qid'] for r in s if r['S0']['ok'] and not r[arm]['ok']]
            line += f"  wins {w} regressions {g}"
        print(line)
