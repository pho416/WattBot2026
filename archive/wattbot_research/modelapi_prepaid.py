"""User-authorized prepaid execution, independent of all historical USD allocations."""
import argparse
import asyncio
from dataclasses import asdict
from decimal import Decimal
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import time

from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError, Question
from wattbot_research.modelapi import MODEL, ModelAPIClient, ModelAPILimit, load_key
from wattbot_research.modelapi_budget import ModelAPIBudget
from wattbot_research.modelapi_submission import ModelAPISubmissionBot, production_entry, verify_preserved
from wattbot.native.production_run import configure_native_environment
from wattbot.native.scientific_run import read
from wattbot.storage import run_lock, save
from wattbot.submission.csv_export import prediction_row, validate_rows, write_submission
from wattbot.native.submission_run import current_worker_check, save_once

POLICY = 'user_authorized_prepaid_execution'


class PrepaidBudget(ModelAPIBudget):
    def __init__(self, directory, *, client=None, clock=time.time, sleeper=time.sleep):
        self.directory = Path(directory)
        self.path = self.directory / 'global_budget.json'
        self.authorization_path = self.directory / 'authorization.json'
        self.authorization = read(self.authorization_path)
        self.authorization_hash = file_hash(self.authorization_path)
        self.client, self.clock, self.sleeper = client or ModelAPIClient(), clock, sleeper
        auth = self.authorization
        if (auth.get('policy') != POLICY or auth.get('provider') != 'modelapi.vn' or
                auth.get('model') != MODEL or auth.get('confirmation_source') != 'explicit_user_confirmation' or
                auth.get('full_batch_authorized') is not True or
                auth.get('maximum_physical_calls_per_question') != 6 or
                auth.get('maximum_attempts_per_request') != 3 or
                auth.get('maximum_total_calls') != len(auth['question_ids']) * 6 + 1 or
                len(set(auth['question_ids'])) != len(auth['question_ids'])):
            raise ContractError('Explicit bounded prepaid execution authorization required')
        self.limits = ModelAPILimit(**auth['limits'])
        self.limits.validate()
        with self._locked():
            self._history()
            if not self.path.exists():
                save(self.path, {'schema': 1, 'policy': POLICY, 'provider': 'modelapi.vn',
                    'model': MODEL, 'authorization_sha256': self.authorization_hash,
                    'entries': [], 'not_before': 0, 'terminal_provider_error': None,
                    'usd_billing_ceiling_waived_by_user': True})
            data = self._read()
            for entry in data['entries']:
                if entry['status'] == 'reserved':
                    entry.update(status='uncertain', billing_unknown=True)
                    data['terminal_provider_error'] = 'Interrupted physical request; completion unknown; no automatic retry'
            save(self.path, data)

    def _history(self):
        selector = self.directory.parent.parent / 'active_provider.json'
        if selector.exists() and read(selector).get('provider') != 'modelapi.vn':
            raise ContractError('ModelAPI execution revoked by user; historical records retained')
        super()._history()
        for path, expected in self.authorization.get('execution_source_hashes', {}).items():
            if file_hash(Path(path)) != expected:
                raise ContractError('Prepaid execution source changed')

    def _read(self):
        data = read(self.path)
        if (data.get('policy') != POLICY or data.get('authorization_sha256') != self.authorization_hash or
                data.get('provider') != 'modelapi.vn' or data.get('model') != MODEL):
            raise ContractError('Prepaid journal authorization changed')
        for entry in data['entries']:
            if entry['status'] == 'completed' and file_hash(
                    self.directory / f'response-{entry["number"]:04d}.json') != entry['response_sha256']:
                raise ContractError('Completed prepaid response changed')
        return data

    def preflight(self):
        with self._locked():
            self._history()
            data = self._read()
            if data['terminal_provider_error'] or any(entry['status'] in {'reserved', 'uncertain'} for entry in data['entries']):
                raise ContractError(data['terminal_provider_error'] or 'Unknown request completion; no automatic retry')

    def receipt(self):
        with self._locked():
            data = self._read()
            usage = [entry.get('usage', {}) for entry in data['entries'] if entry['status'] == 'completed']
            return {'policy': POLICY, 'provider': 'modelapi.vn', 'model': MODEL,
                'physical_calls': len(data['entries']), 'completed_calls': len(usage),
                'reported_prompt_tokens': sum(item.get('prompt_tokens', 0) for item in usage if type(item.get('prompt_tokens')) is int),
                'reported_completion_tokens': sum(item.get('completion_tokens', 0) for item in usage if type(item.get('completion_tokens')) is int),
                'calls_missing_usage': sum(not item for item in usage),
                'actual_spending_usd': None, 'usd_ceiling_waived': True,
                'billing_unknown_attempts': [entry['number'] for entry in data['entries'] if entry.get('billing_unknown')],
                'not_before': data['not_before'], 'terminal_provider_error': data['terminal_provider_error']}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        body, estimate = limits.request(kwargs)
        observed, declared = asdict(limits), asdict(self.limits)
        observed['max_output_tokens'] = declared['max_output_tokens']
        if observed != declared or limits.max_output_tokens > self.limits.max_output_tokens:
            raise ContractError('Prepaid model/request bounds changed')
        with self._locked():
            self._history()
            data = self._read()
            probe = question_id == '__transport_probe__' and candidate == 'modelapi_transport_probe'
            if not probe and (question_id not in self.authorization['question_ids'] or
                    candidate not in self.authorization['permitted_candidates']):
                raise ContractError('Question/candidate outside authorized prepaid scope')
            while True:
                if data['terminal_provider_error'] or any(entry['status'] in {'reserved', 'uncertain'} for entry in data['entries']):
                    raise ContractError(data['terminal_provider_error'] or 'Unknown request completion; no automatic retry')
                previous = [entry for entry in data['entries'] if entry['question_id'] == question_id]
                same = [entry for entry in previous if entry['request_hash'] == digest(body)]
                if (len(previous) >= (1 if probe else 6) or len(same) >= 3 or
                        len(data['entries']) >= self.authorization['maximum_total_calls']):
                    raise ContractError('Prepaid physical request ceiling exceeded; history retained')
                if self.clock() < data['not_before']:
                    self.sleeper(data['not_before'] - self.clock())
                number = len(data['entries']) + 1
                entry = {'number': number, 'candidate': candidate, 'question_id': question_id,
                    'provider': 'modelapi.vn', 'requested_model': MODEL, 'status': 'reserved',
                    'billing_unknown': True, 'request_hash': digest(body), 'started_at': self.clock(),
                    'scenario_reservation_usd_unverified': str(estimate)}
                save(self.directory / f'request-{number:04d}.json', body)
                data['entries'].append(entry)
                save(self.path, data)
                started = time.monotonic()
                retry = False
                try:
                    response = self.client._request('/v1/chat/completions', body=body, deadline=limits.deadline_seconds)
                    save(self.directory / f'response-{number:04d}.json', response)
                    if (not response.get('id') or not isinstance(response.get('choices'), list) or
                            not response['choices'] or not isinstance(response.get('usage', {}), dict)):
                        raise ContractError('Invalid prepaid chat response; preserved, no automatic retry')
                    entry.update(status='completed', usage=response.get('usage', {}),
                        returned_model=response.get('model'), response_sha256=file_hash(
                            self.directory / f'response-{number:04d}.json'), actual_cost=str(estimate),
                        cost_basis='unverified_scenario_only_not_actual_usd')
                except BaseException as error:
                    status = getattr(error, 'http_status', None)
                    raw = getattr(error, 'raw_response', '')
                    entry.update(status='uncertain', http_status=status, error_type=type(error).__name__)
                    save(self.directory / f'error-{number:04d}.json', {'http_status': status,
                        'raw_response': raw, 'headers': getattr(error, 'headers', {})})
                    try:
                        rejection = json.loads(raw)
                    except (ValueError, TypeError):
                        rejection = {}
                    if (status == 429 and isinstance(rejection, dict) and 'error' in rejection and
                            not any(field in rejection for field in ('id', 'usage', 'choices'))):
                        entry['status'] = 'rate_limited'
                        delay_value = getattr(error, 'headers', {}).get('retry-after', '180')
                        try:
                            delay = float(delay_value)
                            if not 0 <= delay < float('inf'):
                                raise ValueError()
                        except (ValueError, TypeError):
                            try:
                                delay = max(0, parsedate_to_datetime(delay_value).timestamp() - self.clock())
                            except (ValueError, TypeError, OverflowError):
                                delay = 180
                        delay = max(delay, min(900, 180 * 2 ** len(same))) + 5
                        data['not_before'] = self.clock() + delay
                        entry['retry_after_seconds'] = delay
                        retry = not probe and len(same) < 2 and len(previous) < 5
                    if not retry:
                        data['terminal_provider_error'] = f'Provider failure HTTP {status}; {type(error).__name__}; no automatic fallback'
                        raise
                finally:
                    entry['seconds'] = time.monotonic() - started
                    save(self.path, data)
                if not retry:
                    return response


