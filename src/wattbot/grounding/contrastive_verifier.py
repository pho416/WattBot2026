"""PROTOTYPE (not wired into any profile): deterministic contrastive operand verification.

Verifies a selected answer against competing evidence in the SAME CP context, without generating a new answer.
Runtime inputs only: question, answer_unit, the selected raw response, and the CP request. No ids, gold or source preferences.

Mechanism
1. Occurrences: wattbot.grounding.citation_lock.build_packet (every visible source occurrence, sha256-authenticated). The candidate-conditioned
   compact Layer 2 packet is NOT used, so competing spans cannot be filtered out by the answer.
2. Operands: numbers with units in the selected answer/explanation, bound to the sentence(s) in the context that print them
   (cited sources first).
3. Diagnosis (question requirement vs operand span), three general mismatch types:
   BOUND      the operand is printed with a bound qualifier (as high as, up to, at most, minimum...) and the question asks for no bound;
   EXCLUSION  the operand's sentence carries an explicit exclusion (excluding, except, not including...) and the question states none;
   ENDPOINT   the question asks for an end of a reported range but the operand is not a printed range endpoint.
4. Replacement (candidate-independent): scan ALL occurrences for sentences with the same unit, the operand's question-aligned
   descriptor terms, and none of the offending qualifiers; resolve "A and B ... x and y, respectively" pairings. For ENDPOINT, a printed
   range "a-b UNIT" whose requested endpoint agrees with the operand to rounding (<=2%).
5. Decision: CORRECT only with a diagnosed mismatch AND a unique replacement value (all candidates within 2%) AND (operand is the answer,
   or the explanation's arithmetic is parsed and reproduces the original answer within 2%). Otherwise KEEP (no mismatch) or UNRESOLVED.
   Uncertainty alone never replaces the answer.
"""
from __future__ import annotations

import json
import math
import re

from wattbot.grounding.citation_lock import build_packet

NUM = r'\d[\d,]*(?:\.\d+)?'
UNITS = r'(?:L/kWh|kWh|MWh|GWh|TWh|Wh|MW|GW|kW|tCO2e|tCO2|kg|liters|litres|L|%|percent|households?|household-years|times)'
NUM_UNIT = re.compile(rf'(?<![\w.])({NUM})\s*(million|billion|thousand)?\s*({UNITS})?(?![\w])')
BOUND = re.compile(r'(?i)\b(as high as|as low as|up to|at most|at least|as much as|no more than|no less than|maximum|minimum|at maximum|at minimum|upper bound|lower bound|ceiling|floor of)\b')
EXCL = re.compile(r'(?i)\b(excluding|exclusive of|except(?: for)?|not including|other than|apart from)\b')
Q_BOUND = re.compile(r'(?i)\b(maximum|minimum|at most|at least|up to|upper bound|lower bound|highest|lowest|peak|ceiling)\b')
Q_RANGE = re.compile(r'(?i)\b(range|spectrum|interval)\b')
Q_UPPER = re.compile(r'(?i)\b(top|upper|highest|high end|maximum|largest)\b')
Q_LOWER = re.compile(r'(?i)\b(bottom|lower|lowest|low end|minimum|smallest)\b')
RANGE = re.compile(rf'({NUM})\s*(?:-|–|—|to)\s*({NUM})\s*({UNITS})?')
COMPARATIVE = re.compile(r'(?i)(lower than|higher than|greater than|less than|smaller than|larger than|compared (?:to|with)|versus|vs\.?|relative to|instead of)\s*[^.;\d]{0,110}$')
YEAR = re.compile(r'^(19|20)\d\d$')
STOP = set('the a an of in on for to and or by with from at as is are was were be been this that these those its it their which what how many much per than then into over under about also more less most each both any all other such can could would should may might will shall do does did using used reported report reports estimated estimate approximately around roughly nearly while whereas when where who whom whose same one two three'.split())


def _f(s):
    return float(s.replace(',', ''))


def _close(a, b, tol=0.02):
    return a == b or (max(abs(a), abs(b)) > 0 and abs(a - b) / max(abs(a), abs(b)) <= tol)


def _stem(w):
    return w[:5]


