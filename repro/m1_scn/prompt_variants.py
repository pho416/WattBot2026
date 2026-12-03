"""Independent opt-in M1 instructions; preserve the full native CP request."""
from __future__ import annotations
import copy
from typing import Any, Mapping

MARKER = '\n\nAdditional info (JSON):'
CUE = 'JSON Answer:'
INSTRUCTIONS = {
    'M1_S': (
        'When multiple sources or numerical values appear relevant, distinguish differences in entity, metric, measurement scope, population, time period, methodology, and experimental conditions.\n\n'
        'If materially different combinations of evidence could answer the question, compare the complete interpretations supported by those combinations before selecting the final answer.\n\n'
        'Prioritize the interpretation that best satisfies the explicit requirements of the original question and is supported by the source evidence. Among otherwise comparable interpretations, prefer the one requiring fewer unsupported assumptions.\n\n'
        'Do not silently introduce measurement restrictions, mix incompatible operands, or assume that similar numerical values describe the same quantity.\n\n'
        'The existence of competing interpretations alone does not imply insufficient evidence. Apply the existing answerability and abstention rules to the interpretation best supported by the question and evidence.\n\n'
        'Use the normal native reasoning process when no meaningful ambiguity exists.'
    ),
    'M1_C': (
        'Select references based on the evidence that directly supports the final answer.\n\n'
        'For numerical or multi-document answers, include the sources supporting each necessary operand, relationship, or factual claim.\n\n'
        'Prefer direct original evidence when it is present, relevant, and actually supports the selected interpretation.\n\n'
        'Do not include references based on topical relevance alone. Retain independently useful corroborating evidence and sources supporting distinct parts of the answer.\n\n'
        'Never cite a source absent from the supplied evidence, and do not replace a supporting secondary source with an uninspected primary source.\n\n'
        'Preserve the existing native answer and citation format.'
    ),
    'M1_N': (
        'Match the numerical value to the statistical quantity actually requested, distinguishing range endpoints, means, medians, extrema, and other reported statistics.\n\n'
        'Distinguish reported values from independently derived values, and rounded or approximate values from more precise source-reported values, whether presented in prose or tables.\n\n'
        'Follow any precision explicitly requested by the question. Otherwise, preserve the precision of the source value that most directly represents the requested quantity.\n\n'
        'Do not introduce unsupported precision, unnecessary rounding, or substitute a different statistical quantity merely because its numerical value is similar.\n\n'
        'Do not impose a universal preference for tables, prose, or higher numerical precision.'
    ),
}

def instruction_block(arm: str) -> str:
    return '\n\n' + INSTRUCTIONS[arm]

def apply_variant(body: Mapping[str, Any], arm: str) -> dict[str, Any]:
    result = copy.deepcopy(dict(body))
    if arm == 'A':
        return result
    if arm not in INSTRUCTIONS:
        raise ValueError('Unknown independent arm')
    msg = result['messages'][1]['content']
    if any(instruction_block(other) in msg for other in INSTRUCTIONS):
        raise ValueError('Combined or repeated variants are not allowed')
    if msg.count(MARKER) != 1 or msg.count(CUE) != 1 or not msg.rstrip().endswith(CUE):
        raise ValueError('Unrecognized native CP request; refusing to alter evidence or schema')
    result['messages'][1]['content'] = msg.replace(MARKER, instruction_block(arm) + MARKER, 1)
    return result