class PrepaidBot(ModelAPISubmissionBot):
    async def answer(self, question):
        result = await super().answer(question)
        result['scenario_dollars_unverified'] = result['actual_dollars']
        result['actual_dollars'] = None
        result['inference_provenance'].update(policy=POLICY, total_accounted_usd=None,
            cost_basis='unverified_scenario_only_not_actual_usd',
            authorization_sha256=self.budget.authorization_hash)
        return result


def scope_path(root):
    return Path(root) / 'outputs/submission/trial_01/modelapi/prepaid'


def check_prediction(original, result, target, budget, protocol, fields, metadata):
    identifier = original['id']
    if identifier in budget.authorization['original_checkpoint_hashes']:
        if file_hash(target) != budget.authorization['original_checkpoint_hashes'][identifier]:
            raise ContractError('Original OpenRouter checkpoint changed')
    else:
        provenance = result.get('inference_provenance', {})
        if (provenance.get('transport_provider') != 'modelapi.vn' or
                provenance.get('requested_model') != MODEL or
                provenance.get('authorization_sha256') != budget.authorization_hash or
                provenance.get('accounting_scope') != str(budget.directory) or
                result.get('protocol_sha256') != budget.authorization['original_protocol_sha256']):
            raise ContractError('New prepaid checkpoint provenance changed; no regeneration')
    row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
    validate_rows(fields, [row], [original], metadata, expected_rows=1)
    return row


