"""Same-model OpenRouter recovery using the original allocation and a circuit breaker."""
import argparse
import asyncio
from decimal import Decimal
from functools import partial
import json
import os
from pathlib import Path
import time

from dotenv import dotenv_values

from wattbot.generation.api_budget import ModelLimit, money
from wattbot.common import file_hash, load_metadata
from wattbot.contracts import ContractError, Question
from wattbot.credentials import validate_credential_file
from wattbot.native.production_run import configure_native_environment
from wattbot.native.scientific_run import read
from wattbot.storage import run_lock, save
from wattbot.generation.submission_budget import ReplayBudgetView, SubmissionBudget, submission_transport
from wattbot.submission.csv_export import load_test, prediction_row, validate_rows
from wattbot.native.submission_run import SubmissionKohakuWattBot, SubmissionNativeBudget, current_worker_check, export, save_once, verify_sources


class WaferLimit(ModelLimit):
    def request(self, kwargs):
        body, reserve = super().request(kwargs)
        old_size = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
        body['provider']['only'] = ['wafer']
        # request_json serializes with json.dumps(body).encode('utf-8'), whose
        # default ensure_ascii=True can expand non-ASCII text. Bound and reserve
        # against the exact transport representation, not only UTF-8 source text.
        source_size = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
        wire_size = len(json.dumps(body).encode('utf-8'))
        new_size = max(source_size, wire_size)
        if new_size > self.max_request_bytes or new_size + 8192 + body['max_tokens'] > self.context_tokens:
            raise ContractError('Pinned route exceeds conservative context/byte bounds')
        return body, reserve + Decimal(new_size - old_size) * money(self.input_per_million) / 1000000


class CircuitBudget(SubmissionBudget):
    def __init__(self, root, authorization, route):
        self.route_path = Path(route)
        self.route_hash = file_hash(self.route_path)
        self.route = read(self.route_path)
        self.circuit_path = self.route_path.parent / 'circuit.json'
        super().__init__(root, authorization)

    def call(self, candidate, question_id, limits, kwargs, **options):
        self._require_fidelity()
        self._require_single_writer()
        if file_hash(self.route_path) != self.route_hash or not isinstance(limits, WaferLimit):
            raise ContractError('Pinned OpenRouter route changed')
        if read(self.route_path.parent.parent / 'active_provider.json')['provider'] != 'openrouter.ai':
            raise ContractError('OpenRouter is not the active authorized provider')
        if self.circuit_path.exists():
            circuit = read(self.circuit_path)
            if circuit.get('terminal') or time.time() < circuit['not_before']:
                raise ContractError('OpenRouter circuit open; no additional paid retry')
        body, reservation = limits.request(kwargs)
        with self._locked():
            data = self._read()
            new_exposure = self.charged(data) - money(self.route['baseline_guarded_exposure'])
            if new_exposure + reservation > money(self.route['available_new_account_exposure']):
                raise ContractError('Current account credit exhausted after historical holds and reserves')
            before = len(data['entries'])
        try:
            response = super().call(candidate, question_id, limits, kwargs,
                pricing_verified=True, transport=partial(submission_transport, directory=self.directory))
            if response.get('provider') != 'Wafer':
                raise ContractError('Response did not confirm the pinned Wafer provider')
            return response
        except BaseException as error:
            with self._locked():
                data = self._read()
                if len(data['entries']) > before and data['entries'][-1]['status'] == 'failed':
                    try:
                        self._hold_timeout(data, len(data['entries']))
                        save(self.path, data)
                    except ContractError:
                        pass
                latest = data['entries'][-1] if len(data['entries']) > before else None
                rate_limited = latest is not None and latest['status'] == 'rate_limited'
                not_before = time.time() + 900
                if rate_limited:
                    review = read(self.directory / f'rate-limit-review-{latest["number"]:04d}.json')
                    not_before = max(not_before, review['not_before'])
                save(self.circuit_path, {'state': 'open', 'not_before': not_before,
                    'terminal': not rate_limited, 'question_id': question_id,
                    'request_number': latest['number'] if latest else None,
                    'error_type': type(error).__name__, 'automatic_retries': 0,
                    'liabilities_retained': True})
            raise


def load_openrouter(root):
    path = Path(root) / '.env.openrouter'
    validate_credential_file(path)
    key = dotenv_values(path).get('OPENROUTER_API_KEY')
    if not key:
        raise ContractError('OpenRouter credential missing')
    os.environ['OPENROUTER_API_KEY'] = key


