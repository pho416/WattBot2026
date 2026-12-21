"""Experiment-scoped fix for the Stage 8F visual-subrow request-build failure (q389).

``repro/stage8f/native_multiarm_runner._partial_table_candidates`` passes each single
visual-subrow dict returned by ``verified_table_visual_subrows`` to
``render_verified_visual_subrow_group``, which requires the complete detector-row
group (a list), so any question whose nearby table only has visual subrows fails
to build (AttributeError at structure_aware.py:340).

The shared runner source is hash-pinned by historical Stage 8F/9/10A/Option C
fidelity receipts, so it is NOT edited. This module carries an otherwise identical
copy of the function that groups subrows by detector row before rendering (the
grouping already used by ``src/wattbot/native/ablation.py`` and
``archive/repro/table_fidelity/run_audit.py``), and ``install()`` binds it for this
experiment only. Nothing is question-specific; when no visual subrows exist the
output is identical to the original function.
"""
from __future__ import annotations

from types import SimpleNamespace

from wattbot.common import file_hash
from wattbot.contracts import ContractError

PINNED_RUNNER_SHA256 = "6d3ae4e96f9b9ad960670cd07b63a003222eaa23e3d1d77ee5b72665aff72f38"  # multiarm.py after the 2026-12-21 move (imports only); was 022cda2c… at repro/stage8f/native_multiarm_runner.py


def partial_table_candidates(question, dense_docs, dense_pages, parsed_docs, corpus,
                             titles, s8dq, s8f, root):
    tables_by_doc = {}
    from wattbot.retrieval.source_spans import table_records
    for doc_id in sorted(dense_docs):
        document = parsed_docs.get(doc_id); pdf = root / 'data/papers' / f'{doc_id}.pdf'
        if document is None or not pdf.is_file():
            continue
        expected = corpus.documents.get(doc_id, {}).get('source_sha256')
        actual = file_hash(pdf)
        if not expected or actual != expected:
            raise ContractError(f'PDF/source identity mismatch for table retrieval: {doc_id}')
        pages = dense_pages.get(doc_id, set())
        nearby = {p for page in pages for p in range(max(1, page - 2), page + 3)}
        records = table_records(document, pdf, physical_pages=nearby)
        for record in records:
            if record.get('source_sha256') != expected or record.get('actual_pdf_sha256') != actual:
                raise ContractError(f'Table record source identity mismatch: {record.get("table_id")}')
        tables_by_doc[doc_id] = records
    raw_candidates, raw_audit = s8dq.relevant_tables(question, tables_by_doc, titles, cap=2)
    source_ids = []
    for item in raw_candidates:
        meta = item.metadata or {}
        source_ids.extend(meta.get('source_table_ids') or [item.node_id])
    records_by_id = {r['table_id']: r for records in tables_by_doc.values() for r in records}
    structured = []; structural_audit = []
    for table_id in dict.fromkeys(source_ids):
        record = records_by_id.get(table_id)
        if record is None:
            raise ContractError(f'Candidate table does not resolve exactly: {table_id}')
        status = s8f.table_structure_status(record)
        row_relations = s8f.verified_table_row_relations(record)
        visual = s8f.verified_table_visual_subrows(record) if not row_relations else []
        emitted = []
        for relation in row_relations:
            rid = f'{table_id}:row:r{relation["row"]}'
            text = s8f.render_verified_table_row_relation(relation)
            emitted.append(SimpleNamespace(node_id=rid, document_title=titles.get(record['document_id'], record['document_id']),
                text=text, metadata={'document_id': record['document_id'], 'page': record['physical_page'],
                'source_sha256': record['source_sha256'], 'source_span_id': rid, 'source_table_id': table_id,
                'source_cell_boxes': [box for cell in relation['cells'] for box in
                    (cell.get('header_bbox'), cell.get('value_bbox_line', cell.get('value_bbox'))) if box is not None],
                'attachment_type': 'verified_table_row_relation', 'structure_status': 'VERIFIED_PARTIAL_ROW',
                'table_status': status, 'source_origin': 'authenticated table cell relation'}, rank=0, score=0.0))
        # FIX: one atomic group per detector row (was: one call per single subrow dict).
        visual_groups = {}
        for relation in visual:
            visual_groups.setdefault(relation['detector_row'], []).append(relation)
        for detector_row, members in visual_groups.items():
            rid = f'{table_id}:subrowgroup:r{detector_row}'
            emitted.append(SimpleNamespace(node_id=rid, document_title=titles.get(record['document_id'], record['document_id']),
                text=s8f.render_verified_visual_subrow_group(members), metadata={'document_id': record['document_id'],
                'page': record['physical_page'], 'source_sha256': record['source_sha256'], 'source_span_id': rid,
                'source_table_id': table_id,
                'source_cell_boxes': [box for member in members for cell in member['cells']
                    for box in (cell.get('header_bbox'), cell.get('value_line_bbox')) if box is not None],
                'attachment_type': 'verified_table_visual_subrow',
                'structure_status': 'VERIFIED_VISUAL_SUBROW_GROUP', 'table_status': status,
                'source_origin': 'authenticated table cell relation'}, rank=0, score=0.0))
        structured.extend(emitted)
        structural_audit.append({'table_id': table_id, 'document_id': record['document_id'],
            'physical_page': record['physical_page'], 'table_status': status,
            'verified_partial_rows': len(row_relations), 'verified_visual_groups': len(visual_groups),
            'source_sha256': record['source_sha256'], 'candidate_reason': next((x for x in raw_audit
                if table_id in x.get('table_ids', [])), None)})
    return raw_candidates, structured, {'raw_table_candidates': raw_audit,
        'structured_table_relations': structural_audit}


def install(runner_module) -> dict:
    """Bind the fixed function into the (unmodified, hash-verified) Stage 8F runner module."""
    path = getattr(runner_module, '__file__', None)
    if not path or file_hash(__import__('pathlib').Path(path)) != PINNED_RUNNER_SHA256:
        raise ContractError('Stage 8F runner source differs from the pinned hash; fix not installed')
    original = runner_module._partial_table_candidates
    if original is partial_table_candidates:
        return {'installed': True, 'already_installed': True}
    runner_module._partial_table_candidates = partial_table_candidates
    return {'installed': True, 'already_installed': False, 'runner_sha256': PINNED_RUNNER_SHA256,
            'replaced': f'{runner_module.__name__}._partial_table_candidates'}
