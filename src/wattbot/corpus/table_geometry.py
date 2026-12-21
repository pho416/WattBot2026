"""Opt-in, bounded original-page ruled-table adapter; no learned extraction.

Native column proposals are checked against source ruling segments and text.
PDF span origins assign rows; complete horizontal containment assigns columns.
Multiline headers retain fragments; edge-aligned spanning headers are parents.
Orphans and unsupported geometry remain explicit and fail closed at proof time.
This follows TableFormer grid/token alignment and PubTables header canonicalization
patterns without importing models, changing source text, or rebuilding an index.
"""
from __future__ import annotations

import re
from statistics import median

from wattbot.common import digest
from wattbot.contracts import EvidenceError, EvidencePacket, SourceSpan

VERSION = 'ruled-source-grid-v1'
TOLERANCE = 2.5  # PDF points; accommodates stroke width, not digit repair.
CAPTION = re.compile(r'^\s*Table\s+\d+[.:]', re.I)


def fail(message):
    raise EvidenceError('insufficient_source_fidelity', message)


def union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def page_lines(page):
    result = []
    for block_index, block in enumerate(page.get_text('dict')['blocks']):
        for line_index, line in enumerate(block.get('lines', [])):
            spans = [{'text': s['text'], 'bbox': list(s['bbox']),
                      'origin': list(s['origin']), 'size': s['size'], 'flags': s['flags'],
                      'font': s['font']} for s in line['spans']]
            result.append({'text': ''.join(s['text'] for s in spans),
                           'bbox': list(line['bbox']), 'spans': spans,
                           'block': block_index, 'line': line_index})
    return sorted(result, key=lambda line: (line['bbox'][1], line['bbox'][0]))


def horizontal_rules(page):
    """Join collinear adjacent PDF strokes, retaining every original segment."""
    segments = []
    for drawing in page.get_drawings():
        for item in drawing['items']:
            if item[0] == 're':
                box = list(item[1])
                if box[3] - box[1] <= 2 and box[2] - box[0] >= .2:
                    segments.append({'y': (box[1] + box[3]) / 2, 'bbox': box})
            elif item[0] == 'l':
                a, b = item[1:3]
                if abs(a.y - b.y) <= .5 and abs(a.x - b.x) >= .2:
                    segments.append({'y': (a.y + b.y) / 2,
                                     'bbox': [min(a.x, b.x), min(a.y, b.y),
                                              max(a.x, b.x), max(a.y, b.y)]})
    groups = []
    for segment in sorted(segments, key=lambda s: (s['y'], s['bbox'][0])):
        group = next((g for g in reversed(groups) if abs(g['y'] - segment['y']) <= .5), None)
        if group is None:
            group = {'y': segment['y'], 'segments': []}
            groups.append(group)
        group['segments'].append(segment)
    runs = []
    for group in groups:
        current = []
        for segment in sorted(group['segments'], key=lambda s: s['bbox'][0]):
            if current and segment['bbox'][0] > max(s['bbox'][2] for s in current) + 1:
                runs.append({'y': group['y'], 'bbox': union([s['bbox'] for s in current]), 'segments': current})
                current = []
            current.append(segment)
        if current:
            runs.append({'y': group['y'], 'bbox': union([s['bbox'] for s in current]), 'segments': current})
    return runs


def table_regions(native, rules):
    x0, y0, x1, y1 = native.bbox
    width = x1 - x0
    covering = [rule for rule in rules if rule['bbox'][0] <= x0 + TOLERANCE
                and rule['bbox'][2] >= x1 - TOLERANCE
                and rule['bbox'][2] - rule['bbox'][0] <= width * 1.2]
    tops = [r for r in covering if y0 - 40 <= r['y'] <= y0 + 1]
    bottoms = [r for r in covering if y1 - 1 <= r['y'] <= y1 + 20]
    if not tops or not bottoms:
        fail('Unresolved table boundary: source top/bottom rules absent')
    top, bottom = max(tops, key=lambda r: r['y']), min(bottoms, key=lambda r: r['y'])
    bounded = [r for r in covering if top['y'] <= r['y'] <= bottom['y']]
    if len(bounded) < 3:
        fail('Unresolved row bands: insufficient source ruling boundaries')
    bbox = [max(top['bbox'][0], bottom['bbox'][0]), top['y'],
            min(top['bbox'][2], bottom['bbox'][2]), bottom['y']]
    return bbox, bounded


