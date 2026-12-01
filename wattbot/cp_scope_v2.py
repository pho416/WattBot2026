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
    if 'Scope and citation discipline:' in out['messages'][0]['content']:
        return out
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
