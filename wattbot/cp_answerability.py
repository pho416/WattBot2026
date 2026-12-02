"""Two-stage answerability verifier (post-generation, opt-in; never changes an answer except to abstain).

Stage 1 (cheap): question + answer + explanation + the cited sources' snippets from the saved M1 request -> SUPPORTED or CONCERN (a concrete
mismatch of entity / attribute / scope / time / measurement role). Stage 2 runs only on CONCERN: the full saved context decides KEEP, ABSTAIN or
INCONCLUSIVE. Only ABSTAIN with a named missing element changes the prediction (to a full abstention: answer_value, ref_id, ref_url and
supporting_materials 'is_blank'). INCONCLUSIVE, errors and malformed output keep the original answer. Gold, ids and leaderboard data are never used.
"""
from __future__ import annotations

import copy
import json
import re

_REF = re.compile(r'^\[ref_id=([A-Za-z0-9_.-]+)\]')
_TAIL = '\n\nReturn STRICT JSON'

STAGE1_SYSTEM = (
    "You audit an answer produced by a document question-answering system. Using ONLY the quoted evidence, check whether it supports the answer "
    "for exactly what the question asks: the same entity, system or organization; the same attribute or metric; the same scope or population; "
    "the same time period or year; and the same measurement role (for example total vs. per-unit, mean vs. maximum, projected vs. measured). "
    "Report CONCERN only for a concrete mismatch or a missing required element, such as: the question asks about 2019 but the evidence is about "
    "2023; the question asks about company X but the evidence is about company Y; the question asks for water use but the evidence gives energy. "
    "Wording differences, unit conversions, rounding, and arithmetic derived from stated values are NOT concerns. "
    'Reply with JSON only: {"verdict": "SUPPORTED" or "CONCERN", "element": "entity|attribute|scope|time|role|other|none", "reason": "one sentence"}')

STAGE2_SYSTEM = (
    "You decide whether a question can be answered from the provided documents. A first check raised a concern about the candidate answer. "
    "Read the whole context and decide:\n"
    "KEEP - some passage supports the candidate answer (or an equivalent value) for exactly what is asked, even if it was not the cited one.\n"
    "ABSTAIN - no passage provides the requested information for the exact entity, attribute, scope, time period and measurement role; the "
    "candidate relies on a different entity, period, scope or role.\n"
    "INCONCLUSIVE - you cannot decide with confidence.\n"
    "Missing or imperfect citations alone are never a reason to abstain. "
    'Reply with JSON only: {"decision": "KEEP" or "ABSTAIN" or "INCONCLUSIVE", "missing_element": "what exactly is absent, or empty", '
    '"supporting_passage": "short quote or empty", "reason": "one sentence"}')


def _context(m1_request: dict) -> str:
    msg = m1_request['messages'][1]['content']
    return msg[:msg.index(_TAIL)] if _TAIL in msg else msg


def _refs(value) -> list:
    if isinstance(value, list):
        return [str(x) for x in value]
    s = str(value or '')
    return re.findall(r"[A-Za-z0-9_.-]+", s) if s and s != 'is_blank' else []


def cited_packet(m1_request: dict, pred: dict, max_chars: int = 9000) -> str:
    """Snippets of the cited sources, those printing the answer's numbers/words first."""
    ctx = _context(m1_request)
    body = ctx.split('Context:', 1)[1] if 'Context:' in ctx else ctx
    cited = set(_refs(pred.get('ref_id')))
    av = str(pred.get('answer_value') or '')
    keys = [k for k in re.findall(r'\d+(?:\.\d+)?', av)] or [w for w in re.findall(r'[A-Za-z]{4,}', av)][:3]
    snips = []
    for s in body.split('\n---\n'):
        m = _REF.match(s.strip())
        if m and m.group(1) in cited:
            snips.append(s.strip())
    snips.sort(key=lambda s: -sum(1 for k in keys if k.lower() in s.lower()))
    out, n = [], 0
    for s in snips:
        if n + len(s) > max_chars:
            continue
        out.append(s); n += len(s)
    return '\n---\n'.join(out)


def _body(shape: dict, system: str, user: str, effort: str, max_tokens: int) -> dict:
    b = copy.deepcopy(shape)
    b.update(temperature=0, reasoning={'effort': effort}, max_tokens=max_tokens)
    b['messages'] = [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]
    return b


def _json(response: dict):
    ch = (response.get('choices') or [{}])[0]
    if ch.get('finish_reason') != 'stop':
        return None
    m = re.search(r'\{.*\}', (ch.get('message') or {}).get('content') or '', re.S)
    return json.loads(m.group(0)) if m else None


def verify_answerability(m1_request: dict, question: str, unit: str, pred: dict, *, dispatch, abstain_elements=None) -> tuple[dict, dict]:
    """-> (prediction possibly turned into an abstention, receipt). ``dispatch(body) -> response`` enforces the caller's budget.
    ``abstain_elements``: if given (e.g. ('entity', 'time')), Stage 2 runs only for a Stage-1 concern of those element types."""
    rc = {'verifier': 'answerability_two_stage', 'applied': False, 'stage1': None, 'stage2': None, 'decision': 'KEEP'}
    av = str(pred.get('answer_value') or '')
    if not av or av == 'is_blank':
        rc['decision'] = 'NOT_APPLICABLE'
        return pred, rc
    try:
        cand = (f"Question: {question}\nRequested unit: {unit}\nCandidate answer_value: {av}\nCandidate answer: {pred.get('answer')}\n"
                f"Candidate explanation: {pred.get('explanation')}\n")
        s1 = _json(dispatch(_body(m1_request, STAGE1_SYSTEM, cand + "\nQuoted evidence (cited sources):\n" + cited_packet(m1_request, pred) + "\n\nJSON:", 'low', 2048)))
        rc['stage1'] = s1
        if not s1 or str(s1.get('verdict', '')).upper() != 'CONCERN':
            return pred, rc
        if abstain_elements is not None and str(s1.get('element', '')).lower() not in abstain_elements:
            rc['decision'] = 'KEEP_ELEMENT_NOT_ELIGIBLE'          # narrow policy: only entity/time mismatches may lead to abstention
            return pred, rc
        s2 = _json(dispatch(_body(m1_request, STAGE2_SYSTEM, _context(m1_request) + "\n\n=== Candidate to check ===\n" + cand
                                  + f"First-check concern ({s1.get('element')}): {s1.get('reason')}\n\nJSON:", 'medium', 4096)))
        rc['stage2'] = s2
        if not s2 or str(s2.get('decision', '')).upper() != 'ABSTAIN' or not str(s2.get('missing_element') or '').strip():
            rc['decision'] = 'KEEP' if s2 else 'KEEP_STAGE2_UNPARSED'
            return pred, rc
        out = dict(pred)
        out.update(answer_value='is_blank', ref_id='is_blank', ref_url='is_blank', supporting_materials='is_blank',
                   answer='is_blank', explanation='Insufficient evidence: ' + str(s2.get('missing_element'))[:300])
        rc.update(decision='ABSTAIN', applied=True)
        return out, rc
    except Exception as ex:          # noqa: BLE001 - any failure keeps the original answer
        rc.update(decision='KEEP_ERROR', error=f'{type(ex).__name__}: {ex}')
        return pred, rc