def column_bands(native, bbox, rules):
    proposals = []
    for row in native.rows:
        if len(row.cells) == native.col_count and all(row.cells):
            proposals.append([row.cells[0][0]] + [box[2] for box in row.cells])
    if not proposals:
        fail('Unresolved columns: native grid has no complete coordinate proposal')
    xs = [median(p[c] for p in proposals) for c in range(native.col_count + 1)]
    if any(abs(p[c] - xs[c]) > TOLERANCE for p in proposals for c in range(len(xs))):
        fail('Unresolved columns: native row/column misalignment')
    xs[0], xs[-1] = bbox[0], bbox[2]
    # A ruled source must independently support internal column proposals.
    # Partial-width rule edges also support merged header subcolumns.
    edges = [s['bbox'][edge] for r in rules for s in r['segments'] for edge in (0, 2)]
    if any(not any(abs(x - edge) <= TOLERANCE for edge in edges) for x in xs[1:-1]):
        fail('Unresolved columns: proposed bands lack original ruling support')
    if any(a >= b for a, b in zip(xs, xs[1:])):
        fail('Unresolved columns: overlapping or empty bands')
    return xs


def local_context(lines, bbox, other_boxes, body_size):
    """Contiguous caption/note regions fenced by other tables, captions and prose."""
    x0, top, x1, bottom = bbox
    overlaps = lambda box: box[0] < x1 and box[2] > x0
    above = [line for line in lines if overlaps(line['bbox']) and top - 48 <= line['bbox'][3] <= top]
    caption = []
    if above:
        last_block = above[-1]['block']
        block = [line for line in above if line['block'] == last_block]
        if CAPTION.match(block[0]['text']) and top - block[-1]['bbox'][3] <= 16:
            if not any(overlaps(box) and box[1] < top and box[3] > block[0]['bbox'][1] for box in other_boxes):
                caption = block
    fence = min([box[1] for box in other_boxes if overlaps(box) and box[1] >= bottom] +
                [line['bbox'][1] for line in lines if overlaps(line['bbox']) and
                 line['bbox'][1] >= bottom and CAPTION.match(line['text'])] + [bottom + 110])
    below = [line for line in lines if overlaps(line['bbox']) and bottom <= line['bbox'][1] < fence]
    notes, current, last_bottom = [], None, bottom
    for line in below:
        box = line['bbox']
        sizes = [s['size'] for s in line['spans'] if s['text'].strip()]
        if (box[1] - last_bottom > 19 or not sizes or max(sizes) >= body_size or
                box[0] < x0 - TOLERANCE or box[2] > x1 + TOLERANCE):
            break
        first = next((s for s in line['spans'] if s['text'].strip()), None)
        marked = bool(first and re.fullmatch('[a-z]', first['text']) and
                      first['size'] <= max(sizes) * .8 and abs(first['bbox'][0] - x0) <= TOLERANCE)
        if marked:
            current = {'marker': first['text'], 'lines': [line], 'status': 'table_local_definition'}
            notes.append(current)
        elif re.match(r'^\s*(?:Source:|Notes?:)', line['text'], re.I):
            current = {'marker': None, 'lines': [line], 'status': 'table_local_context'}
            notes.append(current)
        elif current is not None and line['block'] == current['lines'][-1]['block']:
            current['lines'].append(line)
        else:
            break
        last_bottom = max(last_bottom, box[3])
    for note in notes:
        note['bbox'] = union([line['bbox'] for line in note['lines']])
        note['original_quote'] = '\n'.join(line['text'] for line in note['lines'])
    return caption, notes, [x0, bottom, x1, fence]


