"""Answer-slot boundary verifier (opt-in challenger, post-E5, one LLM call only when a deterministic gate fires).

Gate (gold-blind, deterministic): categorical answer (answer_unit is_blank, not 'True or False') whose answer_value begins or ends with a
run of words that also occur in the question. Option B is that same answer with the edge run (and dangling stop-words) removed; it is
always a contiguous substring of the original. An LLM picks A (keep) or B by a contrastive rule; B is applied only if every check passes:
B is a non-empty contiguous substring of A, B is not a bare stop-word, only answer_value (and the answer text when it contains A) changes.
Any error, malformed output, or choice A returns the original unchanged. Never adds words, never changes citations.
"""
from __future__ import annotations

import copy
import json
import re

_TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
_STOPW = {'of', 'the', 'a', 'an', 'and', 'in', 'for', 'to', 'its', 'their', 'on', 'with', 'by', 'at', 'or', 'is', 'are', 'was', 'were'}
MODEL = 'deepseek/deepseek-v4.1-flash-1017'
SYSTEM = ("You check the boundary of a short answer. Decide which version of the answer fills exactly the slot the question asks for. "
          "Choose B only if (1) the words B leaves out merely restate content the question already supplies, and (2) B alone is a complete, "
          "correct answer to the question. Choose A if the words B leaves out belong to the name, term or identity of the answer (a distinct "
          "entity, a multi-word term, or a qualifier that changes the meaning), even when the question also uses those words. "
          "When unsure, choose A. Reply with JSON only: {\"choice\": \"A\" or \"B\", \"reason\": \"one sentence\"}.")


def applies(question: str, answer_unit) -> bool:
    unit = str(answer_unit if answer_unit is not None else 'is_blank').strip().lower()
    return unit in ('is_blank', '', 'none') and not re.match(r'^\s*true\s+or\s+false\b', question or '', re.I)


def edge_trim(question: str, answer: str):
    """Answer with edge words that occur in the question (and dangling stop-words) removed, or None if no such trim applies."""
    if not isinstance(answer, str) or not answer.strip() or answer.strip().lower() == 'is_blank':
        return None
    qkeys = {t.lower()[:5] for t in _TOK.findall(question)}
    toks = list(_TOK.finditer(answer))
    if not toks:
        return None
    inq = [t.group(0).lower()[:5] in qkeys and t.group(0).lower() not in _STOPW for t in toks]
    if all(inq) or not any(inq):
        return None
    i, j = 0, len(toks)
    while i < j and inq[i]:
        i += 1
    while j > i and inq[j - 1]:
        j -= 1
    if (i, j) == (0, len(toks)):
        return None                                   # the question words are only in the middle: not an edge case
    while i < j and toks[i].group(0).lower() in _STOPW:
        i += 1
    while j > i and toks[j - 1].group(0).lower() in _STOPW:
        j -= 1
    if i >= j:
        return None
    return answer[toks[i].start():toks[j - 1].end()]


def build_request(m1_request: dict, question: str, answer_value: str, trimmed: str, answer_sentence: str, explanation: str) -> dict:
    body = copy.deepcopy(m1_request)
    body.update(temperature=0, reasoning={'effort': 'medium'}, max_tokens=2048)
    user = (f"Question: {question}\n\nThe model's answer sentence: {answer_sentence}\nThe model's support: {explanation}\n\n"
            f"Option A (as extracted): {answer_value}\nOption B (words repeating the question's wording removed from the edge): {trimmed}\n\nJSON:")
    body['messages'] = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]
    return body


def apply_slot_verifier(m1_request, raw, question, unit, *, dispatch):
    """Return (raw, receipt). ``dispatch(body) -> response`` must enforce the caller's budget."""
    receipt = {'verifier': 'answer_slot_boundary', 'status': 'not_applicable', 'applied': False}
    try:
        if not applies(question, unit):
            return raw, receipt
        resp = json.loads(raw)
        av = str(resp.get('answer_value') or '')
        trimmed = edge_trim(question, av)
        if trimmed is None or trimmed == av:
            return raw, receipt
        body = build_request(m1_request, question, av, trimmed, str(resp.get('answer') or ''), str(resp.get('explanation') or ''))
        response = dispatch(body)
        ch = (response.get('choices') or [{}])[0]
        content = (ch.get('message') or {}).get('content') or ''
        receipt.update(status='asked', option_a=av, option_b=trimmed, response=content)
        if ch.get('finish_reason') != 'stop':
            receipt['status'] = 'non_stop_keep'
            return raw, receipt
        m = re.search(r'\{.*\}', content, re.S)
        choice = str(json.loads(m.group(0)).get('choice', '')).strip().upper() if m else ''
        receipt['choice'] = choice
        if choice != 'B':
            receipt['status'] = 'keep'
            return raw, receipt
        if not trimmed.strip() or trimmed.lower() in _STOPW or trimmed not in av:
            receipt['status'] = 'check_failed_keep'
            return raw, receipt
        out = dict(resp)
        out['answer_value'] = trimmed
        receipt.update(status='trimmed', applied=True)
        return json.dumps(out, ensure_ascii=False, indent=2), receipt
    except Exception as ex:                           # noqa: BLE001 - never blocks the pipeline
        receipt.update(status='error', reason=f'{type(ex).__name__}: {ex}')
        return raw, receipt
