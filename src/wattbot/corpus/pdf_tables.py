"""On-demand native PDF table geometry; never rebuild or edit an index.

Cell text comes from original PDF text at detected coordinates when available.
Detector text is preserved separately, not a claimed verbatim page-text span.
Detected headers, empty cells and coordinates remain explicit and uncertain.
"""
from __future__ import annotations

import math
from pathlib import Path

from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, EvidenceError, EvidencePacket, SourceSpan


def rectangle(value):
    if value is None:
        return None
    coordinates = list(value)
    if (len(coordinates) != 4 or any(not math.isfinite(number) for number in coordinates)
            or coordinates[0] >= coordinates[2] or coordinates[1] >= coordinates[3]):
        raise EvidenceError('insufficient_source_fidelity', 'Invalid native table coordinates')
    return coordinates


def row_label_columns(table):
    headers = table['header']['cells']
    first = ' '.join(headers[0].split())
    return [0, *[column for column, header in enumerate(headers[1:], 1)
                 if first and ' '.join(header.split()) == first]]


def validate_table_packet(packet):
    if packet.source_kind == 'original_pdf_geometry_table':
        from wattbot.corpus.table_geometry import validate_geometry_packet
        return validate_geometry_packet(packet)
    expected = f'{packet.doc_id}:pdf-table:p{packet.page}:{digest([packet.source_sha256, packet.table, packet.text])[:20]}'
    if (packet.id != expected or packet.chunk_id != expected or
            packet.bboxes != [packet.table['bbox']] or packet.caption or
            packet.modality != 'table' or packet.spans != [SourceSpan(0, len(packet.text), packet.text)]):
        raise EvidenceError('insufficient_source_fidelity', 'Native table provenance or geometry changed after extraction')


def table_packet(native, doc_id, page_number, source_hash, version, rotation, source_page=None):
    matrix = native.extract()
    if (native.row_count < 2 or native.col_count < 2
            or native.row_count * native.col_count > 4096
            or len(matrix) != native.row_count or len(native.rows) != native.row_count
            or any(len(row) != native.col_count for row in matrix)
            or any(len(row.cells) != native.col_count for row in native.rows)):
        raise EvidenceError('insufficient_source_fidelity', 'Unsupported native table grid shape')
    header = native.header
    if len(header.names) != native.col_count or len(header.cells) != native.col_count:
        raise EvidenceError('insufficient_source_fidelity', 'Native header does not align with columns')
    pieces = []
    offset = 0

    def row_record(values, boxes):
        nonlocal offset
        start = offset
        cells, spans, missing = [], [], []
        source_values = [source_page.get_textbox(box) if box is not None else None for box in boxes] if source_page is not None else values
        for column, value in enumerate(source_values):
            if value is not None and not isinstance(value, str):
                raise EvidenceError('insufficient_source_fidelity', 'Native cell text must be a string or missing')
            text = '' if value is None else value
            if column:
                pieces.append(' | ')
                offset += 3
            cells.append(text)
            spans.append({'start': offset, 'end': offset + len(text)})
            missing.append(value is None or boxes[column] is None or
                           (source_page is not None and not text.strip() and values[column] not in (None, '')))
            pieces.append(text)
            offset += len(text)
        pieces.append('\n')
        offset += 1
        return {'cells': cells, 'start': start, 'end': offset,
                'cell_spans': spans, 'cell_bboxes': [rectangle(box) for box in boxes],
                'missing_cells': missing, 'detector_cells': list(values),
                'cell_text_method': 'pymupdf.Page.get_textbox' if source_page is not None else 'native_detector_extract'}

    header_values = header.names if header.external else matrix[0]
    original_header = row_record(header_values, header.cells)
    first_data_row = 0 if header.external else 1
    rows = [row_record(values, native.rows[index].cells)
            for index, values in enumerate(matrix[first_data_row:], first_data_row)]
    text = ''.join(pieces)
    for row in [original_header, *rows]:
        row['text'] = text[row['start']:row['end']]
    bbox = rectangle(native.bbox)
    table = {'header': original_header, 'rows': rows, 'bbox': bbox,
             'header_bbox': rectangle(header.bbox), 'header_external': bool(header.external),
             'detector_header_names': list(header.names), 'extraction_method': 'pymupdf.Page.find_tables',
             'extractor_version': version, 'page_rotation': rotation,
             'coordinate_system': 'unrotated PDF points', 'faithful_cell_grid': False,
             'warning': 'Inferred native cells; headers, merged regions, captions and footnotes require source review. Original PDF textbox text and detector text remain distinct. No OCR or visual numeric estimation.'}
    evidence_id = f'{doc_id}:pdf-table:p{page_number}:{digest([source_hash, table, text])[:20]}'
    return EvidencePacket(evidence_id, doc_id, evidence_id, page_number, source_hash, text,
                          [SourceSpan(0, len(text), text)], bboxes=[bbox], modality='table',
                          source_kind='original_pdf_native_table', table=table,
                          fidelity=['source_hash_verified', 'native_cell_geometry',
                                    'serialized_native_cells_not_page_text', 'table_structure_not_pixel_verified'])


def extract_table_packets(pdf: Path, doc_id: str, page_number: int, source_hash: str, *, geometry_adapter=False) -> list[EvidencePacket]:
    """Run the installed native detector on one authenticated source page."""
    if type(page_number) is not int or page_number < 1 or not doc_id:
        raise ContractError('A known document and positive one-based page are required')
    pdf = Path(pdf)
    if type(geometry_adapter) is not bool:
        raise ContractError('Geometry adapter requires an explicit Boolean opt-in')
    if file_hash(pdf) != source_hash:
        raise EvidenceError('insufficient_source_fidelity', 'PDF hash differs from the indexed document')
    import pymupdf

    with pymupdf.open(pdf) as document:
        if not document.is_pdf or document.needs_pass or page_number > len(document):
            raise ContractError('Requested page is not accessible in the original PDF')
        page = document[page_number - 1]
        finder = page.find_tables()
        if len(finder.tables) > 16:
            raise EvidenceError('insufficient_source_fidelity', 'Native page exceeds the bounded table count')
        if geometry_adapter:
            from wattbot.corpus.table_geometry import geometry_packet
            return [geometry_packet(native, page, doc_id, page_number, source_hash,
                                    pymupdf.VersionBind, finder.tables)
                    for native in finder.tables if native.row_count >= 2 and native.col_count >= 2]
        return [table_packet(native, doc_id, page_number, source_hash, pymupdf.VersionBind, page.rotation, page)
                for native in finder.tables if native.row_count >= 2 and native.col_count >= 2]