def _terms(text):
    return {_stem(w) for w in re.findall(r'[a-z][a-z\-./]+', text.lower()) if len(w) > 2 and w not in STOP}


def _sentences(occ):
    t = re.sub(r'\s+', ' ', re.sub(r'\[ref_id=[^\]]+\]', ' ', occ['text']))
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z(])', t) if s.strip()]


def _mentions(text):
    out = []
    for m in NUM_UNIT.finditer(text):
        v = _f(m.group(1)); mult = {'million': 1e6, 'billion': 1e9, 'thousand': 1e3}.get((m.group(2) or '').lower(), 1)
        if YEAR.match(m.group(1)) and not m.group(3):
            continue
        out.append({'raw': m.group(0).strip(), 'value': v * mult, 'printed': m.group(1), 'unit': (m.group(3) or '').lower(), 'start': m.start(), 'end': m.end(),
                    'comparative': bool(COMPARATIVE.search(text[max(0, m.start() - 130):m.start()])) or bool(re.match(r'\s*(?:\w+\s*){0,3}reported by', text[m.end():m.end() + 30]))})
    return out


def _qualifiers(sentence, m):
    clause = sentence[max(0, m['start'] - 60):m['start']]
    return {'bound': bool(BOUND.search(clause)), 'exclusion': bool(EXCL.search(sentence)),
            'range_endpoint': any(_close(_f(a), m['value'], 1e-9) or _close(_f(b), m['value'], 1e-9) for a, b, _ in RANGE.findall(sentence) if m['printed'] in (a, b))}


def _requirement(question):
    return {'bound': bool(Q_BOUND.search(question)), 'exclusion': bool(EXCL.search(question)),
            'range_endpoint': bool(Q_RANGE.search(question)) and (bool(Q_UPPER.search(question)) or bool(Q_LOWER.search(question))),
            'upper': bool(Q_UPPER.search(question)), 'lower': bool(Q_LOWER.search(question))}


UNIT_WORDS = {'kwh', 'mwh', 'gwh', 'twh', 'wh', 'mw', 'gw', 'kw', 'l', 'liters', 'litres', 'kg', 'tco2e', 'tco2', 'percent', 'times'}


def _words(t):
    return [w.lower() for w in re.findall(r'[A-Za-z][A-Za-z-]+', re.sub(r'\[[^\]]*\]', ' ', t)) if w.lower() not in UNIT_WORDS]


def _parallel_roles(sentence, unit):
    """Ordered descriptor-value binding for explicit '..., respectively' constructions.
    Returns None if the sentence is not such a construction, {} if it is but the alignment is not structurally unambiguous,
    else {mention start: descriptor head}. (i) 'A and B ... x U and y U, respectively' -> coordinated pair;
    (ii) 'A ... x U, and B ... y U, respectively' -> the word right before the segments' shared suffix."""
    if 'respectively' not in sentence.lower():
        return None
    nums = [x for x in _mentions(sentence) if x['unit'] == unit]
    if len(nums) < 2:
        return None
    segs, prev = [], 0
    for x in nums:
        segs.append(sentence[prev:x['start']]); prev = x['end']
    later = [[w for w in _words(t) if w not in STOP] for t in segs[1:]]
    if all(not w for w in later):                                  # (i)
        mm = list(re.finditer(r'([A-Za-z][\w-]*)\s+and\s+([A-Za-z][\w-]*)', segs[0]))
        if not mm or len(nums) != 2:
            return {}
        heads = [mm[-1].group(1).lower(), mm[-1].group(2).lower()]
    else:                                                          # (ii)
        toks = [[w for w in _words(t) if w not in STOP] for t in segs]
        if any(not t for t in toks):
            return {}
        k = 0
        while all(len(t) > k + 1 for t in toks) and len({t[-1 - k] for t in toks}) == 1:
            k += 1
        heads = [t[-1 - k] for t in toks]
    if len({_stem(h) for h in heads}) != len(heads):
        return {}
    return {x['start']: h for x, h in zip(nums, heads)}


def _decimals(printed):
    return len(printed.split('.', 1)[1]) if '.' in printed else 0


