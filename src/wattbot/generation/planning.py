"""Question-only planning; no IDs, labels, or history participate in decisions."""
from __future__ import annotations

import re
from wattbot.contracts import Question, QuestionPlan, Slot


def analyze(q: Question) -> QuestionPlan:
    text = q.question.strip()
    unit = q.answer_unit.strip()
    low = text.lower()
    boolean = bool(re.search(r"\btrue or false\b", low) or
                   re.match(r"^(is|are|was|were|does|do|did|can|has|have|will)\b", low))
    kind = "boolean" if boolean else "categorical" if unit.lower() in {"is_blank","none","n/a"} else "scalar"
    if re.search(r"\b(each|respectively|both values|two values|pair)\b", low) and not boolean:
        kind = "pair"
    if re.search(r"\b(range|interval|lower and upper)\b", low) and not boolean:
        kind = "range"
    relationship = "comparison" if re.search(r"\b(compare|comparison|whereas|versus|vs\.?|while|than)\b",low) else "direct"
    if re.search(r"\b(ratio|divided|percentage|difference|sum|total of)\b", low):
        relationship = "calculation"
    # Clause reservations are independent; shared task terms remain in each query.
    clauses = re.split(r"\b(?:whereas|versus|vs\.?|while)\b|;", text, flags=re.I)
    if len(clauses) == 1 and (relationship != "direct" or kind == "pair"):
        clauses = re.split(r"\b(?:and|to)\b", text, maxsplit=1, flags=re.I)
    clauses = [c.strip(" ,?.") for c in clauses if len(c.strip()) >= 8][:3]
    if len(clauses) < 2:
        clauses = [text]
    slots = tuple(Slot(f"s{i}", c) for i,c in enumerate(clauses))
    entities = tuple(dict.fromkeys(re.findall(r"\b[A-Z][\w-]+(?:\s+(?:et al\.?|[A-Z][\w-]+)){0,2}", text)))
    scope = list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", text)))
    # Explicit qualifiers become anchored checks. Unknown/missing scope is visible,
    # not a regex-driven scientific refusal; the model must supply source bindings.
    scope += re.findall(r"\b(?:per[- ](?:training|inference|query|year)|AI[- ]dedicated|"
                        r"global average|site water|source water|projected|measured)\b", text, re.I)
    return QuestionPlan(text, unit, kind, slots, entities, tuple(dict.fromkeys(scope)), relationship)