def geometry_packet(native, page, doc_id, page_number, source_hash, version, other_natives=()):
    if native.row_count * native.col_count > 4096 or page.rotation:
        fail('Unsupported bounded grid or rotated geometry')
    lines, all_rules = page_lines(page), horizontal_rules(page)
    bbox, rules = table_regions(native, all_rules)
    xs = column_bands(native, bbox, rules)
    ys = sorted(set(r['y'] for r in rules))
    bands = [[] for _ in range(len(ys) - 1)]
    for line in lines:
        if not line['text'].strip():
            continue
        baseline = median(s['origin'][1] for s in line['spans'] if s['text'].strip())
        if line['bbox'][0] < bbox[2] and line['bbox'][2] > bbox[0]:
            for index, (a, b) in enumerate(zip(ys, ys[1:])):
                if a <= baseline < b:
                    bands[index].append(line)
                    break
    # First ruled band is header. Further all-bold bands are canonicalized
    # into it, preserving spanning parents rather than assigning by proximity.
    header_count = 1
    while header_count < len(bands) - 1 and bands[header_count] and all(
            s['flags'] & 16 for line in bands[header_count] for s in line['spans'] if s['text'].strip()):
        header_count += 1
    header_lines = [line for band in bands[:header_count] for line in band]
    body_lines = [line for band in bands[header_count:] for line in band]
    if not header_lines or not body_lines:
        fail('Unresolved source header/body separation')
    body_size = median(s['size'] for line in body_lines for s in line['spans'] if s['text'].strip())
    other_boxes = [list(n.bbox) for n in other_natives if n is not native]
    caption_lines, notes, note_region = local_context(lines, bbox, other_boxes, body_size)
    pieces, offset, unresolved = [], 0, []

    def append(text):
        nonlocal offset
        start = offset
        pieces.append(text)
        offset += len(text)
        return {'start': start, 'end': offset}

    caption = '\n'.join(line['text'] for line in caption_lines)
    caption_span = append(caption)
    append('\n')

    def record(source_lines, a, b, header=False):
        start = offset
        fragments = [[] for _ in range(native.col_count)]
        parents = []
        merged_regions = []
        if header:
            for native_row in native.rows:
                for cell_box in native_row.cells:
                    if cell_box is None:
                        continue
                    box = list(cell_box)
                    covered = [c for c in range(native.col_count) if
                               box[0] <= xs[c] + TOLERANCE and box[2] >= xs[c + 1] - TOLERANCE]
                    if (len(covered) < 2 or box[1] < a - TOLERANCE or box[3] > b + TOLERANCE or
                            abs(box[0] - xs[covered[0]]) > TOLERANCE or
                            abs(box[2] - xs[covered[-1] + 1]) > TOLERANCE):
                        continue
                    supporting = [rule for rule in all_rules if
                                  abs(rule['y'] - box[3]) <= TOLERANCE and
                                  abs(rule['bbox'][0] - box[0]) <= TOLERANCE and
                                  abs(rule['bbox'][2] - box[2]) <= TOLERANCE]
                    if supporting and box not in [region['bbox'] for region in merged_regions]:
                        merged_regions.append({'bbox': box, 'columns': covered, 'source_rules': supporting})
        for line in sorted(source_lines, key=lambda l: (l['bbox'][1], l['bbox'][0])):
            box = line['bbox']
            source_baseline = median(s['origin'][1] for s in line['spans'] if s['text'].strip())
            merged = [region for region in merged_regions if region['bbox'][1] <= source_baseline < region['bbox'][3]
                      and region['bbox'][0] <= box[0] and box[2] <= region['bbox'][2]]
            if len(merged) == 1:
                parent = dict(merged[0], source=line)
                parents.append(parent)
                for c in parent['columns']:
                    fragments[c].append(line)
                continue
            if len(merged) > 1:
                unresolved.append({'reason': 'ambiguous_merged_header_regions', 'source': line})
                continue
            columns = [c for c in range(native.col_count) if xs[c] - TOLERANCE <= box[0]
                       and box[2] <= xs[c + 1] + TOLERANCE]
            if len(columns) == 1:
                fragments[columns[0]].append(line)
            elif header:
                covered = [c for c in range(native.col_count) if box[0] < xs[c + 1] and box[2] > xs[c]]
                if (len(covered) > 1 and abs(box[0] - xs[covered[0]]) <= TOLERANCE and
                        abs(box[2] - xs[covered[-1] + 1]) <= TOLERANCE):
                    parents.append({'columns': covered, 'source': line})
                    for c in covered:
                        fragments[c].append(line)
                else:
                    unresolved.append({'reason': 'unresolved_merged_header', 'source': line})
            else:
                unresolved.append({'reason': 'orphan_or_cross_column_body_span', 'source': line})
        cells, spans, boxes = [], [], []
        for c, selected in enumerate(fragments):
            if c:
                append(' | ')
            text = '\n'.join(line['text'] for line in selected)
            cells.append(text)
            spans.append(append(text))
            boxes.append([xs[c], a, xs[c + 1], b])
        append('\n')
        return {'cells': cells, 'cell_spans': spans, 'cell_bboxes': boxes,
                'missing_cells': [not text.strip() for text in cells],
                'source_fragments': fragments, 'merged_headers': parents,
                'start': start, 'end': offset, 'cell_text_method': 'original_pdf_span_alignment'}

    header = record(header_lines, ys[0], ys[header_count], True)
    rows = [record(band, ys[i], ys[i + 1]) for i, band in enumerate(bands) if i >= header_count]
    for note in notes:
        note['span'] = append(note['original_quote'])
        append('\n')
    identity_columns = [c for c in range(native.col_count) if all(
        row['cells'][c].strip() and re.search('[A-Za-z]', row['cells'][c]) and
        not re.match(r'^\s*[\d+.-]', row['cells'][c]) for row in rows)]
    # Dates and missing-value columns are not row keys. Require an identity header.
    identity_columns = [c for c in identity_columns if re.search(
        r'\b(?:model|company|entity|country|system|method|name|organization)\b', header['cells'][c], re.I)]
    if not identity_columns:
        unresolved.append({'reason': 'unresolved_row_identity'})
    if any(CAPTION.match(line['text']) for line in header_lines):
        unresolved.append({'reason': 'caption_inside_header_boundary'})
    text = ''.join(pieces)
    for row in [header, *rows]:
        row['text'] = text[row['start']:row['end']]
    table = {'adapter_version': VERSION, 'header': header, 'rows': rows, 'bbox': bbox,
             'header_bbox': [bbox[0], ys[0], bbox[2], ys[header_count]],
             'header_external': False, 'column_bands': xs, 'row_bands': ys,
             'boundary_rules': rules, 'identity_columns': identity_columns,
             'caption_binding': {'lines': caption_lines, 'span': caption_span,
                                 'status': 'source_local' if caption else 'absent_or_unresolved'},
             'footnotes': notes, 'note_region': note_region, 'unresolved': unresolved,
             'extraction_method': 'pymupdf_original_spans_and_drawn_rules',
             'extractor_version': version, 'page_rotation': page.rotation,
             'coordinate_system': 'unrotated PDF points', 'faithful_cell_grid': not unresolved,
             'warning': 'Source geometry checked; scientific scope is separately verified. Unsupported associations fail closed.'}
    identifier = f'{doc_id}:pdf-geometry:p{page_number}:{digest([source_hash, table, text, caption])[:20]}'
    return EvidencePacket(identifier, doc_id, identifier, page_number, source_hash, text,
                          [SourceSpan(0, len(text), text)], bboxes=[bbox], caption=caption,
                          modality='table', source_kind='original_pdf_geometry_table', table=table,
                          fidelity=['source_hash_verified', 'original_pdf_span_geometry',
                                    'source_local_ruled_grid', 'scientific_scope_separately_checked'])