def _group(cands):
    """Measurement groups: same descriptor role, unit and statistical signature, and rounding-consistent (the coarser printed
    value equals the most precise one rounded to the coarser precision). Numeric closeness alone never merges values."""
    groups = []
    for c in sorted(cands, key=lambda c: -_decimals(c['printed'])):
        for g in groups:
            r = g[0]
            if r['key'] == c['key'] and abs(round(r['value'], _decimals(c['printed'])) - c['value']) < 1e-9:
                g.append(c); break
        else:
            groups.append([c])
    return groups


def _bind(p, mention_raw, value, unit, cited):
    spans = []
    for o in p['occurrences']:
        for s in _sentences(o):
            for m in _mentions(s):
                if _close(m['value'], value, 1e-9) and (not unit or m['unit'] == unit):
                    spans.append({'source_id': o['source_id'], 'occurrence': o['occurrence'], 'sha256': o['sha256'], 'sentence': s, 'mention': m, 'cited': o['source_id'] in cited})
    spans.sort(key=lambda x: (not x['cited'], x['occurrence']))
    return spans


def _arith(expl, answer):
    """Parse 'Dividing A by B' / 'A / B' / 'A - B' / 'A minus B'; return (op, a, b) only if it reproduces the answer within 2%."""
    pats = [(rf'(?i)divid\w*\s+(?:the\s+)?[^0-9]{{0,40}}?({NUM})[^0-9]{{0,40}}?\s+by\s+[^0-9]{{0,30}}?({NUM})', '/'),
            (rf'({NUM})\s*(?:/|÷)\s*({NUM})', '/'), (rf'({NUM})\s*(?:-|−|minus)\s*({NUM})\s*=', '-')]
    for pat, op in pats:
        for mm in re.finditer(pat, expl):
            a, b = _f(mm.group(1)), _f(mm.group(2))
            r = a / b if op == '/' and b else (a - b if op == '-' else None)
            if r is not None and answer is not None and _close(r, answer, 0.02):
                return op, a, b
    return None


def _fmt(x):
    return str(round(x, max(0, 2 - int(math.floor(math.log10(abs(x))))))) if x else '0'