def export(root, budget, protocol, fields, originals, metadata):
    trial = Path(root) / 'outputs/submission/trial_01'
    rows, manifest = [], {}
    for original in originals:
        target = trial / 'questions' / (original['id'] + '.json')
        result = read(target)
        rows.append(check_prediction(original, result, target, budget, protocol, fields, metadata))
        manifest[original['id']] = {'checkpoint_sha256': file_hash(target),
            'provider': 'openrouter.ai' if original['id'] in budget.authorization['original_checkpoint_hashes'] else 'modelapi.vn',
            'model': protocol['limits']['model'] if original['id'] in budget.authorization['original_checkpoint_hashes'] else MODEL,
            'inference_provenance': result.get('inference_provenance')}
    validation = validate_rows(fields, rows, originals, metadata)
    if load_key() in json.dumps(rows, ensure_ascii=False):
        raise ContractError('ModelAPI credential detected in final CSV data')
    files = {}
    for path in (Path(root) / 'submission.csv', Path(root) / 'outputs/submission/wattbot_trial_01.csv'):
        files[str(path)] = {'sha256': write_submission(path, fields, rows), 'bytes': path.stat().st_size}
    save_once(budget.directory / 'prediction_freeze.json', manifest)
    save(budget.directory / 'csv_validation.json', dict(validation, files=files,
        accounting=budget.receipt(), kaggle_status='manual_upload_only'))
    return files


