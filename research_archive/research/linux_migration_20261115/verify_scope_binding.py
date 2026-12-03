"""Narrow offline source-binding and saved-output regression verification."""
from dataclasses import asdict
from datetime import datetime, timezone
import copy
import difflib
import importlib.util
import json
from pathlib import Path
import socket
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from wattbot.api_budget import SharedBudget
from wattbot.common import file_hash, workspace_path
from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus import Corpus
from wattbot.scientific import SYSTEM, evaluate_proof, native_packets, proof_prompt
from probe_table_continuation import replay


def no_network(*args, **kwargs):
    raise RuntimeError('Network disabled for this offline source check')


def run():
    receipt = OUTPUT / 'scope_binding_validation.json'
    snapshot = OUTPUT / 'source_after_scope_binding.zip'
    patch = OUTPUT / 'scope_binding_implementation.patch'
    if any(path.exists() for path in (receipt, snapshot, patch)):
        raise RuntimeError('Refusing to overwrite completed scope-binding artifacts')
    socket.socket.connect = no_network
    socket.create_connection = no_network
    preservation = json.loads((OUTPUT / 'scope_binding_preservation.json').read_text())
    failure = json.loads((OUTPUT / 'scope_binding_failure.before.json').read_text())
    corpus = Corpus.load(ROOT)
    packet = next(packet for packet in corpus.recover_tables('shumba2024', 4)
                  if packet.table['header']['cells'] == failure['header'])
    if packet.source_sha256 != failure['source_sha256'] or packet.table['rows'][0]['cells'] != failure['row']:
        raise RuntimeError('Original diagnosed PDF source changed')
    original = failure['proof']['facts'][0]
    selection = original['cell_binding']
    raw = {'status': 'answer', 'answer_type': 'scalar', 'facts': [{
        'id': original['id'], 'evidence_id': packet.id, 'lines': [1, 1],
        'cell': {'row': selection['row'], 'column': selection['column'], 'row_label_column': 2},
        'value': original['value'], 'unit': original['unit'],
        'unitless_rationale': 'PUE is a source dimensionless ratio.',
        'scope_rationale': 'Original-source binding diagnostic; not a scored development question.'}],
        'expression': {'fact': original['id']}, 'explanation': 'Original PDF cell and same-group country label.'}
    question = Question('source_probe', 'Original-source country/PUE binding?', '1')
    corrected = evaluate_proof(raw, question, [packet])
    binding = corrected['facts'][0]['cell_binding']
    if binding['original_row_label'] != failure['row'][2] or binding['original_row_label'] == selection['original_row_label']:
        raise RuntimeError('Repeated-header row-label association was not corrected')
    blocks = []
    for case in ('missing_label_column', 'cross_group_label', 'whole_row_bypass', 'geometry_tampering', 'caption_tampering'):
        changed = copy.deepcopy(raw)
        source = copy.deepcopy(packet)
        if case == 'missing_label_column':
            changed['facts'][0]['cell'].pop('row_label_column')
        elif case == 'cross_group_label':
            changed['facts'][0]['cell']['row_label_column'] = 0
        elif case == 'whole_row_bypass':
            changed['facts'][0].pop('cell')
        elif case == 'geometry_tampering':
            source.table['rows'][0]['cell_bboxes'][3][0] += 1
        else:
            source.caption = 'Unsupported annotation.'
        try:
            evaluate_proof(changed, question, [source])
        except (ContractError, EvidenceError) as error:
            blocks.append({'case': case, 'reason': str(error)})
        else:
            raise RuntimeError('Unsafe native table binding was accepted: ' + case)
    source = ROOT / 'outputs/research/backbone_duel_20261114/answer_head'
    frozen = json.loads((source / 'prediction_freeze.json').read_text())['predictions']
    previous = {record['id']: record for record in json.loads((OUTPUT / 'scientific_saved_response_replay.json').read_text())['records']}
    records = []
    with zipfile.ZipFile(OUTPUT / 'source_before_scope_binding.zip') as archive:
        before = {name: archive.read(name) for name in archive.namelist()}
    with tempfile.TemporaryDirectory(prefix='wattbot-scope-check-') as temporary:
        baseline_file = Path(temporary) / 'scientific.py'
        baseline_file.write_bytes(before['wattbot/scientific.py'])
        specification = importlib.util.spec_from_file_location('wattbot._scope_baseline', baseline_file)
        baseline = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(baseline)
        if SYSTEM != baseline.SYSTEM:
            raise RuntimeError('Frozen native answer-head system prompt changed')
        for input_row in json.loads((source / 'inputs.json').read_text()):
            question = Question.from_dict(input_row)
            checkpoint = source / 'questions' / (question.id + '.json')
            if file_hash(checkpoint) != frozen[question.id]:
                raise RuntimeError('Historical paid proof changed')
            saved = json.loads(checkpoint.read_text())
            native_path = workspace_path(ROOT, saved['native_control_path'])
            if file_hash(native_path) != saved['native_control_sha256']:
                raise RuntimeError('Historical native control changed')
            native = json.loads(native_path.read_text())
            packets = native_packets(native, corpus)
            submission, errors, checked = replay(evaluate_proof, saved, question, native, packets)
            if submission != previous[question.id]['submission']:
                raise RuntimeError('Saved-output regression requires source review')
            if proof_prompt(question, packets) != baseline.proof_prompt(question, packets):
                raise RuntimeError('Frozen native evidence/request prompt changed')
            records.append({'id': question.id, 'submission_unchanged': True,
                            'native_prompt_unchanged': True, 'checked_proof': checked, 'errors': errors})
    ledger = ROOT / 'outputs/research/backbone_api_budget/global_budget.json'
    budget = SharedBudget.for_workspace(ROOT).receipt()
    if (file_hash(ledger) != preservation['canonical_ledger_sha256'] or
            file_hash(ROOT / 'Score.py') != preservation['scorer_sha256']):
        raise RuntimeError('Canonical ledger or scorer changed')
    protected_count = 0
    for record in json.loads((OUTPUT / 'file_manifest.before.json').read_text()):
        if record.get('protected_content_not_read'):
            metadata = (ROOT / record['path']).stat()
            if (metadata.st_size, metadata.st_mtime_ns) != (record['bytes'], record['mtime_ns']):
                raise RuntimeError('Protected evaluation metadata changed')
            protected_count += 1
    changes, delta = [], []
    with zipfile.ZipFile(snapshot, 'x', zipfile.ZIP_DEFLATED) as archive:
        for name, payload in sorted(before.items()):
            current = (ROOT / name).read_bytes()
            archive.writestr(name, current)
            if payload != current:
                changes.append(name)
                delta.extend(difflib.unified_diff(payload.decode().splitlines(keepends=True),
                    current.decode().splitlines(keepends=True), fromfile='before/' + name, tofile='after/' + name))
        archive.write(Path(__file__), str(Path(__file__).relative_to(ROOT)))
    with patch.open('x', encoding='utf-8') as stream:
        stream.writelines(delta)
    result = {'checked_at': datetime.now(timezone.utc).isoformat(),
        'original_source_packet': asdict(packet), 'original_source_proof': corrected,
        'previous_incorrect_label': selection['original_row_label'], 'corrected_label': binding['original_row_label'],
        'unsafe_bindings_blocked': blocks, 'saved_output_regression': records,
        'all_26_saved_submissions_and_native_prompts_unchanged': len(records) == 26,
        'protected_metadata_checked_without_reading_contents': protected_count,
        'source_changes': changes, 'source_after_sha256': file_hash(snapshot),
        'implementation_patch_sha256': file_hash(patch), 'budget': budget,
        'canonical_ledger_sha256_unchanged': True, 'scorer_sha256_unchanged': True,
        'new_paid_inference_calls': 0, 'new_official_accuracy_measurement': False,
        'gpu_allocated': False, 'indexes_rebuilt': 0,
        'windows_workers_stopped': 'not confirmed', 'paid_execution_authorized': False}
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ('original_source_packet', 'original_source_proof', 'saved_output_regression')}, indent=2))


if __name__ == '__main__':
    run()
