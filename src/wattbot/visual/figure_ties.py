"""Stage 12C mechanism V: scoped insertion of tied VERIFIED vector-figure records (opt-in).

Reuses src/wattbot/visual/vector_figures.py and src/wattbot/visual/figure_evidence.py unchanged
(collect_records, select_record, records). Measured block (Stage 10B.2, q565): two VERIFIED records
from different figures tie on question support; select_record abstains AMBIGUOUS_FIGURE_SCOPE and
render_record omits the caption that distinguishes their scopes, so no figure evidence reaches the
request.

Policy (fixed before running on any question):
* SELECTED by select_record -> insert that one record (existing behaviour).
* ABSTAIN with AMBIGUOUS_FIGURE_SCOPE -> the maximal candidates (support not a strict subset of
  another candidate's) are inserted together ONLY if there are <= MAX_TIED of them; each block
  carries its own figure label, caption, panel, axis title, unit, per-value uncertainty and the
  statement that values are measured from vector geometry and not printed in the source. No
  record is preferred and no value is asserted as the answer.
* Anything else (no candidate, > MAX_TIED, unit conflict, unverified) -> request unchanged.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json

from wattbot.visual import figure_evidence as fe
from wattbot.evidence import c2_requests as c2
from wattbot.contracts import ContractError

ARM = 'BD_C2_V'
MAX_TIED = 2
SUPPLEMENT_BYTES = 8_000


def render_scoped(record, title=None):
    block = fe.render_record(record, title)
    caption = ' '.join((record.caption or '').split())
    scope = (f"Figure scope: {caption}\n" if caption else "Figure scope: caption unavailable\n")
    first, rest = block.split('\n', 2)[0:2], block.split('\n', 2)[2]
    return '\n'.join(first) + '\n' + scope + rest


def _maximal(audit_candidates):
    sets = [set(c['support']) for c in audit_candidates]
    return [i for i, s in enumerate(sets) if not any(s < o for j, o in enumerate(sets) if j != i)]


def apply(body, question, answer_unit, node_ids, *, root, parsed, sources, task_contract=None):
    c2.validate_native_bd_body(body, task_contract=task_contract)
    prompt = body['messages'][1]['content']
    records, collection = fe.collect_records(prompt, node_ids, root=root, sources=sources)
    chosen, audit = fe.select_record(question, answer_unit, records)
    receipt = {'arm': ARM, 'verified_records': len(records), 'collection': collection, 'selection': audit,
               'provider_calls': 0}
    if chosen is not None:
        picks = [chosen]
        receipt['policy'] = 'SELECTED_SINGLE'
    elif audit.get('reason') == fe.AMBIGUOUS:
        # Reconstruct the candidate records in the audit order (select_record sorts deterministically).
        keyed = {(r.document_id, r.physical_page, r.figure_label, r.panel_title): r for r in records}
        cands = audit['candidates']
        idx = _maximal(cands)
        if len(idx) > MAX_TIED:
            receipt.update(policy='ABSTAIN_TOO_MANY_TIED', tied=len(idx))
            return body, dict(receipt, changed=False)
        picks = [keyed[(cands[i]['document_id'], cands[i]['page'], cands[i]['figure'], cands[i]['panel'])] for i in idx]
        receipt['policy'] = f'SCOPED_TIE_{len(picks)}'
    else:
        receipt['policy'] = 'NO_SUPPORTED_RECORD'
        return body, dict(receipt, changed=False)
    visible = set(c2.REF_ID.findall(prompt))
    blocks = []
    for r in picks:
        if r.status != 'VERIFIED' or r.document_id not in visible:
            raise ContractError('Figure record unverified or cites an absent document')
        if r.source_sha256 != sources[r.document_id]['source_sha256']:
            raise ContractError('Figure record source hash differs from the authenticated manifest')
        blocks.append(render_scoped(r, parsed[r.document_id].get('metadata', {}).get('title')))
    head, tail = prompt.split(c2.ANSWER_CONTRACT_MARKER, 1)
    result = deepcopy(body)
    result['messages'][1]['content'] = head + '\n\n' + ''.join(blocks) + c2.ANSWER_CONTRACT_MARKER + tail
    grow = c2.request_bytes(result) - c2.request_bytes(body)
    if grow > SUPPLEMENT_BYTES or c2.request_bytes(result) > c2.MAX_REQUEST_BYTES:
        receipt.update(policy=receipt['policy'] + '_OVER_BUDGET')
        return body, dict(receipt, changed=False)
    receipt.update(changed=True, growth_bytes=grow, inserted=[
        {'document_id': r.document_id, 'page': r.physical_page, 'figure': r.figure_label, 'panel': r.panel_title,
         'unit': r.unit, 'caption': r.caption, 'rows': len(r.rows), 'geometry_sha256': r.geometry_sha256}
        for r in picks], blocks_sha256=[hashlib.sha256(b.encode()).hexdigest() for b in blocks],
        baseline=c2.request_identity(body), final=c2.request_identity(result))
    return result, receipt
