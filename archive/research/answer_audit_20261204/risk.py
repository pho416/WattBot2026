"""Gold-free risk signals for answered questions (prioritisation, not correctness). Evaluated against exposed gold (eval-side only)."""
import json, re, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); W = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint')
sys.path.insert(0, str(M))
import wattbot; wattbot.__path__.insert(0, str(W / 'wattbot'))
from wattbot import cp_evirag_graph as eg
import importlib.util
_s = importlib.util.spec_from_file_location('ec', W / 'wattbot/cp_evidence_completion.py'); ec = importlib.util.module_from_spec(_s); _s.loader.exec_module(ec)
from repro.stage17.submit_pipeline import parse_ref_id_list

NUM = re.compile(r'(?<![\w.])-?\d[\d,]*\.?\d*')
MULTI = re.compile(r"(?i)\b(ratio|how many times|times (?:more|less|larger|higher|greater)|difference|differ|combined|in total|total of|sum|"
                   r"per (?:query|request|token|household|year)|using (?:the|that|this|these)|if |assum|convert|equivalent|estimate the|percentage (?:of|increase|decrease|reduction))\b")
LISTQ = re.compile(r"(?i)\b(which two|what two|both|name the two|list|which (?:three|four)|two (?:stages|models|types|components|metrics))\b")


def blocks(req):
    body = req['messages'][1]['content']; body = body.split('Context:', 1)[1] if 'Context:' in body else body
    return [(m.group(1), m.group(2)) for m in eg._BLOCK.finditer(body)]


def nums(s):
    out = set()
    for t in NUM.findall(str(s)):
        try:
            out.add(float(t.replace(',', '')))
        except ValueError:
            pass
    return out


def signals(r):
    p = r['prediction']; av = str(p.get('answer_value')); unit = r['unit']; q = r['question']
    refs = parse_ref_id_list(p.get('ref_id')) or []
    sv = [str(s.get('answer_value')) for s in r['samples']]
    norm = lambda v: re.sub(r'[\s,]', '', v.lower())
    expl = ''
    m = re.search(r'"explanation"\s*:\s*"(.*?)",\s*"answer"', r.get('raw_content') or '', re.S)
    if m: expl = m.group(1)
    bl = blocks(r['request'])
    cited_text = ' '.join(t for ref, t in bl if ref in refs)
    prof = ec.profile(q, unit)
    numeric = unit != 'is_blank'
    qt = eg._toks(q)
    # competing measurements: distinct numbers in question-relevant blocks that carry the requested unit form
    comp = set()
    if numeric and prof.get('unit_forms'):
        for ref, t in bl:
            if len(qt & eg._toks(t)) / max(1, len(qt)) >= 0.35:
                for sent in re.split(r'(?<=[.;])\s+', t):
                    if any(u in sent.lower() for u in prof['unit_forms']):
                        comp |= nums(sent)
    an = nums(av)
    rv = (r.get('receipt') or {}).get('rafr_visual') or {}
    return {
        'sample_disagree': len({norm(v) for v in sv}) > 1,
        'architectures_n': len(sv),
        'multi_operand': bool(MULTI.search(q)) or eg.applies(q, unit),
        'computed_expl': bool(re.search(r'(?i)\b(divid|multipl|subtract|sum of|times|ratio|convert|×|\*|/ )', expl)),
        'competing_measurements': len(comp) >= 4,
        'answer_not_in_cited': numeric and bool(an) and not (an & nums(cited_text)),
        'over_citation': len(refs) >= 3,
        'visual_failed': bool(rv.get('triggered')) and rv.get('status') != 'enriched',
        'verifier_changed': bool((r.get('verifier') or {}).get('applied')) if isinstance(r.get('verifier'), dict) else False,
        'layer2_changed': bool((r.get('layer2') or {}).get('changed')) if isinstance(r.get('layer2'), dict) else False,
        'list_question_single_answer': bool(LISTQ.search(q)) and not re.search(r'[,;(]| and ', av),
        'range_answer': av.startswith('['),
        'long_span': unit == 'is_blank' and len(av.split()) >= 4,
    }


if __name__ == '__main__':
    sys.path.insert(1, str(M / 'outputs/research/phase2_failure_analysis_20261202'))
    import allowlist as al, Score as sc
    G = al.gold()
    rows = [json.loads(l) for l in open(M / 'outputs/research/answer_audit_20261204/EXPOSED_SET.jsonl')]
    data = []
    for r in rows:
        p = r['prediction']; av = str(p.get('answer_value'))
        if av == 'is_blank':
            continue
        ok = bool(sc.row_bits(G[r['qid']], {'answer_value': av, 'answer_unit': G[r['qid']]['answer_unit'] or '', 'ref_id': 'x'})['val'])
        data.append((r['qid'], ok, signals(r)))
    n = len(data); bad = [d for d in data if not d[1]]
    print(f'answered exposed n={n}, wrong={len(bad)} ({", ".join(d[0] for d in bad)})')
    keys = list(data[0][2])
    print(f"{'signal':28} fired  wrong_caught  precision  (base rate {len(bad)/n:.2f})")
    for k in keys:
        if k == 'architectures_n':
            continue
        f = [d for d in data if d[2][k]]; w = [d for d in f if not d[1]]
        print(f"{k:28} {len(f):5}  {len(w):3}/{len(bad)}       {len(w)/max(1,len(f)):.2f}   {' '.join(d[0] for d in w)}")
    score = lambda s: sum(int(bool(s[k])) for k in keys if k != 'architectures_n')
    print('\nrisk score (count of signals) vs error:')
    for t in range(0, 7):
        f = [d for d in data if score(d[2]) >= t]; w = [d for d in f if not d[1]]
        print(f'  >= {t}: flagged {len(f):3}  wrong {len(w)}/{len(bad)}  precision {len(w)/max(1,len(f)):.2f}')
    json.dump([{'qid': q, 'correct': ok, **s} for q, ok, s in data], open(M / 'outputs/research/answer_audit_20261204/RISK_EXPOSED.json', 'w'), indent=1)
