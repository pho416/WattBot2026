"""Zero-cost test of three gold-independent discriminators suggested by the candidate analysis (no LLM).
R1 question-redundancy trim (categorical spans): drop leading/trailing answer tokens whose stem occurs in the question.
R2 list serialization: question asks for 'two/three/both ...' items and the answer is 'A and B' / 'A, B' -> '(A,B)'.
R3 stated-over-derived (numeric, E5 split only): when E5 samples disagree and the question has no computation cue, prefer the
   sample whose every number appears verbatim in the context over one containing a number absent from the context."""
import json, re, sys
from pathlib import Path
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026')
STOP = {'the', 'a', 'an', 'of', 'its', 'to', 'in', 'on', 'for', 'and', 'by', 'with', 'is', 'are', 'what', 'which'}


def toks(s): return re.findall(r'[a-z0-9]+(?:[-.][a-z0-9]+)*', s.lower())


def stem_in(t, qtoks):
    return any(t == u or (len(t) >= 5 and len(u) >= 5 and (t.startswith(u[:6]) or u.startswith(t[:6]))) for u in qtoks)


def r1(ans, question, unit):
    if unit != 'is_blank' or not isinstance(ans, str) or ans == 'is_blank' or re.search(r'\d', ans): return ans
    words = ans.split(); qt = toks(question)
    if len(words) < 2: return ans
    red = lambda w: (toks(w) and all(t in STOP or stem_in(t, qt) for t in toks(w)))
    content = lambda w: any(t not in STOP for t in toks(w))
    i, j = 0, len(words)
    while i < j - 1 and red(words[i]) and (content(words[i]) or i < j - 1): i += 1
    while j > i + 1 and red(words[j - 1]): j -= 1
    # only trim if a removed token is a content word (not just stopwords) and the kept core is not itself fully redundant
    removed = words[:i] + words[j:]; kept = words[i:j]
    if not any(content(w) for w in removed) or all(red(w) for w in kept): return ans
    out = ' '.join(kept)
    out = re.sub(r'\s+(of|its|the|to|in|for|and|by|with)$', '', out)
    return out


def r2(ans, question, unit):
    if not isinstance(ans, str) or ans.startswith(('(', '[')) or ans == 'is_blank': return ans
    if not re.search(r'\b(which|what|name|list)\b.*\b(two|three|both)\b|\b(two|three)\b\s+\w+\??$|\bboth\b', question.lower()): return ans
    parts = [p.strip() for p in re.split(r'\s*(?:,\s*and\s+|,\s*|\s+and\s+)\s*', ans) if p.strip()]
    return f"({','.join(parts)})" if len(parts) in (2, 3) else ans


CUE = re.compile(r'how many times|ratio|difference|total|combined|sum|percent(age)? (increase|decrease|reduction)|times (more|less|larger|higher)|multiply|divid|per year|annual', re.I)


def nums(s): return re.findall(r'\d+(?:\.\d+)?', re.sub(r'(?<=\d),(?=\d{3})', '', str(s)))


def r3(samples, question, ctx, chosen):
    vals = list(dict.fromkeys(str(s) for s in samples))
    if len(vals) < 2 or CUE.search(question.replace('per year', '')) and False: pass
    if len(vals) < 2 or re.search(r'how many times|ratio|difference|total|combined|sum of|times (more|less)', question, re.I): return chosen
    c = re.sub(r'(?<=\d),(?=\d{3})', '', ctx)
    stated = lambda v: nums(v) and all(re.search(rf'(?<![\d.]){re.escape(n)}(?![\d])', c) for n in nums(v))
    if stated(chosen): return chosen
    alt = [v for v in vals if stated(v)]
    return alt[0] if len(alt) == 1 else chosen
