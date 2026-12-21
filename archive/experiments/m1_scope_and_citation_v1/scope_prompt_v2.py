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
