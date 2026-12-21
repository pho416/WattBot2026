"""Conditional Scope v2.1 policy (two gates, gold-blind).

Stage 1 is the unchanged candidate_v2 answer stage (Scope v2). A second answer stage with Scope v2.1 runs at most once, and only if
  Gate A: the question's answer_unit is not is_blank (a quantity or count is requested), AND
  Gate B: the stage-1 E5 trajectory did not reach a 3-vote quorum on its first three samples (needed >3 samples, or fell back).
The v2.1 result then replaces the stage-1 result; the stage-1 result is kept for fallback/diagnostics. No ids, gold, categories or correctness are used.
"""
from __future__ import annotations

NON_NUMERIC_UNITS = ('is_blank', '', 'none')


def routing(answer_unit, selection: dict) -> dict:
    gate_a = str(answer_unit if answer_unit is not None else 'is_blank').strip().lower() not in NON_NUMERIC_UNITS
    gate_b = str(selection.get('decision', '')).startswith('FALLBACK') or int(selection.get('stopped_at') or 0) > 3
    return {'gate_a_numeric_answer_unit': gate_a, 'gate_b_no_quorum_in_first_3': gate_b, 'eligible': gate_a and gate_b,
            'stage1_decision': selection.get('decision'), 'stage1_stopped_at': selection.get('stopped_at')}


def stage1_summary(out: dict) -> dict:
    return {'selected_index': out.get('selected_index'), 'selection': out.get('selection'), 'sample_count': len(out.get('samples') or []),
            'prediction': out.get('output'), 'layer2': out.get('layer2')}