def verify(request, raw_response, question, unit, *, parse_native_answer):
    p = build_packet(request, raw_response, question, unit, parse_native_answer=parse_native_answer)
    if p['abstention']:
        return {'decision': 'KEEP', 'reason': 'abstention (not verified)'}
    resp = json.loads(raw_response); expl = str(resp.get('explanation') or ''); ans_raw = str(resp.get('answer_value'))
    try:
        ans = _f(ans_raw)
    except ValueError:
        ans = None
    cited = set(p['original_ref_id'] if isinstance(p['original_ref_id'], list) else [])
    req = _requirement(question)
    if re.match(r'^\s*\[.*,.*\]\s*$', ans_raw):
        req['bound'] = True        # a range answer legitimately uses bound-qualified (min/max) operands
    diagnoses = []
    seen = set()
    for m in _mentions(expl + ' ' + ans_raw):
        key = (m['value'], m['unit'])
        if key in seen:
            continue
        seen.add(key)
        spans = _bind(p, m['raw'], m['value'], m['unit'], cited)
        if not spans:
            continue
        b = spans[0]; q = _qualifiers(b['sentence'], b['mention'])
        kinds = [k for k in ('bound', 'exclusion') if q[k] and not req[k]]
        if req['range_endpoint'] and not q['range_endpoint'] and ans is not None and _close(m['value'], ans, 0.02):
            kinds.append('endpoint')
        if kinds:
            diagnoses.append({'operand': m['raw'], 'value': m['value'], 'unit': m['unit'], 'mismatch': kinds, 'bound_span': {k: b[k] for k in ('source_id', 'occurrence', 'sha256', 'sentence')}})
    if not diagnoses:
        return {'decision': 'KEEP', 'reason': 'no diagnosed mismatch between question requirements and bound operand spans'}
    d = diagnoses[0]
    bound_sentence = d['bound_span']['sentence']
    qterms = _terms(question)
    desc = (_terms(bound_sentence) & qterms) | ({_stem(d['unit'])} if d['unit'] else set())
    eff_unit = d['unit'] or str(unit or '').lower()
    noun_for_operand = None
    bs_m = [x for x in _mentions(bound_sentence) if _close(x['value'], d['value'], 1e-9)]
    cands = []
    for o in p['occurrences']:
        for s in _sentences(o):
            for m in _mentions(s):
                if 'endpoint' in d['mismatch']:
                    for a, bnum, u in RANGE.findall(s):
                        pick = _f(bnum) if req['upper'] else _f(a)
                        if m['printed'] == (bnum if req['upper'] else a) and (u or '').lower() == eff_unit and _close(pick, d['value'], 0.02) and len(_terms(s) & qterms) >= 2:
                            cands.append({'value': pick, 'printed': m['printed'], 'head': None, 'sig': ('range_endpoint',), 'window': s, 'source_id': o['source_id'], 'occurrence': o['occurrence'], 'sha256': o['sha256'], 'sentence': s})
                    continue
                if m['unit'] != d['unit'] or _close(m['value'], d['value'], 1e-9):
                    continue
                if m['comparative']:
                    continue
                qq = _qualifiers(s, m)
                if any(qq[k] for k in d['mismatch'] if k in qq):
                    continue
                if not desc <= (_terms(s) | {_stem(d['unit'])}):
                    continue
                roles = _parallel_roles(s, m['unit'])
                if roles == {}:
                    continue                                       # parallel construction without unambiguous alignment
                head = roles.get(m['start']) if roles else None
                sig = (qq['bound'], qq['exclusion'], qq['range_endpoint'], len(_mentions(s)) >= 8)
                cands.append({'value': m['value'], 'printed': m['printed'], 'head': head, 'sig': sig, 'window': s[max(0, m['start'] - 80):m['end'] + 80],
                              'source_id': o['source_id'], 'occurrence': o['occurrence'], 'sha256': o['sha256'], 'sentence': s})
    out = {'diagnosis': d, 'descriptor_terms': sorted(desc), 'requirement': req, 'replacement_candidates': cands}
    if not cands:
        return out | {'decision': 'UNRESOLVED', 'reason': 'mismatch diagnosed but no compatible replacement evidence'}
    vocab = {c['head'] for c in cands if c['head']}
    if vocab:
        op_roles = {h for h in vocab if _stem(h) in _terms(bound_sentence)}
        if len({_stem(h) for h in op_roles}) != 1:
            return out | {'decision': 'UNRESOLVED', 'reason': 'operand descriptor role is ambiguous among parallel descriptors'}
        role = _stem(next(iter(op_roles)))
        others = {_stem(h) for h in vocab} - {role}
        cands = [c for c in cands if (c['head'] and _stem(c['head']) == role) or (not c['head'] and not (_terms(c['window']) & others))]
        out['operand_role'] = role; out['role_vocabulary'] = sorted(vocab)
    for c in cands:
        c['key'] = (c['sig'], 'role')
    groups = _group(cands)
    out['measurement_groups'] = [[(c['printed'], c['source_id'], c['occurrence'], c['head']) for c in g] for g in groups]
    if not groups:
        return out | {'decision': 'UNRESOLVED', 'reason': 'no replacement compatible with the operand role'}
    if len(groups) > 1:
        return out | {'decision': 'UNRESOLVED', 'reason': 'mismatch diagnosed but several distinct compatible measurements remain'}
    rep = max(groups[0], key=lambda c: (_decimals(c['printed']), len(_terms(c['sentence']) & qterms), -c['occurrence']))
    if ans is not None and _close(d['value'], ans, 0.02):
        new = rep['printed']
    else:
        ar = _arith(expl, ans)
        if not ar:
            return out | {'decision': 'UNRESOLVED', 'reason': 'replacement found but the explanation arithmetic could not be reproduced'}
        op, a, b = ar
        a2, b2 = (rep['value'], b) if _close(a, d['value'], 1e-9) else (a, rep['value']) if _close(b, d['value'], 1e-9) else (None, None)
        if a2 is None:
            return out | {'decision': 'UNRESOLVED', 'reason': 'diagnosed operand is not an operand of the parsed arithmetic'}
        new = _fmt(a2 / b2 if op == '/' else a2 - b2)
    return out | {'decision': 'CORRECT', 'new_answer_value': new, 'replacement_evidence': {k: rep[k] for k in ('source_id', 'occurrence', 'sha256', 'sentence', 'printed')}}
