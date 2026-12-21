"""Zero-cost structural analysis of S3 over all saved records (cached responses only).

A. Summary stance vs ranking: each S3 summary's stance toward its own candidate = its S3 validity verdict (True = supports) and a
   refutation-cue check; for every order-consistent pairwise decision, how often the winner's OWN summary refutes it, and whether
   the winner is the candidate the LOSER's summary argues for (cross-summary support).
B. Candidate span: does the exact candidate string occur in a verbatim-verified quote / anywhere in its own summary.
C. Replay exactness after production normalisation: exact (pool unchanged), collapsed (k -> 1, trivially historical),
   approximate (2 <= k' < k: cached pairs among survivors are reused, but summaries were written with the old choice list).
D. Gold-independent fallback policies on the corrected pools (EXPLORATORY: validation failures were already inspected):
   P0 native S3 decision; P1 keep historical if no survivor passes validity; P2 replace only if the selected challenger passes
   validity; P3 replace only if the historical-vs-selected pairwise decision is order-consistent (both orders agree, no N/A) in
   favour of the challenger; P2+P3 both.
"""
import json, re, sys
from collections import Counter
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); HERE = M / 'outputs/research/sure_native_20261204'; OUT = HERE / 'adapted'
sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202')); sys.path.insert(2, str(HERE))
sys.argv = sys.argv[:1]
import adapted as A
from repro.stage15.stage15_runner import parse_native_answer
from repro.stage17.submit_pipeline import parse_ref_id_list
import allowlist as al, Score as sc

rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
C = json.load(open(HERE / 'COHORT.json')); DESIGN = {q for v in C.values() if isinstance(v, list) for q in v}
recs = {}
for f in OUT.glob('worker_*/q*.json'):
    if not f.name.endswith('.failed.json'):
        d = json.load(open(f)); recs[d['qid']] = d
G = al.gold()
REFUTE = re.compile(r'do(?:es)? not (?:directly )?(?:support|show|report)|not supported|is therefore not supported|points the other way|instead (?:points|supports)|contradict', re.I)
norm = lambda s: re.sub(r'\s+', ' ', s.replace('“', '"').replace('”', '"').replace('’', "'")).strip().lower()


def ok(q, v):
    g = G[q]; return bool(sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': 'x'})['val'])


def prod_norm(q, v):
    r = rows[q]; raw = json.dumps({'explanation': '', 'answer': str(v), 'answer_value': str(v), 'ref_id': ['x']})
    return str(parse_native_answer(raw, r['question'], r['unit'], deterministic_v2=True).get('answer_value'))


# A + B ------------------------------------------------------------------------------------------------
stance = Counter(); pair = Counter(); cross = []; span = Counter(); examples = []
for q, d in recs.items():
    if 'arms' not in d or 'S3' not in d['arms']: continue
    a = d['arms']['S3']; pool = d['pool']; S = d['summaries_pp']; ctx = norm(rows[q]['request']['messages'][1]['content'])
    sup = ['True' in v for v in a['verdicts']]; ref = [bool(REFUTE.search(s)) for s in S]
    for i, s in enumerate(S):
        stance[('validity_true' if sup[i] else 'validity_false', 'refute_cue' if ref[i] else 'no_refute_cue')] += 1
        quotes = [m for m in re.findall(r'[“"]([^"”]{8,})[”"]', s) if norm(m) in ctx]
        c = pool[i].lower()
        span['cand_in_verbatim_quote' if any(c in norm(m) for m in quotes) else 'cand_in_summary_only' if c in s.lower() else 'cand_absent'] += 1
        if c not in s.lower(): examples.append((q, i, pool[i]))
    for key, rv in a['ranks'].items():
        i, j = map(int, key.split('-'))
        if rv == [0.5, 0.5]: pair['inconclusive'] += 1; continue
        w, l = (i, j) if rv == [1, 0] else (j, i)
        pair[('winner_own_summary', 'supports' if sup[w] else 'refutes', 'loser_own_summary', 'supports' if sup[l] else 'refutes')] += 1
        if not sup[w] and not sup[l] and pool[w].lower() in S[l].lower():
            cross.append((q, pool[w], pool[l]))
print('A. S3 summary stance (validity verdict x refutation cue):', dict(stance))
print('   order-consistent pairwise decisions by own-summary stance:'); [print('     ', k, v) for k, v in pair.items()]
print('   both refute & winner named in loser summary (cross-summary support):', cross)
print('B. candidate span in its own summary:', dict(span), '| candidate string absent:', examples[:10])

# C + D -----------------------------------------------------------------------------------------------
res, exact = [], Counter()
for q, d in sorted(recs.items()):
    r = rows[q]; unit = r['unit']; hist = d['historical']
    if 'arms' not in d or 'S3' not in d['arms']:
        res.append({'qid': q, 'set': 'design' if q in DESIGN else 'validation', 'mode': 'no_arm', **{p: hist for p in ('P0', 'P1', 'P2', 'P3', 'P23')}, 'hist': hist}); continue
    a = d['arms']['S3']; pool = d['pool']; normed = [prod_norm(q, v) for v in pool]
    keep = []                                                     # surviving original indices after normalisation + dedupe
    for i, v in enumerate(normed):
        if not any(A.same(v, normed[k], unit) for k in keep): keep.append(i)
    mode = 'exact' if len(keep) == len(pool) else 'collapsed' if len(keep) < 2 else 'approximate'
    exact[mode] += 1
    if len(keep) < 2:
        out = {p: hist for p in ('P0', 'P1', 'P2', 'P3', 'P23')}
    else:
        ranks = {(keep.index(i), keep.index(j)): v for key, v in a['ranks'].items() for i, j in [tuple(map(int, key.split('-')))] if i in keep and j in keep}
        verd = [a['verdicts'][i] for i in keep]
        sel_k, _ = A.select(len(keep), verd, ranks); sel = keep[sel_k]
        chal = normed[sel]; h_idx = 0 if hist != 'is_blank' else None
        passes = 'True' in a['verdicts'][sel]
        any_pass = any('True' in a['verdicts'][i] for i in keep)
        raw = a['ranks_raw'].get(f'0-{sel}') if h_idx is not None and sel != 0 else None
        decisive = bool(raw) and 'N/A' not in raw and a['ranks'].get(f'0-{sel}') == [0, 1]
        repl = lambda cond: chal if (sel != 0 and cond) else hist
        out = {'P0': chal if sel != 0 else hist, 'P1': repl(any_pass), 'P2': repl(passes), 'P3': repl(decisive), 'P23': repl(passes and decisive)}
    res.append({'qid': q, 'set': 'design' if q in DESIGN else 'validation', 'mode': mode, 'hist': hist, **out})
print('\nC. replay exactness of S3 records after normalisation:', dict(exact),
      '| approximate:', [x['qid'] for x in res if x['mode'] == 'approximate'])
json.dump(res, open(OUT / 'POLICIES.json', 'w'), indent=1, ensure_ascii=False)
print('\nD. fallback policies (EXPLORATORY), value accuracy; wins/regressions vs historical')
for setn in ('design', 'validation'):
    sub = [x for x in res if x['set'] == setn]
    for p in ('P0', 'P1', 'P2', 'P3', 'P23'):
        w = [x['qid'] for x in sub if ok(x['qid'], x[p]) and not ok(x['qid'], x['hist'])]
        g = [x['qid'] for x in sub if ok(x['qid'], x['hist']) and not ok(x['qid'], x[p])]
        print(f"   {setn:10} {p:4} {sum(ok(x['qid'], x[p]) for x in sub):2}/{len(sub)}  wins {w}  regressions {g}")
