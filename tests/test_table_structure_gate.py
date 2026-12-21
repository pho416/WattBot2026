"""ROUND 2E.1 structural blockers and unchanged source-proof behavior, offline only."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path

import pytest

from wattbot.common import file_hash
from wattbot.contracts import EvidenceError, EvidencePacket, Question, SourceSpan
from wattbot.grounding.operand_verification import verify_operand_bindings
from wattbot.corpus.pdf_tables import extract_table_packets, row_label_columns
from wattbot.grounding.scientific import evaluate_proof, numbers
from wattbot.retrieval.source_selection import evaluate_source_bound
from test_pdf_tables import fixture_packet, numeric_proof


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('raw', ['50.5a', '50.5kg', '50.5unknown', '50.5b'])
def test_attached_suffix_is_not_silently_stripped_without_verified_binding(raw):
    assert not list(numbers(raw))


@pytest.mark.parametrize('value', ['53', '53.0', '5.3e1'])
def test_unmarked_correct_table_values_preserve_decimal_and_source_binding(value):
    packet = fixture_packet()
    result = evaluate_proof(numeric_proof(packet, value=value), Question('fixture', 'Alpha energy?', 'Wh'), [packet])
    assert result['submission']['answer_value'] == '53000'
    assert result['facts'][0]['cell_binding']['original_column_header'] == 'Energy (kWh)'


def test_marked_generic_cell_remains_unresolved_without_table_local_footnote():
    packet = fixture_packet()
    packet.table['rows'][0]['cells'][1] = '53a'
    with pytest.raises(EvidenceError):
        evaluate_proof(numeric_proof(packet), Question('fixture', 'Alpha energy?', 'Wh'), [packet])


@pytest.fixture(scope='module')
def gao_table():
    split = json.loads((ROOT / 'data/splits/retrieval_seed2026.json').read_text())
    locked = json.loads((ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text())
    assert 'q222' in set(split['development']) - set(locked['question_ids'])
    assert 'q222' not in split['validation']
    pdf = ROOT / 'data/papers/gao2025.pdf'
    tables = extract_table_packets(pdf, 'gao2025', 21, file_hash(pdf))
    assert len(tables) == 1
    return tables[0]


def test_q222_native_body_geometry_survives_but_header_is_not_verified(gao_table):
    packet = gao_table
    assert packet.table['faithful_cell_grid'] is False
    assert packet.table['header_external'] is True
    assert 'models' in ' '.join(packet.table['header']['cells'])
    assert packet.caption == ''
    assert not packet.table.get('footnotes')
    rows = packet.table['rows']
    bloom = next(row for row in rows if row['cells'][1].strip() == 'BLOOM')
    gemma = next(row for row in rows if row['cells'][1].strip() == 'Gemma2')
    assert bloom['cells'][5].strip() == '50.5a'
    assert gemma['cells'][5].strip() == '1,247.61'
    for row in [bloom, gemma]:
        bound = row['cell_spans'][5]
        assert packet.text[bound['start']:bound['end']] == row['cells'][5]
        assert row['cell_bboxes'][5] is not None
    assert 'equipment manufacturing' not in packet.text


def test_q222_current_proof_cannot_claim_verified_footnoted_carbon_operand(gao_table):
    rows = gao_table.table['rows']
    index = next(index for index, row in enumerate(rows) if row['cells'][1].strip() == 'BLOOM')
    raw = numeric_proof(gao_table, row=index, column=5, value='50.5', unit='tCO2e')
    with pytest.raises(EvidenceError, match='original numeric token'):
        evaluate_proof(raw, Question('q222', 'BLOOM reported training emissions?', 'tCO2e'), [gao_table])


def test_q222_company_column_is_not_silently_relabelled_as_model(gao_table):
    assert row_label_columns(gao_table.table) == [0]
    bloom = next(row for row in gao_table.table['rows'] if row['cells'][1].strip() == 'BLOOM')
    assert bloom['cells'][0].strip() == 'BigScience'
    assert bloom['cells'][1].strip() == 'BLOOM'


def test_adjacent_caption_cannot_be_injected_into_native_unit_binding():
    packet = fixture_packet()
    packet.caption = 'Table 9: Unrelated carbon emissions (tCO2e)'
    with pytest.raises(EvidenceError, match='provenance or geometry changed'):
        evaluate_proof(numeric_proof(packet, unit='tCO2e'), Question('fixture', 'Alpha emissions?', 'tCO2e'), [packet])


@pytest.mark.parametrize('identifier', ['q243', 'q133'])
def test_permitted_saved_proofs_and_citations_remain_unchanged(identifier):
    split = json.loads((ROOT / 'data/splits/retrieval_seed2026.json').read_text())
    locked = json.loads((ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json').read_text())
    assert identifier in set(split['development']) - set(locked['question_ids'])
    assert identifier not in split['validation']
    pilot = ROOT / 'outputs/research/round2b_paired_pilot'
    inputs = json.loads((pilot / 'inputs.json').read_text())
    question = Question.from_dict(next(row for row in inputs if row['id'] == identifier))
    record = json.loads((pilot / 'predictions/B' / (identifier + '.json')).read_text())
    variants = json.loads((ROOT / 'outputs/research/round2d_operand_followup/VARIANT_TRACES.json').read_text())
    packets = []
    for saved in variants[identifier + '_A']['final_evidence']:
        source = deepcopy(saved)
        source['spans'] = [SourceSpan(**span) for span in source['spans']]
        packets.append(EvidencePacket(**source))
    snapshots = [asdict(packet) for packet in packets]
    raw = deepcopy(record['proof_attempts'][-1]['raw_proof'])
    result = evaluate_source_bound(ROOT, raw, question, packets)
    before = deepcopy(result['submission'])
    assessment = verify_operand_bindings(question, result, packets)
    assert assessment['status'] in {'source_constraints_checked', 'not_applicable_categorical'}
    assert result['submission'] == before
    assert [asdict(packet) for packet in packets] == snapshots
