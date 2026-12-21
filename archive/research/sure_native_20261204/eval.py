"""Eval-side (allowlisted exposed gold only). Candidate oracle vs SuRe final selection vs historical final prediction,
plus information preservation in SuRe's candidate-conditioned summaries.

SuRe emits short free-text answers (<=3 words). They are mapped to answer_value by one fixed, gold-independent rule:
measurement unit -> numbers with thousands separators removed; two numbers joined by a range marker -> [a,b]; otherwise the first
number. Unit 'is_blank' -> the text with surrounding punctuation stripped. Official-score projection keeps the historical ref_id
(SuRe produces no citations)."""
import json, re, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); sys.path.insert(0, str(M)); sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202'))
import allowlist as al, Score as sc
from repro.stage17.submit_pipeline import parse_ref_id_list
HERE = M / 'outputs/research/sure_native_20261204'
G = al.gold(); C = json.load(open(HERE / 'COHORT.json'))
rows = {json.loads(l)['qid']: json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')}
NUM = r'(?<![\d.])-?\d+(?:\.\d+)?'


def to_value(text, unit):
    t = (text or '').strip()
    if unit and unit != 'is_blank':
        s = re.sub(r'(?<=\d),(?=\d{3})', '', t); n = re.findall(NUM, s)
        if len(n) >= 2 and re.search(r'\d\s*(?:-|–|to)\s*-?\d', s): return f'[{n[0]},{n[1]}]'
        return n[0] if n else t
    return t.strip(' .,;:"\'')


def val_ok(q, v):
    g = G[q]
    return bool(sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': 'x'})['val'])


def score(q, v, ref):
    g = G[q]; rl = parse_ref_id_list(ref); r = 'is_blank' if not rl else json.dumps(rl)
    b = sc.row_bits(g, {'answer_value': str(v), 'answer_unit': g.get('answer_unit') or '', 'ref_id': r})
    return 0.75 * float(b['val']) + 0.2 * float(sc.ref_prf(g['ref_id'], r)[2]) + 0.05 * float(b.get('na', 0))


def cand_list(od):
    sys.path.insert(0, str(M / 'references/upstream/sure_iclr24'))
    import types; sys.modules.setdefault('openai', types.ModuleType('openai'))
    from functions.gen_candidates import post_process_candidate
    return post_process_candidate(json.load(open(od / 'candidates.json')))[0]


group = {q: k for k, v in C.items() if isinstance(v, list) for q in v}
out, tot = [], {}
for wd in sorted(HERE.glob('worker_*')):
    for od in sorted(p for p in wd.iterdir() if p.is_dir() and (p / 'results_summary.json').exists()):
        q = od.name; r = rows[q]; unit = r['unit']
        fin = json.load(open(wd / 'final.json')); fin = next(x['final'] for x in fin if x['qid'] == q)
        cands = cand_list(od); cv = [to_value(c, unit) for c in cands]
        hv, href = r['prediction'].get('answer_value'), r['prediction'].get('ref_id')
        fv = to_value(fin, unit)
        s1, s2 = (json.load(open(od / f'summary{i}.json'))[0] for i in (1, 2))
        ctx = r['request']['messages'][1]['content']; refs = set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)', ctx))
        info = []
        for c, s in zip(cands, (s1, s2)):
            nums = re.findall(NUM, re.sub(r'(?<=\d),(?=\d{3})', '', c))
            info.append({'cand_value_in_summary': all(n in re.sub(r'(?<=\d),(?=\d{3})', '', s) for n in nums) if nums else (c.lower() in s.lower()),
                         'unit_in_summary': (unit == 'is_blank') or any(w.lower() in s.lower() for w in re.findall(r'[A-Za-z]+', unit)[:1]),
                         'ref_id_in_summary': any(x in s for x in refs), 'summary_na': s == 'N/A'})
        rec = {'qid': q, 'group': group.get(q), 'unit': unit, 'gold': G[q]['answer_value'], 'historical': hv, 'hist_ok': val_ok(q, hv),
               'candidates': cands, 'cand_values': cv, 'cand_ok': [val_ok(q, v) for v in cv], 'hist_in_cands': any(str(hv) == v or (unit != 'is_blank' and val_ok(q, v) == val_ok(q, hv) and v == str(hv)) for v in cv),
               'final_raw': fin, 'final_value': fv, 'final_ok': val_ok(q, fv), 'official_hist': score(q, hv, href), 'official_sure': score(q, fv, href),
               'verify': [json.load(open(od / f'verif{i}.json'))[0] for i in (1, 2)], 'indices': json.load(open(od / 'indices.json')), 'summary_info': info}
        rec['oracle_ok'] = any(rec['cand_ok']); out.append(rec)
json.dump(out, open(HERE / 'RESULTS.json', 'w'), indent=1, ensure_ascii=False)
n = len(out)
print(f'n={n}')
for g in [None, 'failures_historical_wrong', 'binding_diag_historical_right', 'controls_numeric', 'controls_categorical']:
    s = [r for r in out if g is None or r['group'] == g]
    if not s: continue
    print(f"{g or 'ALL':32} n={len(s):2} hist {sum(r['hist_ok'] for r in s):2}  sure_oracle {sum(r['oracle_ok'] for r in s):2}  sure_final {sum(r['final_ok'] for r in s):2}"
          f"  official hist {sum(r['official_hist'] for r in s)/len(s):.4f} sure {sum(r['official_sure'] for r in s)/len(s):.4f}")
print('\nselection loss (oracle right, final wrong):', [r['qid'] for r in out if r['oracle_ok'] and not r['final_ok']])
print('generation miss (no candidate right):', [r['qid'] for r in out if not r['oracle_ok']])
print('fixes vs historical:', [r['qid'] for r in out if r['final_ok'] and not r['hist_ok']], ' regressions:', [r['qid'] for r in out if r['hist_ok'] and not r['final_ok']])
si = [i for r in out for i in r['summary_info'] if not i['summary_na']]
print(f"summaries {len(si)}: candidate value kept {sum(i['cand_value_in_summary'] for i in si)}, unit kept {sum(i['unit_in_summary'] for i in si)}, any ref_id kept {sum(i['ref_id_in_summary'] for i in si)}")
print('\nqid  grp  hist | cands -> final | gold')
for r in out:
    print(f"{r['qid']} {r['group'][:8]:8} {str(r['hist_ok'])[0]} {str(r['historical'])[:22]:22} | {[c[:20] for c in r['candidates']]} {''.join('T' if x else 'F' for x in r['cand_ok'])} -> {r['final_raw'][:22]!r} {str(r['final_ok'])[0]} | {r['gold'][:22]}")
