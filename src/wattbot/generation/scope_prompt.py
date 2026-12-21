"""Opt-in M1-Scope v2; caller supplies the unchanged baseline request."""
from copy import deepcopy

SCOPE_V2_INSTRUCTIONS = '''Scope and citation discipline:
- Match the requested entity/population, metric and statistical role (e.g., mean vs. range bound), inclusion/exclusion boundaries, and timeframe. If an early candidate states an explicit exclusion or scope mismatch, scan remaining passages and tables before committing.
- Prefer a directly reported figure that matches the requested metric and unit rather than recomputing an unstated decimal from auxiliary inputs; compute only when derivation or unit conversion is required.
- Differently scoped measurements are not contradictions, and an unstated detail in an otherwise direct passage is not a conflict. Abstain ("is_blank") only when essential support is missing.
- Cite visible sources that supply used claims, operands, or original measurements reused in the derivation; exclude sources that only share a topic or number under an incompatible scope. Preserve the exact existing JSON contract without adding fields.'''

def make_scope_v2_request(request, *, enabled=False):
    if not enabled:
        return request
    if not isinstance(request, dict) or not isinstance(request.get('messages'), list) or len(request['messages']) < 2:
        raise ValueError('invalid request')
    if request['messages'][0].get('role') != 'system' or not isinstance(request['messages'][0].get('content'), str):
        raise ValueError('missing system instruction')
    out = deepcopy(request)
    if 'Scope and citation discipline:' in out['messages'][0]['content'] or 'Evidence-grounded answering:' in out['messages'][0]['content']:
        return out      # already carries a scope block (v2 / v2.1 / v3): never stack another layer
    out['messages'][0]['content'] += '\n\n' + SCOPE_V2_INSTRUCTIONS
    return out


# Scope v2.1 (opt-in challenger): Scope v2 unchanged + one concise evidence-binding addendum.
SCOPE_V21_ADDENDUM = (
    "Evidence binding:\n"
    "- Answer with the statistic the question asks for. If it asks for an endpoint of a reported range, give the endpoint as printed, "
    "not a mean or a more precise figure of a different statistic.\n"
    "- When spans disagree on a value, compare entity, measurement scope, units, qualifiers, reference basis and requested statistic, and bind the "
    "operand that is compatible with the question. Do not silently swap an upper bound, range or differently scoped value for a requested point "
    "estimate, or the reverse.\n"
    "- Operands may also be derived from explicitly stated quantities (for example a total divided by a count). Check that numerator, denominator "
    "and reference basis come from compatible evidence before combining sources."
)


def make_scope_v21_request(request, *, enabled=False):
    """Scope v2 text followed by the v2.1 addendum (idempotent). The v2 prompt itself is untouched."""
    if not enabled:
        return request
    out = make_scope_v2_request(request, enabled=True)
    if 'Evidence binding:' not in out['messages'][0]['content']:
        out['messages'][0]['content'] += '\n\n' + SCOPE_V21_ADDENDUM
    return out


# Scope v3 (opt-in challenger): ONE unified block that replaces the entire v2/v2.1 instruction text.
SCOPE_V3_INSTRUCTIONS = """Evidence-grounded answering:

- Identify the exact answer requirement, including answer type, entity, metric, statistical role, measurement scope, reference basis, units, timeframe and relevant qualifiers.

- Select evidence by compatibility with these requirements. Explicit scope mismatches disqualify a candidate when compatible evidence is available. Do not merely acknowledge a mismatch and then use that value anyway. Prefer compatibility over precision, directness or passage order.

- For direct extraction, preserve the supported term or reported value and the requested answer format. Avoid unnecessary decomposition or calculation. When a reported range endpoint is requested, preserve the printed endpoint rather than substituting a different statistic.

- For calculations, establish each operand's meaning and reference basis before combining quantities. Prefer directly reported values only when they match the required scope. Consider deriving missing operands when sufficient compatible supporting quantities are available.

- Distinguish point estimates, bounds, ranges and means. Do not substitute one statistical role for another. Explicitly excluded populations or components must not be treated as representing the full population or system.

- Before finalizing, verify that the answer satisfies the question and that every material claim and operand is supported by compatible evidence.

- Cite visible sources supplying the claims, operands or original measurements actually used. Exclude merely topical or incompatible sources.

- Differently scoped measurements are not contradictions. Abstain ("is_blank") only when essential support is missing. Preserve the exact existing JSON contract."""


def make_scope_v3_request(request, *, enabled=False):
    """Replace any Scope v2 / v2.1 block with the unified v3 block (never appended on top). Baseline prompt text before the block is untouched."""
    if not enabled:
        return request
    if not isinstance(request, dict) or not isinstance(request.get('messages'), list) or len(request['messages']) < 2:
        raise ValueError('invalid request')
    if request['messages'][0].get('role') != 'system' or not isinstance(request['messages'][0].get('content'), str):
        raise ValueError('missing system instruction')
    out = deepcopy(request)
    content = out['messages'][0]['content']
    if 'Evidence-grounded answering:' in content:
        return out
    marker = '\n\nScope and citation discipline:'
    if marker in content:
        content = content[:content.index(marker)]       # drops the v2 block and any v2.1 addendum that follows it
    out['messages'][0]['content'] = content + '\n\n' + SCOPE_V3_INSTRUCTIONS
    return out


# Answer-term instruction (opt-in challenger): appended AFTER the Scope v2 block, only for non-numeric, non-Boolean questions.
ANSWER_TERM_INSTRUCTIONS = (
    "Answer-term fidelity:\n"
    "- For direct term or entity extraction, return the complete source-supported name or phrase that fills the requested answer slot, "
    "rather than restating the surrounding claim.\n"
    "- Omit redundant contextual wording only when doing so preserves the identity and meaning of the answer. Retain essential qualifiers "
    "and multiword terms. Do not shorten an answer merely because its words also appear in the question."
)


def answer_term_applies(question: str, answer_unit) -> bool:
    """Gold-blind gate: no measurement unit requested (answer_unit is_blank) and not a 'True or False' question."""
    import re
    unit = str(answer_unit if answer_unit is not None else 'is_blank').strip().lower()
    return unit in ('is_blank', '', 'none') and not re.match(r'^\s*true\s+or\s+false\b', question or '', re.I)


def make_answer_term_request(request, question, answer_unit, *, enabled=False):
    """Scope v2 block (idempotent) followed by the answer-term block (idempotent). Request unchanged when disabled or the gate is closed."""
    if not enabled or not answer_term_applies(question, answer_unit):
        return request
    out = make_scope_v2_request(request, enabled=True)
    if 'Answer-term fidelity:' not in out['messages'][0]['content']:
        out['messages'][0]['content'] += '\n\n' + ANSWER_TERM_INSTRUCTIONS
    return out