def validate_geometry_packet(packet):
    table = packet.table
    expected = f'{packet.doc_id}:pdf-geometry:p{packet.page}:{digest([packet.source_sha256, table, packet.text, packet.caption])[:20]}'
    if (table.get('adapter_version') != VERSION or packet.id != expected or packet.chunk_id != expected or
            packet.bboxes != [table['bbox']] or packet.modality != 'table' or
            packet.spans != [SourceSpan(0, len(packet.text), packet.text)]):
        fail('Geometry table provenance or geometry changed after extraction')
    if table['unresolved'] or not table['faithful_cell_grid']:
        fail('Unresolved geometry associations: ' + str(table['unresolved']))


def numeric_cell_binding(packet, row_index, column):
    """Only full cell tokens with proven superscript and unique local definitions."""
    from wattbot.grounding.scientific import PLAIN, numbers
    validate_geometry_packet(packet)
    row = packet.table['rows'][row_index]
    raw = row['cells'][column]
    match = re.fullmatch(r'\s*(' + PLAIN + r')([a-z])\s*', raw)
    if not match:
        return None
    fragments = row['source_fragments'][column]
    if len(fragments) != 1:
        fail('Unresolved annotated numeric token: multiline cell')
    spans = [s for s in fragments[0]['spans'] if s['text'].strip()]
    if (len(spans) != 2 or spans[0]['text'].strip() != match[1] or spans[1]['text'] != match[2] or
            not spans[1]['flags'] & 1 or spans[1]['size'] > spans[0]['size'] * .8 or
            spans[1]['origin'][1] >= spans[0]['origin'][1]):
        fail('Attached suffix lacks independently extracted numeric/superscript source spans')
    notes = [n for n in packet.table['footnotes'] if n['marker'] == match[2]]
    if len(notes) != 1:
        fail('Unresolved selected-cell footnote: exact table-local definition absent or ambiguous')
    parsed = list(numbers(match[1]))
    if len(parsed) != 1:
        fail('Underlying annotated numeric token is not faithfully extracted')
    base = row['cell_spans'][column]['start']
    note = notes[0]
    return {'raw_cell_token': raw, 'numeric_token': match[1], 'value': str(parsed[0][1]),
            'numeric_span': {'start': base + match.start(1), 'end': base + match.end(1)},
            'numeric_source': spans[0], 'marker': match[2], 'marker_source': spans[1],
            'marker_span': {'start': base + match.start(2), 'end': base + match.end(2)},
            'linked_footnotes': [note], 'row': row_index, 'column': column,
            'applicability': 'requires_question_scope_verification'}
