"""Native extraction and source-binding tests, not official answer accuracy."""
import copy
from dataclasses import asdict
import json
from types import SimpleNamespace

import pymupdf
import pytest

from wattbot.common import file_hash
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus.store import Corpus
from wattbot.corpus.pdf_tables import extract_table_packets, table_packet
from wattbot.grounding.scientific import evaluate_proof, native_packets, proof_prompt, refine


def native_fixture(external=False):
    matrix = [['Model', 'Energy (kWh)', 'Water (L)'], ['Alpha', '53', '53'], ['Beta', '20', '8']]
    if external:
        matrix = matrix[1:]
    boxes = [[(10 + column * 100, 40 + row * 30, 110 + column * 100, 70 + row * 30)
              for column in range(3)] for row in range(len(matrix))]
    header = SimpleNamespace(names=['Model', 'Energy (kWh)', 'Water (L)'], external=external,
                             cells=[(10, 10, 110, 40), (110, 10, 210, 40), (210, 10, 310, 40)],
                             bbox=(10, 10, 310, 40))
    return SimpleNamespace(row_count=len(matrix), col_count=3, header=header,
                           rows=[SimpleNamespace(cells=row) for row in boxes],
                           bbox=(10, 40, 310, 140), extract=lambda: matrix)


def fixture_packet(external=False):
    return table_packet(native_fixture(external), 'paper', 1, 'a' * 64, 'fixture', 0)


def repeated_packet():
    matrix = [['Country', 'PUE', 'Country', 'PUE'], ['Algeria', '2.3', 'Namibia', '2.1'],
              ['Egypt', '2.3', 'Congo', '2']]
    boxes = [[(10 + column * 80, 10 + row * 30, 90 + column * 80, 40 + row * 30)
              for column in range(4)] for row in range(3)]
    native = SimpleNamespace(row_count=3, col_count=4, extract=lambda: matrix,
                             rows=[SimpleNamespace(cells=row) for row in boxes],
                             bbox=(10, 10, 330, 100),
                             header=SimpleNamespace(names=matrix[0], cells=boxes[0],
                                                    bbox=(10, 10, 330, 40), external=False))
    return table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)


def numeric_proof(packet, row=0, column=1, value='53', unit='kWh'):
    return {'status': 'answer', 'answer_type': 'scalar', 'facts': [
        {'id': 'operand', 'evidence_id': packet.id, 'lines': [1, 1], 'value': value, 'unit': unit,
         'cell': {'row': row, 'column': column}, 'scope_rationale': 'Requested measurement for Alpha.'}],
        'expression': {'fact': 'operand'}, 'explanation': 'The selected source cell reports the value.'}


@pytest.mark.parametrize('external', [False, True])
def test_header_geometry_and_source_offsets_survive_serialization(external):
    packet = fixture_packet(external)
    assert packet.table['header_external'] is external
    assert len(packet.table['rows']) == 2
    for row in [packet.table['header'], *packet.table['rows']]:
        for text, coordinates in zip(row['cells'], row['cell_spans']):
            assert packet.text[coordinates['start']:coordinates['end']] == text
    result = evaluate_proof(numeric_proof(packet), Question('example', 'Alpha energy?', 'Wh'), [packet])
    assert result['submission']['answer_value'] == '53000'
    binding = result['facts'][0]['cell_binding']
    assert binding['original_row_label'] == 'Alpha'
    assert binding['original_column_header'] == 'Energy (kWh)'
    assert binding['cell_bbox'] == packet.table['rows'][0]['cell_bboxes'][1]
    prompt = json.loads(proof_prompt(Question('example', 'Energy?', 'Wh'), [packet]))
    assert prompt['original_sources'][0]['table']['faithful_cell_grid'] is False
    assert prompt['original_sources'][0]['table']['coordinate_system'] == 'unrotated PDF points'
    assert asdict(packet)['fidelity'][-1] == 'table_structure_not_pixel_verified'


def test_same_value_in_another_column_cannot_borrow_energy_unit():
    packet = fixture_packet()
    with pytest.raises(EvidenceError, match='Unit is not present'):
        evaluate_proof(numeric_proof(packet, column=2), Question('example', 'Energy?', 'kWh'), [packet])


def test_categorical_cell_cannot_borrow_text_from_another_column():
    packet = fixture_packet()
    raw = numeric_proof(packet)
    raw['answer_type'] = 'categorical'
    raw['facts'][0].pop('value')
    raw['facts'][0].pop('unit')
    raw['facts'][0]['text'] = 'Alpha'
    with pytest.raises(EvidenceError):
        evaluate_proof(raw, Question('example', 'Which model?', 'is_blank'), [packet])
    raw['facts'][0]['cell']['column'] = 0
    assert evaluate_proof(raw, Question('example', 'Which model?', 'is_blank'), [packet])['submission']['answer_value'] == 'Alpha'