async def run(root, *, pilot_only=False):
    root = Path(root).resolve()
    trial = root / 'outputs/submission/trial_01'
    scope = scope_path(root)
    current_worker_check()
    with run_lock(trial):
        budget = PrepaidBudget(scope)
        protocol, fields, originals, metadata = verify_preserved(root, trial, budget.authorization)
        budget.preflight()
        if not (scope / 'post_success.json').exists():
            raise ContractError('Successful real POST required before question inference')
        configure_native_environment(root)
        bot = production_entry(root, trial / 'modelapi', approved_budget=budget, bot_class=PrepaidBot)
        hashes = read(scope / 'checkpoint_hashes.json') if (scope / 'checkpoint_hashes.json').exists() else dict(budget.authorization['original_checkpoint_hashes'])
        identifiers = ['q147'] if pilot_only else ['q147'] + [row['id'] for row in originals if row['id'] != 'q147']
        try:
            for identifier in identifiers:
                original = next(row for row in originals if row['id'] == identifier)
                target = trial / 'questions' / (identifier + '.json')
                if target.exists():
                    if identifier in hashes and file_hash(target) != hashes[identifier]:
                        raise ContractError('Completed checkpoint hash changed')
                    result = read(target)
                else:
                    save(scope / 'progress.json', {'state': 'running', 'id': identifier,
                        'completed': len(hashes), 'total': 317, 'accounting': budget.receipt()})
                    result = await bot.answer(Question.from_dict({name: original[name] for name in ('id', 'question', 'answer_unit')}))
                    result['protocol_sha256'] = budget.authorization['original_protocol_sha256']
                    check_prediction(original, result, target, budget, protocol, fields, metadata)
                    save_once(target, result)
                check_prediction(original, result, target, budget, protocol, fields, metadata)
                hashes[identifier] = file_hash(target)
                save(scope / 'checkpoint_hashes.json', hashes)
                print(f'{len(hashes)}/317 {identifier}: {result["status"]}', flush=True)
                if identifier == 'q147':
                    save_once(scope / 'q147_success.json', {'checkpoint_sha256': file_hash(target),
                        'csv_contract_validated': True, 'semantic_correctness_measured': False})
            files = None if pilot_only else export(root, budget, protocol, fields, originals, metadata)
            save(scope / 'progress.json', {'state': 'pilot_complete' if pilot_only else 'complete',
                'completed': len(hashes), 'total': 317, 'files': files, 'accounting': budget.receipt()})
        except BaseException as error:
            save(scope / 'progress.json', {'state': 'blocked', 'completed': len(hashes), 'total': 317,
                'error_type': type(error).__name__, 'error': str(error), 'accounting': budget.receipt()})
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['probe', 'pilot', 'run', 'export'])
    parser.add_argument('--root', type=Path, default=Path.cwd())
    options = parser.parse_args()
    root = options.root.resolve()
    scope = scope_path(root)
    if options.action == 'probe':
        current_worker_check()
        with run_lock(root / 'outputs/submission/trial_01'):
            budget = PrepaidBudget(scope)
            if (scope / 'post_success.json').exists():
                print('Existing POST success preserved; no duplicate request')
                return
            response = budget.call('modelapi_transport_probe', '__transport_probe__', budget.limits,
                {'model': MODEL, 'messages': [{'role': 'user', 'content': 'Reply OK.'}], 'max_tokens': 32})
            save_once(scope / 'post_success.json', {'response_id': response['id'],
                'response_sha256': file_hash(scope / 'response-0001.json'), 'http_status': 200})
            print('Real ModelAPI POST succeeded', flush=True)
    elif options.action == 'export':
        with run_lock(root / 'outputs/submission/trial_01'):
            budget = PrepaidBudget(scope)
            protocol, fields, originals, metadata = verify_preserved(root, root / 'outputs/submission/trial_01', budget.authorization)
            print(export(root, budget, protocol, fields, originals, metadata))
    else:
        asyncio.run(run(root, pilot_only=options.action == 'pilot'))


if __name__ == '__main__':
    main()