async def run(root, *, health_only=False):
    root = Path(root).resolve()
    trial = root / 'outputs/submission/trial_01'
    output = trial / 'openrouter_return'
    if not health_only and not (output / 'health_success.json').exists():
        raise ContractError('Real same-route health checkpoint required before independent batch')
    current_worker_check()
    load_openrouter(root)
    protocol = read(trial / 'protocol.json')
    verify_sources(protocol)
    fields, originals = load_test(root)
    if [row['id'] for row in originals] != protocol['question_ids']:
        raise ContractError('Original question order changed')
    preserved = read(trial / 'confirmed_429_preservation.json')['verified_predictions']
    if any(file_hash(trial / 'questions' / (identifier + '.json')) != sha for identifier, sha in preserved.items()):
        raise ContractError('Original completed prediction changed')
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    budget = CircuitBudget(root, trial / 'allocation_authorization.json', output / 'route.json')
    budget.authorize_fidelity(trial / 'live_authorization.json', trial / 'protocol.json')
    budget.authorize_single_writer(root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')
    configure_native_environment(root)
    limits = WaferLimit(**protocol['limits'])
    bot = SubmissionKohakuWattBot(root, Path(protocol['reference']), Path(protocol['index']),
        ReplayBudgetView(budget), limits, Path(protocol['policy']),
        native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'])
    bot.native_budget = SubmissionNativeBudget(bot.budget, protocol['native_tag'])
    hashes = read(trial / 'checkpoint_hashes.json') if (trial / 'checkpoint_hashes.json').exists() else dict(preserved)
    deferred = []
    with run_lock(trial):
        try:
            for original in originals:
                identifier = original['id']
                target = trial / 'questions' / (identifier + '.json')
                if health_only and identifier != 'q147':
                    continue
                if not target.exists():
                    history = [entry for entry in budget._read()['entries'] if entry['question_id'] == identifier]
                    if len(history) >= 8:
                        deferred.append(identifier)
                        continue
                    if any(entry['status'] != 'completed' for entry in history):
                        deferred.append(identifier)
                        continue
                    save(output / 'progress.json', {'state': 'running', 'id': identifier,
                        'completed': len(hashes), 'total': 317, 'deferred': deferred, 'budget': budget.receipt()})
                    result = await bot.answer(Question.from_dict({name: original[name] for name in ('id', 'question', 'answer_unit')}))
                    result['protocol_sha256'] = file_hash(trial / 'protocol.json')
                    result['inference_provenance'] = {'provider': 'openrouter.ai', 'serving_provider': 'Wafer',
                        'model': limits.model, 'route_sha256': file_hash(output / 'route.json'),
                        'accounting_scope': str(budget.directory), 'original_architecture_unchanged': True}
                    row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
                    validate_rows(fields, [row], [original], metadata, expected_rows=1)
                    save_once(target, result)
                else:
                    if identifier in hashes and file_hash(target) != hashes[identifier]:
                        raise ContractError('Completed checkpoint changed; no regeneration')
                    result = read(target)
                    if result.get('protocol_sha256') not in [file_hash(trial / 'protocol.json')] + protocol.get('compatible_prior_protocols', []):
                        raise ContractError('Existing checkpoint has incompatible protocol')
                    row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
                    validate_rows(fields, [row], [original], metadata, expected_rows=1)
                hashes[identifier] = file_hash(target)
                save(trial / 'checkpoint_hashes.json', hashes)
                print(f'{len(hashes)}/317 {identifier}: {result["status"]}', flush=True)
            if health_only:
                if not (trial / 'questions/q147.json').exists():
                    raise ContractError('Health question deferred; provider not validated')
                save_once(output / 'health_success.json', {'question_id': 'q147',
                    'checkpoint_sha256': file_hash(trial / 'questions/q147.json'), 'budget': budget.receipt()})
            elif len(hashes) == 317:
                save_once(trial / 'prediction_freeze.json', {'protocol_sha256': file_hash(trial / 'protocol.json'),
                    'predictions': hashes, 'budget': budget.receipt()})
                export(root, trial)
            save(output / 'progress.json', {'state': 'health_complete' if health_only else ('complete' if len(hashes) == 317 else 'deferred_questions'),
                'completed': len(hashes), 'total': 317, 'deferred': deferred, 'budget': budget.receipt()})
        except BaseException as error:
            save(output / 'progress.json', {'state': 'blocked', 'completed': len(hashes), 'total': 317,
                'error_type': type(error).__name__, 'error': str(error), 'deferred': deferred, 'budget': budget.receipt()})
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['health', 'run'])
    parser.add_argument('--root', type=Path, default=Path.cwd())
    options = parser.parse_args()
    asyncio.run(run(options.root, health_only=options.action == 'health'))


if __name__ == '__main__':
    main()
