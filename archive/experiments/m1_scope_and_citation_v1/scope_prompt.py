"""General opt-in scope instructions; no retrieval, parser, or policy modifications."""
from copy import deepcopy

SCOPE_INSTRUCTIONS = """Before selecting a measurement, identify the requested entity, property, statistical role, unit, timeframe, population, boundaries and material qualifiers where stated; distinguish explicit requirements, reasonable inferences and unspecified dimensions, and revise an initial interpretation if later evidence warrants it. Check candidate measurements for compatible scope: treat insufficient information as unknown, not automatically a match or conflict. If a candidate has an incompatible qualifier, reconsider relevant remaining passages and tables rather than stopping at a topical number.

For arithmetic, bind each required operand to its property, entity, unit, scope and supporting source, and check that the operands can be combined for the requested calculation. An auxiliary operand or conversion factor may describe a different property from the final answer. Preserve requested precision; do not invent a rounding rule. Distinct entities, component types, populations, boundaries, metrics, statistical roles or timeframes are not direct contradictions solely because values differ. Do not invent missing constraints, force an unsupported interpretation, or abstain solely because differently scoped sources differ; abstain when essential support remains unavailable.

Cite visible sources that support actual claims, necessary operands or conversions, checking scope and attribution. Do not cite a source merely because it is topical, repeats a value or is mentioned by another source; retain necessary multi-source support and only attribute an original source when its contribution is supported in the provided context. Follow the existing JSON, unit, range and abstention contract without adding fields."""

def make_scope_request(request, *, enabled=False):
    if not enabled:
        return request
    if not isinstance(request, dict) or not isinstance(request.get('messages'), list) or len(request['messages']) < 2:
        raise ValueError('invalid request')
    if request['messages'][0].get('role') != 'system' or not isinstance(request['messages'][0].get('content'), str):
        raise ValueError('missing system instruction')
    out=deepcopy(request)
    out['messages'][0]['content'] += '\n\n' + SCOPE_INSTRUCTIONS
    return out
