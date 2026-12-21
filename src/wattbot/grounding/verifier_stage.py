"""Answer-stage hook for the deterministic contrastive verifier (candidate_v2 only; no LLM calls, no new heuristics).

Position: after E5 selection, before the Layer 2 citation lock. ``apply_verifier`` never raises and never weakens the original:
KEEP / UNRESOLVED / any failed correction check returns the original raw response unchanged. A CORRECT decision is applied only
when the rewritten response passes every check below, including re-verification of the corrected response (must be KEEP).
"""
from __future__ import annotations

import json
import re

from wattbot.grounding.contrastive_verifier import NUM, _arith, _f, _fmt, _bind, _mentions, verify
from wattbot.grounding.citation_lock import build_packet

CHANGED_FIELDS = ('explanation', 'answer', 'answer_value', 'ref_id')


def _swap(text: str, old: str, new: str) -> str:
    return re.sub(rf'(?<![\d.,]){re.escape(old)}(?!\d|[.,]\d)', new, text)


def _refs(value) -> list:
    return [str(x) for x in value] if isinstance(value, list) else ([str(value)] if value else [])


def build_correction(request, raw, question, unit, res, *, parse_native_answer) -> tuple[str, list]:
    """Rewrite explanation / answer / answer_value / ref_id consistently with the verifier's replacement. Returns (raw, notes)."""
    resp = json.loads(raw)
    d, rep, new = res['diagnosis'], res['replacement_evidence'], res['new_answer_value']
    old_ans = str(resp.get('answer_value')).strip()
    old_operand = re.match(NUM, d['operand']).group(0)
    new_operand = rep['printed']
    out = dict(resp)
    for field in ('explanation', 'answer'):
        text = str(resp.get(field) or '')
        text = _swap(text, old_operand, new_operand)
        if old_ans != old_operand:
            text = _swap(text, old_ans, new)
        out[field] = text
    out['answer_value'] = new
    # citations: add the replacement source; drop the mismatched source only if no other explanation operand is printed there
    refs = _refs(resp.get('ref_id'))
    bsrc, rsrc = d['bound_span']['source_id'], rep['source_id']
    p = build_packet(request, raw, question, unit, parse_native_answer=parse_native_answer)
    needed = set()
    for m in _mentions(str(resp.get('explanation') or '')):
        if m['printed'] in (old_operand, old_ans):
            continue
        for s in _bind(p, m['raw'], m['value'], m['unit'], set(refs))[:1]:
            needed.add(s['source_id'])
    if bsrc != rsrc and bsrc not in needed:
        refs = [r for r in refs if r != bsrc]
    if rsrc not in refs:
        refs.append(rsrc)
    out['ref_id'] = refs
    return json.dumps(out, ensure_ascii=False, indent=2), [f'operand {old_operand}->{new_operand}', f'answer_value {old_ans}->{new}', f'ref_id {resp.get("ref_id")}->{refs}']


def _validate(request, original, corrected, question, unit, res, *, parse_native_answer, validate_and_ground_citations, visible, metadata_index):
    checks = {}
    o, c = json.loads(original), json.loads(corrected)
    checks['only_expected_fields_changed'] = all(o.get(k) == c.get(k) for k in set(o) | set(c) if k not in CHANGED_FIELDS)
    new = res['new_answer_value']
    checks['answer_value_in_answer_text'] = re.search(rf'(?<![\d.,]){re.escape(new)}(?!\d|[.,]\d)', str(c.get('answer'))) is not None
    checks['answer_value_in_explanation'] = re.search(rf'(?<![\d.,]){re.escape(new)}(?!\d|[.,]\d)', str(c.get('explanation'))) is not None
    d = res['diagnosis']; old_operand = re.match(NUM, d['operand']).group(0)
    checks['mismatched_operand_removed'] = re.search(rf'(?<![\d.,]){re.escape(old_operand)}(?!\d|[.,]\d)', str(c.get('explanation'))) is None
    ans_old = str(o.get('answer_value')).strip()
    try:
        scalar = _f(new)
        if ans_old != old_operand:       # calculated answer: arithmetic must reproduce the corrected value
            ar = _arith(str(c.get('explanation')), scalar)
            checks['arithmetic_reproduces'] = bool(ar) and _fmt(ar[1] / ar[2] if ar[0] == '/' else ar[1] - ar[2]) == new
    except ValueError:
        checks['arithmetic_reproduces'] = False
    try:
        parsed = parse_native_answer(corrected, question, unit, deterministic_v2=True)
        grounded, receipt = validate_and_ground_citations(parsed, visible_refs=visible, metadata_index=metadata_index)
        from wattbot.pipeline.builder import parse_ref_id_list
        gref = parse_ref_id_list(grounded.get('ref_id'))
        checks['grounding_and_serialization'] = not receipt.get('dropped_unknown') and not receipt.get('dropped_out_of_context') and bool(grounded) and res['replacement_evidence']['source_id'] in gref and str(grounded.get('answer_value')) == new
    except Exception as ex:                       # noqa: BLE001 - any failure preserves the original
        checks['grounding_and_serialization'] = False
        checks['grounding_error'] = f'{type(ex).__name__}: {ex}'
    try:
        checks['reverify_keep'] = verify(request, corrected, question, unit, parse_native_answer=parse_native_answer)['decision'] == 'KEEP'
    except Exception as ex:                       # noqa: BLE001
        checks['reverify_keep'] = False
        checks['reverify_error'] = f'{type(ex).__name__}: {ex}'
    return checks


def apply_verifier(request, raw, question, unit, *, parse_native_answer, validate_and_ground_citations, visible, metadata_index):
    """Return (raw_for_layer2, receipt). The receipt always carries the original; the corrected raw only if applied."""
    receipt = {'verifier': 'contrastive_deterministic', 'status': 'keep', 'applied': False, 'original_raw': raw}
    try:
        res = verify(request, raw, question, unit, parse_native_answer=parse_native_answer)
    except Exception as ex:                       # noqa: BLE001 - verifier failure never blocks the pipeline
        receipt.update(status='error', reason=f'{type(ex).__name__}: {ex}', decision='ERROR')
        return raw, receipt
    receipt.update(decision=res['decision'], reason=res.get('reason'))
    if res['decision'] != 'CORRECT':
        receipt['status'] = res['decision'].lower()
        if res.get('diagnosis'):
            receipt['diagnosis'] = res['diagnosis']
        return raw, receipt
    receipt.update(diagnosis=res['diagnosis'], replacement_evidence=res['replacement_evidence'], new_answer_value=res['new_answer_value'],
                   measurement_groups=res.get('measurement_groups'))
    try:
        corrected, notes = build_correction(request, raw, question, unit, res, parse_native_answer=parse_native_answer)
        checks = _validate(request, raw, corrected, question, unit, res, parse_native_answer=parse_native_answer,
                           validate_and_ground_citations=validate_and_ground_citations, visible=visible, metadata_index=metadata_index)
    except Exception as ex:                       # noqa: BLE001
        receipt.update(status='correction_failed', reason=f'{type(ex).__name__}: {ex}')
        return raw, receipt
    receipt.update(checks=checks, correction_notes=notes)
    if all(v is True for k, v in checks.items() if not k.endswith('_error')):
        receipt.update(status='corrected', applied=True, corrected_raw=corrected)
        return corrected, receipt
    receipt.update(status='correction_failed', reason='correction validation failed; original preserved', rejected_corrected_raw=corrected)
    return raw, receipt
