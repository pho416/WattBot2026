"""Independent ModelAPI pilot reservations; unknown billing always blocks dispatch."""
from contextlib import contextmanager
from dataclasses import asdict
from decimal import Decimal
from email.utils import parsedate_to_datetime
import fcntl
import json
from pathlib import Path
import threading
import time

from wattbot.generation.api_budget import money
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot_research.modelapi import MODEL, ModelAPIClient, ModelAPILimit
from wattbot.storage import save


class ModelAPIBudget:
    _mutex = threading.RLock()

    def __init__(self, directory, *, client=None, clock=time.time):
        self.directory = Path(directory)
        self.path = self.directory / 'global_budget.json'
        self.authorization_path = self.directory / 'authorization.json'
        self.authorization = json.loads(self.authorization_path.read_text())
        self.authorization_hash = file_hash(self.authorization_path)
        self.client = client or ModelAPIClient()
        self.clock = clock
        auth = self.authorization
        if (auth.get('confirmation_source') != 'explicit_user_confirmation' or
                auth.get('provider') != 'modelapi.vn' or auth.get('model') != MODEL or
                auth.get('question_ids') != ['q147', 'q152'] or
                auth.get('full_batch_authorized') is not False or
                money(auth['hard_cap']) != Decimal('10') or
                money(auth['working_cap']) != Decimal('9') or money(auth['reserve']) != Decimal('1') or
                auth.get('maximum_physical_calls_per_question') != 6 or
                auth.get('maximum_unknown_attempts_per_question') != 1):
            raise ContractError('Explicit bounded ModelAPI pilot authorization required')
        self.limits = ModelAPILimit(**auth['limits'])
        self.limits.validate()
        with self._locked():
            self._history()
            if not self.path.exists():
                save(self.path, {'schema': 1, 'provider': 'modelapi.vn', 'model': MODEL,
                    'authorization_sha256': self.authorization_hash, 'entries': [],
                    'not_before': 0, 'hard_cap': '10.00', 'working_cap': '9.00',
                    'reserve': '1.00', 'cost_basis': 'full_request_upper_bound_not_actual_invoice'})
            data = self._read()
            changed = False
            for entry in data['entries']:
                if entry['status'] == 'reserved':
                    entry.update(status='uncertain', unresolved=True,
                        error='Interrupted request: billing/completion unknown; reservation retained')
                    changed = True
            if changed:
                save(self.path, data)

    @contextmanager
    def _locked(self):
        with self._mutex:
            with (self.directory / '.financial.lock').open('a') as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise ContractError('Another ModelAPI financial writer is active') from None
                try:
                    yield
                finally:
                    fcntl.flock(handle, fcntl.LOCK_UN)

    def _history(self):
        if file_hash(self.authorization_path) != self.authorization_hash:
            raise ContractError('ModelAPI authorization changed')
        for path, expected in self.authorization['historical_openrouter_ledger_hashes'].items():
            if file_hash(Path(path)) != expected:
                raise ContractError('Historical OpenRouter ledger changed; reconcile independently')

    def _read(self):
        data = json.loads(self.path.read_text())
        if (data.get('authorization_sha256') != self.authorization_hash or
                data.get('provider') != 'modelapi.vn' or data.get('model') != MODEL or
                data.get('working_cap') != '9.00' or data.get('hard_cap') != '10.00'):
            raise ContractError('ModelAPI journal scope/cap changed')
        for entry in data['entries']:
            if entry['status'] == 'completed':
                path = self.directory / f'response-{entry["number"]:04d}.json'
                if file_hash(path) != entry['response_sha256']:
                    raise ContractError('Completed ModelAPI response changed')
        return data

    def _finance(self):
        path = self.directory / 'billing_contract.json'
        if not path.exists():
            raise ContractError('MODELAPI_BILLING_BOUND_UNVERIFIED: account-effective price, credit conversion, available balance and enforced total-output bound required')
        contract = json.loads(path.read_text())
        required = ('effective_price_ceiling_verified', 'credit_conversion_verified',
            'available_balance_verified', 'max_tokens_includes_reasoning_verified',
            'text_input_bound_verified', 'zero_other_fees_verified')
        if (contract.get('provider') != 'modelapi.vn' or contract.get('model') != MODEL or
                contract.get('verification_source') not in {'authenticated_provider_receipt', 'user_supplied_provider_dashboard'} or
                any(contract.get(field) is not True for field in required) or
                not contract.get('evidence_hashes') or
                any(file_hash(Path(name)) != sha for name, sha in contract['evidence_hashes'].items()) or
                self.clock() >= money(contract['valid_until_epoch']) or
                money(contract['available_balance_usd_lower_bound']) < Decimal('9') or
                money(contract['input_usd_per_million_upper_bound']) > money(self.limits.input_per_million) or
                money(contract['output_usd_per_million_upper_bound']) > money(self.limits.output_per_million)):
            raise ContractError('MODELAPI_BILLING_BOUND_UNVERIFIED: supplied billing evidence insufficient or expired')
        return file_hash(path)

    def preflight(self):
        with self._locked():
            self._history()
            evidence = self._finance()
            data = self._read()
            if any(entry.get('unresolved') or entry['status'] == 'reserved' for entry in data['entries']):
                raise ContractError('ModelAPI unresolved liabilities require provider reconciliation')
            if self.clock() < data['not_before']:
                raise ContractError(f'ModelAPI provider cooldown until {data["not_before"]}; no rapid retry')
            return evidence

    def receipt(self):
        with self._locked():
            data = self._read()
            exposure = sum((money(entry['reservation_dollars']) for entry in data['entries']), Decimal(0))
            return {'provider': 'modelapi.vn', 'model': MODEL, 'hard_cap': '10.00',
                'working_cap': '9.00', 'reserve': '1.00', 'new_api_calls': len(data['entries']),
                'conservative_exposure_usd': str(exposure), 'actual_spending_usd': '0' if not data['entries'] else None,
                'remaining_operational_usd': str(max(Decimal(0), Decimal('9') - exposure)),
                'remaining_total_usd': str(max(Decimal(0), Decimal('10') - exposure)),
                'unresolved_requests': [entry['number'] for entry in data['entries'] if entry.get('unresolved')],
                'not_before': data['not_before'], 'cost_basis': data['cost_basis']}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False):
        with self._locked():
            self._history()
            evidence = self._finance()
            data = self._read()
            if question_id not in self.authorization['question_ids'] or candidate not in self.authorization['permitted_candidates']:
                raise ContractError('Question/candidate outside authorized ModelAPI pilot')
            declared = asdict(self.limits)
            observed = asdict(limits)
            observed['max_output_tokens'] = declared['max_output_tokens']
            if observed != declared or limits.max_output_tokens > self.limits.max_output_tokens:
                raise ContractError('ModelAPI limit/price contract changed')
            if any(entry.get('unresolved') or entry['status'] == 'reserved' for entry in data['entries']):
                raise ContractError('ModelAPI unresolved liabilities require provider reconciliation')
            if self.clock() < data['not_before']:
                raise ContractError('ModelAPI provider cooldown; no rapid retry')
            if question_id == 'q152':
                success_path = self.directory / 'q147_success.json'
                if not success_path.exists():
                    raise ContractError('q147 must pass end-to-end validation before q152')
                success = json.loads(success_path.read_text())
                if (success.get('question_id') != 'q147' or success.get('status') != 'answer' or
                        success.get('csv_contract_validated') is not True or
                        file_hash(Path(success['checkpoint_path'])) != success['checkpoint_sha256']):
                    raise ContractError('q147 checkpoint validation changed')
            previous = [entry for entry in data['entries'] if entry['question_id'] == question_id]
            if len(previous) >= 6:
                raise ContractError('ModelAPI physical attempt ceiling; history retained')
            body, reserve = limits.request(kwargs)
            exposure = sum((money(entry['reservation_dollars']) for entry in data['entries']), Decimal(0))
            if exposure + reserve > Decimal('9'):
                raise ContractError('ModelAPI operational cap would be exceeded; $1 reserve untouched')
            number = len(data['entries']) + 1
            entry = {'number': number, 'candidate': candidate, 'question_id': question_id,
                'provider': 'modelapi.vn', 'model': MODEL, 'status': 'reserved', 'unresolved': True,
                'request_hash': digest(body), 'reservation_dollars': str(reserve),
                'billing_contract_sha256': evidence, 'started_at': self.clock()}
            save(self.directory / f'request-{number:04d}.json', body)
            data['entries'].append(entry)
            save(self.path, data)
            started = time.monotonic()
            try:
                response = self.client._request('/v1/chat/completions', body=body, deadline=limits.deadline_seconds)
                save(self.directory / f'response-{number:04d}.json', response)
                usage = response.get('usage', {})
                if (not response.get('id') or response.get('model') != MODEL or
                        not isinstance(response.get('choices'), list) or not response['choices'] or
                        any(type(usage.get(name)) is not int or usage[name] < 0 for name in ('prompt_tokens', 'completion_tokens')) or
                        usage['completion_tokens'] > body['max_tokens'] or
                        usage['prompt_tokens'] > len(json.dumps(body, ensure_ascii=False).encode()) + 8192):
                    raise ContractError('ModelAPI response/usage outside verified billing contract')
                entry.update(status='completed', unresolved=False, usage=usage,
                    actual_cost=str(reserve), cost_basis='conservative_full_reservation_not_invoice',
                    response_sha256=file_hash(self.directory / f'response-{number:04d}.json'))
            except BaseException as error:
                status = getattr(error, 'http_status', None)
                entry.update(status='rate_limited' if status == 429 else 'uncertain',
                    error_type=type(error).__name__, http_status=status, unresolved=True)
                raw = getattr(error, 'raw_response', '')
                if raw:
                    save(self.directory / f'error-{number:04d}.json', {'raw_response': raw})
                if status == 429:
                    headers = getattr(error, 'headers', {})
                    retry = headers.get('retry-after', '180')
                    try:
                        delay = float(money(retry))
                    except ContractError:
                        try:
                            delay = max(0, parsedate_to_datetime(retry).timestamp() - self.clock())
                        except (ValueError, TypeError, OverflowError):
                            delay = 180
                    delay = max(delay, min(900, 180 * 2 ** len(previous))) + 5
                    data['not_before'] = self.clock() + delay
                    entry.update(retry_after_seconds=delay, retry_headers=headers)
                raise
            finally:
                entry['seconds'] = time.monotonic() - started
                save(self.path, data)
            return response
