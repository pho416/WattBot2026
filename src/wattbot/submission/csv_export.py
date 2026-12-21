"""Lossless official CSV export with source-backed evidence and pinned URLs."""
import csv
import io
import json
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from wattbot.common import file_hash, reference_ids
from wattbot.contracts import ContractError, Question, SubmissionAnswer


PREDICTED_FIELDS = ('answer', 'answer_value', 'ref_id', 'ref_url', 'supporting_materials', 'explanation')


def read_table(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames
        rows = list(reader)
    if (not fields or len(set(fields)) != len(fields) or
            any(None in row or any(value is None for value in row.values()) for row in rows)):
        raise ContractError('Missing/duplicate CSV header or corrupted row')
    return fields, rows


def load_test(root, expected_rows=317):
    fields, rows = read_table(Path(root) / 'data/raw/test_Q.csv')
    if not {'id', 'question', 'answer_unit', *PREDICTED_FIELDS} <= set(fields):
        raise ContractError('Official test CSV schema is incomplete')
    identifiers = [row['id'] for row in rows]
    if len(rows) != expected_rows or len(set(identifiers)) != len(rows):
        raise ContractError('Expected exact unique official test question count')
    for row in rows:
        Question.from_dict({field: row[field] for field in ('id', 'question', 'answer_unit')})
        if any(row[field].strip() for field in PREDICTED_FIELDS):
            raise ContractError('Inference input must contain no test answers')
    return fields, rows


def validate_value(value, question, answer_type=None):
    if not isinstance(value, str) or not value.strip() or len(value) > 4000:
        raise ContractError('Missing or oversized answer value')
    stripped = value.strip()
    if stripped.casefold() in {'nan', 'inf', '+inf', '-inf', 'infinity', 'null', 'none', 'true', 'false'}:
        raise ContractError('Invalid nonfinite/null or unnormalized Boolean answer')
    if stripped.startswith('{') or '\x00' in stripped:
        raise ContractError('Internal object/control data cannot be an answer value')
    if stripped == 'is_blank':
        return
    if re.match(r'^\s*true\s+or\s+false\b', question, re.I) and stripped not in {'0', '1'}:
        raise ContractError('Boolean test answer must use 1/0')
    if answer_type in {'pair', 'list', 'range'} or (stripped.startswith(('[', '(')) and ',' in stripped):
        closing = ']' if stripped.startswith('[') else ')'
        if not stripped.endswith(closing):
            raise ContractError('Malformed pair/list/range')
        parts = stripped[1:-1].split(',')
        if len(parts) < 2 or any(not part.strip() for part in parts):
            raise ContractError('Missing collection operands')
        if answer_type == 'range' and (closing != ']' or len(parts) != 2):
            raise ContractError('Range must preserve the documented interval syntax')
        if answer_type in {'pair', 'list'} and closing != ')':
            raise ContractError('Distinct-value pair/list must not become an interval')
        if any(part.strip().strip('"\'').casefold() in {'nan', 'inf', 'infinity', 'null', 'none'} for part in parts):
            raise ContractError('Invalid collection operand')
    elif answer_type == 'scalar' or re.fullmatch(r'[+\-\d.eE]+', stripped):
        try:
            value_number = Decimal(stripped)
        except InvalidOperation:
            raise ContractError('Malformed scalar answer') from None
        if not value_number.is_finite() or abs(value_number.adjusted()) > 100:
            raise ContractError('Nonfinite/out-of-bounds scalar answer')


def material_sources(record, refs, source_hashes):
    evidence = record.get('evidence', [])
    sources = {}
    for packet in evidence:
        if packet.get('doc_id') not in source_hashes:
            raise ContractError('Unknown source document in prediction evidence')
        source_hash = packet.get('source_sha256', packet.get('metadata', {}).get('source_sha256'))
        if source_hash != source_hashes[packet['doc_id']]:
            raise ContractError('Prediction evidence PDF identity mismatch')
        identifier = packet.get('id', 'kohaku:' + packet.get('node_id', ''))
        sources[identifier] = packet
    materials = []
    if record.get('native_first_proof_on_abstention') and record.get('selected_arm') == 'native':
        # Native Kohaku has no proof facts. Export only the authentic retrieved
        # passages for each cited document after checking their pinned PDF hash;
        # these are provenance materials, not claim-level proof facts.
        for ref in refs:
            packets = [packet for packet in evidence if packet.get('doc_id') == ref and
                       isinstance(packet.get('text'), str) and packet['text'].strip()]
            if not packets:
                raise ContractError('Native citation has no retrieved source passage for submission materials')
            for packet in packets:
                materials.append({'ref_id': ref, 'page': packet.get('page'), 'quote': packet['text']})
        return materials
    for fact in record.get('facts', []):
        if fact['doc_id'] not in refs:
            continue
        packet = sources.get(fact['evidence_id'])
        if (packet is None or packet['doc_id'] != fact['doc_id'] or
                fact.get('source_sha256') != source_hashes[fact['doc_id']] or
                packet['text'][fact['source_start']:fact['source_end']] != fact['original_quote']):
            raise ContractError('Fact quote is not its original source-coordinate span')
        materials.append({'ref_id': fact['doc_id'], 'page': fact.get('page'),
                          'quote': fact['original_quote']})
    for ref in refs:
        if any(item['ref_id'] == ref for item in materials):
            continue
        packets = [packet for packet in evidence if packet['doc_id'] == ref and packet.get('text', '').strip()]
        if not packets:
            raise ContractError('Citation has no genuine original supporting evidence')
        packet = packets[0]
        materials.append({'ref_id': ref, 'page': packet.get('page'), 'quote': packet['text']})
    if not materials:
        raise ContractError('Answered question has no source materials')
    return materials


def prediction_row(original, record, metadata, source_hashes):
    if (record.get('id') != original['id'] or record.get('mock_inference') is not False or
            record.get('primary_backbone') != 'kohaku_source_native' or
            record.get('answer_head') != 'source_bound_scientific'):
        raise ContractError('Real selected production prediction required')
    submission = record.get('submission', {})
    SubmissionAnswer(**submission)
    if submission['id'] != original['id'] or submission['answer_unit'] != original['answer_unit']:
        raise ContractError('Question ID or supplied unit changed')
    validate_value(submission['answer_value'], original['question'], record.get('answer_type'))
    row = dict(original, **{field: submission[field] for field in ('answer_value', 'ref_id', 'explanation')})
    if row['answer_value'] == 'is_blank':
        row.update(answer='I cannot answer this question from the provided documents.',
                   ref_id='is_blank', ref_url='is_blank', supporting_materials='is_blank')
    else:
        refs = reference_ids(row['ref_id'])
        if not refs or not set(refs) <= set(metadata):
            raise ContractError('Invalid citation IDs')
        materials = material_sources(record, refs, source_hashes)
        row['ref_id'] = json.dumps(refs, ensure_ascii=False)
        row['ref_url'] = json.dumps([metadata[ref]['url'] for ref in refs], ensure_ascii=False)
        row['supporting_materials'] = json.dumps(materials, ensure_ascii=False)
        unit_suffix = '' if original['answer_unit'] == 'is_blank' else ' ' + original['answer_unit']
        row['answer'] = row['answer_value'] + unit_suffix
    if any(not isinstance(row[field], str) or not row[field].strip() for field in PREDICTED_FIELDS):
        raise ContractError('Missing final prediction fields')
    if '\x00' in ''.join(row.values()) or row['explanation'].lstrip().startswith('{'):
        raise ContractError('Debug/proof objects cannot appear in submission fields')
    return row


def validate_rows(fields, rows, originals, metadata, expected_rows=317):
    if len(rows) != expected_rows or len(rows) != len(originals):
        raise ContractError('Missing submission predictions')
    if len({row['id'] for row in rows}) != len(rows):
        raise ContractError('Duplicate submission IDs')
    for row, original in zip(rows, originals):
        if list(row) != fields or any(row[field] != original[field] for field in fields if field not in PREDICTED_FIELDS):
            raise ContractError('Header/order/question/unit/original-column mismatch')
        if any(not isinstance(row[field], str) or not row[field].strip() for field in PREDICTED_FIELDS):
            raise ContractError('Missing final fields')
        validate_value(row['answer_value'], row['question'])
        if row['answer_value'] == 'is_blank':
            if any(row[field] != 'is_blank' for field in ('ref_id', 'ref_url', 'supporting_materials')):
                raise ContractError('Abstention must blank all evidence fields')
        else:
            refs = reference_ids(row['ref_id'])
            if not refs or not set(refs) <= set(metadata):
                raise ContractError('Invalid citation IDs')
            try:
                urls = json.loads(row['ref_url'])
                materials = json.loads(row['supporting_materials'])
            except (ValueError, TypeError):
                raise ContractError('Malformed evidence/URL serialization') from None
            if urls != [metadata[ref]['url'] for ref in refs]:
                raise ContractError('Citation URL mismatch')
            if (not isinstance(materials, list) or not materials or
                    any(not isinstance(item, dict) or item.get('ref_id') not in refs or
                        not isinstance(item.get('quote'), str) or not item['quote'].strip()
                        for item in materials) or {item['ref_id'] for item in materials} != set(refs)):
                raise ContractError('Missing/malformed source evidence')
        key = os.environ.get('OPENROUTER_API_KEY', '')
        if key and key in ''.join(row.values()):
            raise ContractError('Credential detected in output')
    return {'valid': True, 'rows': len(rows), 'header': fields, 'ids_order_units_preserved': True,
            'citation_urls_valid': True, 'hidden_answer_correctness_measured': False}


def write_submission(path, fields, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='raise', lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    encoded = stream.getvalue().encode('utf-8')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != encoded:
            raise ContractError('Existing submission differs; preserve it before replacement')
        return file_hash(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('xb') as target:
        target.write(encoded)
        target.flush()
        os.fsync(target.fileno())
    temporary.replace(path)
    read_fields, read_rows = read_table(path)
    if read_fields != fields or read_rows != rows:
        raise ContractError('CSV read-back differs from validated records')
    return file_hash(path)