@pytest.mark.parametrize('location', ['value', 'header', 'row_label'])
def test_missing_or_merged_cell_geometry_fails_closed(location):
    packet = fixture_packet()
    source_row, column = (packet.table['header'], 1) if location == 'header' else (packet.table['rows'][0], 0 if location == 'row_label' else 1)
    source_row['missing_cells'][column] = True
    source_row['cell_bboxes'][column] = None
    with pytest.raises(EvidenceError, match='binding is unavailable'):
        evaluate_proof(numeric_proof(packet), Question('example', 'Energy?', 'kWh'), [packet])


def test_cell_text_tampering_fails_before_arithmetic():
    packet = fixture_packet()
    packet.table['rows'][0]['cells'][1] = '9'
    with pytest.raises(EvidenceError, match='changed'):
        evaluate_proof(numeric_proof(packet, value='9'), Question('example', 'Energy?', 'kWh'), [packet])


@pytest.mark.parametrize('location', ['cell_bbox', 'row_label_bbox', 'header_bbox', 'source_hash', 'page', 'caption'])
def test_native_table_provenance_tampering_cannot_produce_a_checked_proof(location):
    packet = fixture_packet()
    if location in {'cell_bbox', 'row_label_bbox'}:
        column = 1 if location == 'cell_bbox' else 0
        packet.table['rows'][0]['cell_bboxes'][column][0] += 1
    elif location == 'header_bbox':
        packet.table['header']['cell_bboxes'][1][0] += 1
    elif location == 'source_hash':
        packet.source_sha256 = 'b' * 64
    elif location == 'page':
        packet.page = 2
    else:
        packet.caption = 'Unsupported model-supplied caption or footnote.'
    with pytest.raises(EvidenceError, match='provenance or geometry changed'):
        evaluate_proof(numeric_proof(packet), Question('example', 'Energy?', 'kWh'), [packet])


def test_native_table_row_quote_cannot_bypass_cell_and_header_binding():
    packet = fixture_packet()
    raw = numeric_proof(packet, column=2)
    raw['facts'][0].pop('cell')
    raw['facts'][0]['lines'] = [2, 2]
    with pytest.raises(EvidenceError, match='explicit cell reference'):
        evaluate_proof(raw, Question('example', 'Energy?', 'kWh'), [packet])


@pytest.mark.parametrize('column,label_column,value,label', [(1, 0, '2.3', 'Algeria'), (3, 2, '2.1', 'Namibia')])
def test_repeated_header_groups_bind_the_selected_original_row_label(column, label_column, value, label):
    packet = repeated_packet()
    raw = numeric_proof(packet, column=column, value=value, unit='1')
    raw['facts'][0]['unitless_rationale'] = 'PUE is a source dimensionless ratio.'
    raw['facts'][0]['cell']['row_label_column'] = label_column
    result = evaluate_proof(raw, Question('example', 'PUE?', '1'), [packet])
    binding = result['facts'][0]['cell_binding']
    assert result['submission']['answer_value'] == value
    assert binding['original_row_label'] == label
    assert binding['row_label_column'] == label_column
    assert binding['row_label_bbox'] == packet.table['rows'][0]['cell_bboxes'][label_column]
    assert packet.text[binding['row_label_span']['start']:binding['row_label_span']['end']] == label
    assert result['facts'][0]['original_unit_anchor'].split() == ['PUE', label, value]
    prompt = json.loads(proof_prompt(Question('example', 'PUE?', '1'), [packet]))
    assert prompt['original_sources'][0]['table']['row_label_columns'] == [0, 2]


@pytest.mark.parametrize('column,label_column', [(3, None), (1, None), (3, 0), (1, 2)])
def test_ambiguous_or_cross_group_row_label_binding_fails_closed(column, label_column):
    packet = repeated_packet()
    raw = numeric_proof(packet, column=column, value='2.1', unit='1')
    raw['facts'][0]['unitless_rationale'] = 'PUE is a source dimensionless ratio.'
    if label_column is not None:
        raw['facts'][0]['cell']['row_label_column'] = label_column
    with pytest.raises(EvidenceError, match='header group'):
        evaluate_proof(raw, Question('example', 'PUE?', '1'), [packet])


def test_categorical_collapsed_rows_do_not_skip_the_alignment_gate():
    native = native_fixture()
    matrix = copy.deepcopy(native.extract())
    matrix[1][0] = 'Alpha\nBeta'
    matrix[1][1] = 'active\ninactive'
    native.extract = lambda: matrix
    packet = table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)
    raw = numeric_proof(packet)
    raw['answer_type'] = 'categorical'
    raw['facts'][0].pop('value')
    raw['facts'][0].pop('unit')
    raw['facts'][0]['text'] = 'active'
    with pytest.raises(EvidenceError, match='collapsed multiple row labels'):
        evaluate_proof(raw, Question('example', 'Alpha status?', 'is_blank'), [packet])


@pytest.mark.parametrize('extracted', ['23\n.', '23\n,'])
def test_detached_decimal_separator_is_not_silently_reinterpreted(extracted):
    native = native_fixture()
    matrix = copy.deepcopy(native.extract())
    matrix[1][1] = extracted
    native.extract = lambda: matrix
    packet = table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)
    with pytest.raises(EvidenceError, match='detached decimal separator'):
        evaluate_proof(numeric_proof(packet, value='23'), Question('example', 'Energy?', 'kWh'), [packet])


