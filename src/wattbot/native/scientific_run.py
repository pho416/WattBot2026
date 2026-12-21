"""Portable, resumable answer-head experiment on frozen native evidence."""
from __future__ import annotations

from dataclasses import asdict
import ast
from decimal import Decimal
import json
from pathlib import Path
import time
import zipfile

from wattbot.generation.api_budget import ModelLimit, SharedBudget, execution_environment, safe_json, validate_replay_response
from wattbot.native.benchmark import eligible
from wattbot.common import digest, file_hash, workspace_path
from wattbot.contracts import ContractError, Question
from wattbot.corpus.store import Corpus
from wattbot.grounding.scientific import native_packets, refine
from wattbot.storage import run_lock, save


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def frozen_system(protocol_dir):
    with zipfile.ZipFile(protocol_dir / 'source_snapshot.zip') as archive:
        tree = ast.parse(archive.read('src/wattbot/grounding/scientific.py').decode())
    value = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                target.id == 'SYSTEM' for target in node.targets):
            value = ast.literal_eval(node.value)
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == 'SYSTEM':
            if not isinstance(node.op, ast.Add) or not isinstance(value, str):
                raise ContractError('Unsupported preserved system prompt construction')
            suffix = ast.literal_eval(node.value)
            if not isinstance(suffix, str):
                raise ContractError('Unsupported preserved system prompt suffix')
            value += suffix
    if isinstance(value, str) and value:
        return value
    raise ContractError('Preserved scientific system prompt unavailable')


def controls(root, protocol_dir):
    protocol = read(protocol_dir / 'protocol.json')
    records, paths, rows = {}, {}, []
    controls_directory = root / 'outputs/research/backbone_duel_20261114'
    for folder in (controls_directory, controls_directory / 'confirmation'):
        receipt = read(folder / 'input_receipt.json')
        inputs = read(folder / 'inputs.json')
        original = read(folder / 'protocol.json')
        if (receipt['protocol_sha256'] != file_hash(folder / 'protocol.json') or
                receipt['inputs_sha256'] != file_hash(folder / 'inputs.json') or
                receipt['inputs_digest'] != digest(inputs) or
                [row['id'] for row in inputs] != original['question_ids']):
            raise ContractError('Frozen native inputs changed')
        frozen = read(folder / 'prediction_freeze.json')
        hashes = {workspace_path(folder, path).resolve(): sha for path, sha in
                  frozen['predictions']['kohaku_source_native'].items()}
        for row in inputs:
            question = Question.from_dict(row)
            path = folder / 'live/kohaku_source_native/questions' / (question.id + '.json')
            if (question.id in records or file_hash(path) != hashes.get(path.resolve()) or
                    file_hash(path) != protocol['historical_source_hashes'].get(question.id)):
                raise ContractError('Frozen native prediction changed')
            record = read(path)
            if record.get('mock_inference') is not False:
                raise ContractError('Real native control required')
            records[question.id], paths[question.id] = record, path
            rows.append(asdict(question))
    allowed, _, _ = eligible(root)
    if ([row['id'] for row in rows] != protocol['question_ids'] or
            len(records) != len(rows) or not set(records) <= allowed or
            rows != read(protocol_dir / 'inputs.json') or
            file_hash(root / 'Score.py') != protocol['scorer_sha256']):
        raise ContractError('Prepared protocol or protected-data boundary changed')
    settings = protocol['scientific_settings']
    if (settings != {'structured_same_page_sources': False, 'targeted_recovery': False,
                     'max_proof_attempts': 2} or protocol.get('reuse_first_requests_from')):
        raise ContractError('This runner supports the frozen table-off answer-head experiment only')
    return protocol, [Question.from_dict(row) for row in rows], records, paths


