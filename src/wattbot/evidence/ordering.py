"""Feature-gated, provenance-preserving evidence ordering experiment.

Only whole source packets are reordered. Packets are never merged, shortened,
rewritten, dropped, or assigned new source IDs. Production callers must opt in.
"""
from __future__ import annotations

import re
import json

from wattbot.contracts import ContractError, EvidencePacket, Question

_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", re.I)
_LOW_INFORMATION = frozenset("""
    a an the and or but if then else when where why how what which who whom whose
    is are was were be been being do does did have has had can could will would
    should may might must of in on at to for from by with as into about across
    after before during between through than this that these those it its
    study paper report article according analyzed analysis result results
    total number amount value values reported describe described state states
""".split())
_QUESTION_OPENERS = frozenset("""
    a an the in on at to for from during under over how what which who whom
    whose when where why is are was were do does did can could has have will
""".split())
_PREPOSITION_OPENERS = frozenset("in on at to for from during under over within between across through after before".split())
_PREPOSITION_FOLLOWERS = frozenset("a an the this that these those each both one some any our their its".split())


def _terms(text: str) -> frozenset[str]:
    return frozenset(token.casefold() for token in _WORD.findall(text)
                     if len(token) > 1 and token.casefold() not in _LOW_INFORMATION)


def _packet_score(question: Question, packet: EvidencePacket) -> tuple[int, int, float]:
    query = _terms(question.question)
    query |= _terms(question.answer_unit)
    if not query:
        return (0, 0, 0.0)
    matched = query & _terms(" ".join((packet.caption, packet.text)))
    unit_terms = _terms(question.answer_unit)
    unit_match = int(bool(unit_terms) and unit_terms <= _terms(" ".join((packet.caption, packet.text))))
    return (unit_match, len(matched), len(matched) / len(query))


def _remove_question_opener_entity(prompt: str, question: Question):
    """Drop a sentence-initial function word mislabeled as a named entity.

    Applies only to the optional JSON source-prompt representation. It does not
    remove evidence text or alter source packet IDs.
    """
    try:
        payload = json.loads(prompt)
    except (TypeError, json.JSONDecodeError):
        return prompt, False
    question_words = [word.casefold() for word in _WORD.findall(question.question)]
    if not question_words:
        return prompt, False
    first = question_words[0]
    if first in _PREPOSITION_OPENERS and (len(question_words) < 2 or
            question_words[1] not in _PREPOSITION_FOLLOWERS and not question_words[1].isdigit()):
        return prompt, False
    changed = False
    for key in ("question_evidence_requirements", "question_contract"):
        requirements = payload.get(key)
        entities = requirements.get("entities") if isinstance(requirements, dict) else None
        if not isinstance(entities, list):
            continue
        kept = [entity for entity in entities if not (
            isinstance(entity, str) and entity.strip().casefold() == first and first in _QUESTION_OPENERS)]
        if kept != entities:
            requirements["entities"] = kept
            changed = True
    if not changed:
        return prompt, False
    return json.dumps(payload, ensure_ascii=False), True


def order_evidence(question: Question, packets: list[EvidencePacket], *, enabled: bool = False):
    """Move the most question-relevant document groups first, preserving packets.

    A document group is a prompt-ordering convenience, not a verified evidence
    join. Its score is the best individual packet score, so text in separate
    passages is never combined to manufacture relevance or proof.
    """
    original = list(packets)
    if not enabled or len(original) < 2:
        return original, {"enabled": bool(enabled), "changed": False,
                          "packet_ids": [p.id for p in original],
                          "reason": "disabled" if not enabled else "fewer_than_two_packets"}

    groups: dict[str, list[tuple[int, EvidencePacket]]] = {}
    for index, packet in enumerate(original):
        groups.setdefault(packet.doc_id, []).append((index, packet))
    scored = []
    for doc_id, members in groups.items():
        best = max(_packet_score(question, packet) for _, packet in members)
        first_position = members[0][0]
        scored.append((doc_id, best, first_position, members))
    scored.sort(key=lambda item: (tuple(-part for part in item[1]), item[2], item[0]))
    ordered = [packet for _, _, _, members in scored for _, packet in members]
    trace = {"enabled": True, "changed": [p.id for p in ordered] != [p.id for p in original],
             "packet_ids": [p.id for p in ordered],
             "groups": [{"doc_id": doc_id, "best_packet_score": list(score),
                         "packet_ids": [p.id for _, p in members]}
                        for doc_id, score, _, members in scored],
             "mechanism": "stable whole-document groups ranked by best single-packet lexical overlap; no evidence joins"}
    return ordered, trace


def build_prompt(question: Question, packets: list[EvidencePacket], prompt_builder, *,
                 enabled: bool = False, request_check=None):
    """Build an optional reordered prompt, falling back if it fails request limits."""
    original = list(packets)
    if not enabled:
        return prompt_builder(question, original), {
            "enabled": False, "changed": False, "packet_ids": [p.id for p in original],
            "reason": "disabled"}
    ordered, trace = order_evidence(question, original, enabled=True)
    candidate = prompt_builder(question, ordered)
    candidate, planner_entity_cleanup = _remove_question_opener_entity(candidate, question)
    trace["removed_false_question_opener_entity"] = planner_entity_cleanup
    if request_check is None:
        return candidate, trace
    try:
        request_check(candidate)
    except ContractError:
        baseline = prompt_builder(question, original)
        request_check(baseline)
        return baseline, trace | {"changed": False, "reason": "budget_fallback",
                                  "packet_ids": [p.id for p in original],
                                  "removed_false_question_opener_entity": False}
    return candidate, trace


def ordered_prompt(question: Question, packets: list[EvidencePacket], prompt_builder, *,
                   enabled: bool = False, issues=(), diagnostics=None):
    """Render an optional ordered proof prompt without changing its evidence set."""
    prompt, trace = build_prompt(
        question, packets,
        lambda q, ordered: prompt_builder(q, ordered, issues),
        enabled=enabled)
    if enabled and diagnostics is not None:
        diagnostics.record("evidence_ordering", **trace)
    return prompt
