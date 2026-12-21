"""Frozen CP post-retrieval assembly; offline only, no inference dispatch.

Input is the *pre-R-v2* frozen PRV/B5 request and its actual retrieval/visual
receipts. This module does not construct those inputs or claim fresh equivalence.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any, Mapping, Sequence

from wattbot.evidence.post_packer.prompt_placement import CUE, relocate_post_cue_evidence
from wattbot.evidence.post_packer.table_descent import _apply_rv2_over_base
from wattbot.common import digest

_REF = re.compile(r"\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]")
MAX_WIRE_BYTES = 256_000


def wire_bytes(request: Mapping[str, Any]) -> bytes:
    return json.dumps(request, ensure_ascii=False).encode('utf-8')


def assemble_cp(base_request: Mapping[str, Any], *, qid: str, question: str,
                answer_unit: str, visible_node_ids: Sequence[str],
                visual_record: Mapping[str, Any] | None,
                evidence_observer: Any | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply the existing R-v2 table+child settings followed by placement correction.

    The caller must supply the actual node IDs and visual receipt. A missing
    visual receipt is permitted only when the upstream visual stage explicitly
    records that no V1 evidence was produced (pass an empty mapping).
    """
    if visual_record is None:
        raise ValueError('Explicit visual-stage receipt required; use {} only for a verified no-evidence result')
    if not qid or not question or not isinstance(visible_node_ids, (list, tuple)):
        raise ValueError('Question and actual visible-node receipt required')
    base = copy.deepcopy(dict(base_request))
    messages = base.get('messages')
    if not isinstance(messages, list) or len(messages) < 2 or not isinstance(messages[1].get('content'), str):
        raise ValueError('Expected native CP message structure')
    before = messages[1]['content']
    if before.count(CUE) != 1:
        raise ValueError('Expected exactly one native answer cue')
    if len(wire_bytes(base)) > MAX_WIRE_BYTES:
        raise ValueError('Base request exceeds frozen wire limit; refusing evidence eviction')
    intermediate, recovery = _apply_rv2_over_base(
        base, qid=qid, question=question, answer_unit=answer_unit,
        visible_node_ids=list(visible_node_ids), v1_rec=dict(visual_record),
        enable_tbl=True, enable_chd=True)
    imsg = intermediate['messages'][1]['content']
    if not imsg.startswith(before):
        raise ValueError('Recovery did not preserve original evidence')
    for node in recovery.get('selected_node_ids', []):
        if f': {node}, p.' not in imsg[len(before):]:
            raise ValueError('Selected recovery was not packed; refusing silent evidence loss')
    if visual_record.get('v1_evidence') and f"V1 Comparative Visual Extraction ({visual_record['figure_id']}):" not in imsg[len(before):]:
        raise ValueError('Visual evidence was not packed; refusing silent evidence loss')
    final = relocate_post_cue_evidence(intermediate)
    data = wire_bytes(final)
    if len(data) > MAX_WIRE_BYTES:
        raise ValueError('CP request exceeds frozen wire limit; refusing evidence eviction')
    after = final['messages'][1]['content']
    if set(_REF.findall(before)) - set(_REF.findall(after)):
        raise ValueError('Original source identifiers were lost')
    if not _REF.findall(after):
        raise ValueError('No visible evidence-source receipt; cannot validate citations')
    receipt = {'question_id': qid, 'base_sha256': digest(base),
               'recovery_sha256': digest(intermediate), 'request_sha256': digest(final),
               'wire_sha256': hashlib.sha256(data).hexdigest(), 'wire_bytes': len(data),
               'visible_ref_ids': sorted(set(_REF.findall(after))), 'recovery': recovery,
               'visual_present': bool(visual_record.get('v1_evidence'))}
    if evidence_observer is not None and evidence_observer.observe_final_evidence:
        try:
            evidence_observer.observe_stage_receipt('cp_recovery', recovery)
            evidence_observer.observe_stage_receipt('cp_visual', visual_record)
            receipt['final_evidence_observer'] = evidence_observer.final_evidence_manifest(final)
        except Exception as exc:
            receipt['final_evidence_observer'] = {'status': 'observer_failed', 'error': repr(exc)}
    return final, receipt


def validate_resume(record: Mapping[str, Any], rebuilt_request: Mapping[str, Any]) -> None:
    """Fail closed unless a completed record is bound to the rebuilt full body."""
    if record.get('request_sha256') != digest(rebuilt_request) or record.get('status') != 'completed':
        raise ValueError('Checkpoint identity or completion status mismatch')


def validate_export_rows(expected_ids: Sequence[str], records: Sequence[Mapping[str, Any]]) -> None:
    """Reject missing, duplicate, incomplete and ungrounded predictions before export."""
    if len(set(expected_ids)) != len(expected_ids):
        raise ValueError('Duplicate expected IDs')
    ids = [r.get('question_id') for r in records]
    if len(ids) != len(set(ids)) or set(ids) != set(expected_ids):
        raise ValueError('Missing, unexpected or duplicate prediction IDs')
    for r in records:
        refs = r.get('visible_ref_ids')
        pred = r.get('prediction')
        if r.get('status') != 'completed' or not isinstance(pred, dict) or not isinstance(refs, list) or not refs:
            raise ValueError('Incomplete prediction or missing visible-source receipt')
        if not isinstance(pred.get('answer_value'), str) or not pred['answer_value'].strip():
            raise ValueError('Missing answer value cannot be exported as an abstention')
        cited = pred.get('ref_id')
        if isinstance(cited, str):
            cited = [x.strip() for x in cited.split(',') if x.strip() and x.strip() != 'is_blank']
        if not isinstance(cited, list) or set(cited) - set(refs):
            raise ValueError('Prediction cites unobserved source')