class ProofCompletion:
    """Replay exact journaled responses in order before any new paid attempt."""

    def __init__(self, budget, limits, tag, question_id, *, max_calls=2, call_offset=0):
        self.budget, self.limits, self.tag, self.question_id = budget, limits, tag, question_id
        if type(max_calls) is not int or max_calls not in {1, 2, 3} or type(call_offset) is not int or call_offset < 0:
            raise ContractError('Invalid bounded proof call allocation')
        self.max_calls = max_calls
        self.count = call_offset
        self.calls = []

    def __call__(self, system, prompt):
        self.count += 1
        if self.count > self.max_calls:
            raise ContractError('Per-question proof attempt bound exceeded')
        kwargs = {'model': self.limits.model, 'messages': [
            {'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
            'temperature': 0, 'max_tokens': self.limits.max_output_tokens,
            'response_format': {'type': 'json_object'},
            'provider': {'max_price': {'request': '0'}}}
        body, _ = self.limits.request(kwargs)
        previous = [entry for entry in self.budget._read()['entries'] if
                    entry['candidate'] == self.tag and entry['question_id'] == self.question_id]
        if len(previous) > self.max_calls or any(entry['status'] != 'completed' for entry in previous):
            raise ContractError('Uncertain charge or excessive attempts; no retry permitted')
        replay = self.count <= len(previous)
        if replay:
            entry = previous[self.count - 1]
            if entry['request_hash'] != digest(body):
                raise ContractError('Journaled request changed; no duplicate charge permitted')
            request_path = self.budget.directory / f'request-{entry["number"]:04d}.json'
            if digest(read(request_path)) != entry['request_hash']:
                raise ContractError('Journaled request artifact changed')
            raw = read(self.budget.directory / f'response-{entry["number"]:04d}.json')
            validate_replay_response(entry, raw)
            if raw['choices'][0].get('finish_reason') != 'stop':
                raise ContractError('Journaled response artifact changed')
        else:
            raw = self.budget.call(self.tag, self.question_id, self.limits, kwargs,
                                   pricing_verified=True)
            entry = self.budget._read()['entries'][-1]
            if entry['request_hash'] != digest(body):
                raise ContractError('Unexpected concurrent writer')
        self.calls.append({'number': entry['number'], 'request_hash': entry['request_hash'],
            'response_id': raw['id'], 'response_sha256': file_hash(
                self.budget.directory / f'response-{entry["number"]:04d}.json'),
            'replayed': replay, 'actual_dollars': entry['actual_cost'],
            'api_seconds': entry['seconds'], 'provider': raw.get('provider'), 'model': raw.get('model')})
        return {'content': raw['choices'][0]['message']['content'], 'response_id': raw['id']}


def run(root, protocol_dir, output, authorization, ownership):
    protocol, questions, records, paths = controls(root, protocol_dir)
    output.mkdir(parents=True, exist_ok=True)
    budget = SharedBudget.for_workspace(root)
    budget.authorize_fidelity(authorization, protocol_dir / 'protocol.json')
    budget.authorize_single_writer(ownership)
    auth = read(authorization)
    provider = read(Path(auth['provider_receipt']))
    if (file_hash(Path(auth['provider_receipt'])) != auth['provider_receipt_sha256'] or
            provider.get('verified') is not True or provider.get('zero_request_fee_cap') != '0' or
            provider.get('limits') != protocol['limits']):
        raise ContractError('Verified provider contract required')
    limits = ModelLimit(**protocol['limits'])
    limits.validate()
    corpus = Corpus.load(root)
    tag = protocol['candidates'][1]
    protocol_hash = file_hash(protocol_dir / 'protocol.json')
    with run_lock(output):
        environment = execution_environment()
        save(output / 'execution_environment.json', environment)
        if not environment['key_available'] or not environment['http_worker']['key_available']:
            raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
        remaining_calls = sum(2 - len([entry for entry in budget._read()['entries'] if
            entry['candidate'] == tag and entry['question_id'] == question.id]) for question in questions)
        bound = ((Decimal(limits.max_request_bytes + 8192) * Decimal(limits.input_per_million) +
                  Decimal(limits.max_output_tokens) * Decimal(limits.output_per_million)) / 1000000)
        if bound * remaining_calls > Decimal(budget.receipt()['remaining_working_dollars']):
            raise ContractError('Full remaining experiment quota exceeds global allowance')
        (output / 'questions').mkdir(exist_ok=True)
        manifest_path = output / 'checkpoint_hashes.json'
        manifest = read(manifest_path) if manifest_path.exists() else {}
        for index, question in enumerate(questions, 1):
            path = output / 'questions' / (question.id + '.json')
            if path.exists():
                record = read(path)
                if (manifest.get(question.id) != file_hash(path) or
                        record['protocol_sha256'] != protocol_hash or
                        record['native_control_sha256'] != file_hash(paths[question.id])):
                    raise ContractError('Checkpoint identity changed; preserve and reconcile')
                continue
            save(output / 'progress.json', {'state': 'running', 'id': question.id,
                 'question': index, 'total': len(questions), 'budget': budget.receipt()})
            start = time.perf_counter()
            complete = ProofCompletion(budget, limits, tag, question.id)
            result = refine(question, records[question.id], native_packets(records[question.id], corpus),
                            complete, max_attempts=2, system=frozen_system(protocol_dir))
            result.update(native_control_path=str(paths[question.id].relative_to(root)),
                native_control_sha256=file_hash(paths[question.id]), protocol_sha256=protocol_hash,
                elapsed_seconds=time.perf_counter() - start, calls=complete.calls,
                elapsed_measurement_note='Includes exact replay processing when calls.replayed is true; API latency is recorded separately')
            save(path, safe_json(result))
            manifest[question.id] = file_hash(path)
            save(manifest_path, manifest)
            print(f'[{index}/{len(questions)}] {question.id}: {result["status"]}, {result["verification"]}', flush=True)
        freeze_path = output / 'prediction_freeze.json'
        if not freeze_path.exists():
            save(freeze_path, {'protocol_sha256': protocol_hash, 'predictions': manifest,
                              'budget': budget.receipt(), 'authorization_sha256': file_hash(authorization)})
        save(output / 'progress.json', {'state': 'complete', 'predictions': len(questions)})
    return {'completed': len(questions), 'budget': budget.receipt()}


def evaluate(root, protocol_dir, output):
    protocol, questions, native, _ = controls(root, protocol_dir)
    frozen = read(output / 'prediction_freeze.json')
    if (frozen['protocol_sha256'] != file_hash(protocol_dir / 'protocol.json') or
            set(frozen['predictions']) != set(protocol['question_ids']) or any(
                file_hash(output / 'questions' / (question_id + '.json')) != sha
                for question_id, sha in frozen['predictions'].items())):
        raise ContractError('Complete immutable prediction freeze required before grading')
    records = {question.id: read(output / 'questions' / (question.id + '.json')) for question in questions}
    import csv
    from wattbot.evaluation import grade_rows
    gold = []
    with (root / 'data/raw/train_QA.csv').open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['id'] in records:
                gold.append({key: row[key] for key in ('id', 'answer_value', 'answer_unit', 'ref_id')})
    scores = {name: grade_rows(root, gold, [record['submission'] for record in candidate.values()], candidate)
              for name, candidate in [('saved_native_control', native), ('checked_answer', records)]}
    old = {row['id']: row for row in scores['saved_native_control']['per_question']}
    new = {row['id']: row for row in scores['checked_answer']['per_question']}
    regressions = sorted(question_id for question_id in records if
                         old[question_id]['value_correct'] and not new[question_id]['value_correct'])
    calls = [call for record in records.values() for call in record['calls']]
    result = {'scores': scores, 'correctness_regressions': regressions,
        'retention_correctness_gate': not regressions and
            scores['checked_answer']['answer_correctness'] > scores['saved_native_control']['answer_correctness'],
        'source_review_required_before_promotion': True, 'independent_validation': False,
        'provider_variability': sorted({str(call['provider']) for call in calls}),
        'physical_calls': len(calls), 'actual_dollars': str(sum(
            (Decimal(call['actual_dollars']) for call in calls), Decimal(0))),
        'budget': SharedBudget.for_workspace(root).receipt()}
    target = output / 'evaluation.json'
    if target.exists():
        return read(target)
    save(target, result)
    return result