def test_collapsed_table_rows_cannot_bind_one_models_value_to_another():
    native = native_fixture()
    matrix = copy.deepcopy(native.extract())
    matrix[1][0] = 'Alpha\nBeta'
    matrix[1][1] = '53\n20'
    native.extract = lambda: matrix
    packet = table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)
    with pytest.raises(EvidenceError, match='collapsed multiple row labels'):
        evaluate_proof(numeric_proof(packet), Question('example', 'Energy?', 'kWh'), [packet])


def test_native_missing_cell_is_not_invented_or_forward_filled():
    native = native_fixture()
    matrix = copy.deepcopy(native.extract())
    matrix[1][1] = None
    native.extract = lambda: matrix
    native.rows[1].cells[1] = None
    packet = table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)
    assert packet.table['rows'][0]['cells'][1] == ''
    assert packet.table['rows'][0]['missing_cells'][1]
    assert packet.table['rows'][0]['cells'][2] == '53'


@pytest.mark.parametrize('change', ['ragged', 'header', 'bounds'])
def test_invalid_native_grid_is_not_silently_repaired(change):
    native = native_fixture()
    if change == 'ragged':
        native.extract = lambda: [['Model', 'Energy (kWh)', 'Water (L)'], ['Alpha', '53'], ['Beta', '20', '8']]
    elif change == 'header':
        native.header.names = ['Energy (kWh)']
    else:
        native.bbox = (0, 0, float('inf'), 200)
    with pytest.raises(EvidenceError):
        table_packet(native, 'paper', 1, 'a' * 64, 'fixture', 0)


def write_pdf(path):
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=300)
        for xpos in (30, 180, 330):
            page.draw_line((xpos, 30), (xpos, 150))
        for ypos in (30, 70, 110, 150):
            page.draw_line((30, ypos), (330, ypos))
        for row, cells in enumerate([['Model', 'Energy (kWh)'], ['Alpha', '53'], ['Beta', '20']]):
            for column, text in enumerate(cells):
                page.insert_text((40 + 150 * column, 55 + 40 * row), text, fontsize=10)
        document.save(path)


def test_real_native_pdf_to_cell_proof_and_submission_without_index_writes(tmp_path):
    pdf = tmp_path / 'paper.pdf'
    write_pdf(pdf)
    original_hash = file_hash(pdf)
    packets = extract_table_packets(pdf, 'paper', 1, original_hash)
    assert packets and file_hash(pdf) == original_hash
    packet = next(packet for packet in packets if 'Alpha' in packet.text)
    column = next(index for index, text in enumerate(packet.table['header']['cells']) if 'kWh' in text)
    row = next(index for index, record in enumerate(packet.table['rows']) if record['cells'][0] == 'Alpha')
    raw = numeric_proof(packet, row=row, column=column)
    result = evaluate_proof(raw, Question('example', 'Alpha energy?', 'Wh'), [packet])
    assert result['submission']['answer_value'] == '53000'
    assert json.loads(result['submission']['ref_id']) == ['paper']
    assert result['facts'][0]['cell_binding']['cell_bbox']
    corpus = Corpus([], {'paper': {'source_sha256': original_hash}}, tmp_path)
    record = {'evidence': [{'doc_id': 'paper', 'page': 1, 'node_id': 'node', 'text': 'Alpha energy.', 'metadata': {}}]}
    control = native_packets(record, corpus)
    assert len(control) == 1
    experimental = native_packets(record, corpus, pdf_tables=True)
    assert asdict(experimental[0]) == asdict(control[0])
    assert len(experimental) > len(control)
    assert file_hash(pdf) == original_hash


@pytest.mark.parametrize('page', [0, True, 2])
def test_invalid_pages_are_rejected(tmp_path, page):
    pdf = tmp_path / 'paper.pdf'
    write_pdf(pdf)
    with pytest.raises(ContractError):
        extract_table_packets(pdf, 'paper', page, file_hash(pdf))


def test_changed_pdf_is_rejected_before_native_extraction(tmp_path):
    pdf = tmp_path / 'paper.pdf'
    write_pdf(pdf)
    with pytest.raises(EvidenceError, match='hash differs'):
        extract_table_packets(pdf, 'paper', 1, 'a' * 64)


def test_invalid_experimental_proof_keeps_native_control():
    packet = fixture_packet()
    native = {'status': 'answer', 'submission': {'id': 'example', 'answer_value': '53', 'answer_unit': 'kWh',
                             'ref_id': '["paper"]', 'explanation': 'Preserved native result.'}}
    raw = numeric_proof(packet, column=2)
    result = refine(Question('example', 'Energy?', 'kWh'), native, [packet],
                    lambda *args: {'content': json.dumps(raw)}, max_attempts=1)
    assert result['submission'] == native['submission']
    assert result['verification'] == 'unverified_native_fallback'
