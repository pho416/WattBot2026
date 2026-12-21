"""A separately authorized trial allocation using the canonical transport and lock."""
from contextlib import contextmanager
from decimal import Decimal
from email.utils import parsedate_to_datetime
from functools import partial
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

from wattbot.generation.api_budget import SharedBudget, money
from wattbot.common import digest, file_hash
from wattbot.contracts import ContractError
from wattbot.generation.llm_io import NoRedirect, TransportError, openrouter_headers, redact, request_json
from wattbot.storage import run_lock, save
from wattbot.generation.transport import ENDPOINT, bounded_call


def rate_limit_details(error, headers=None, received_at=None):
    if error.get('http_status') != 429:
        return None
    try:
        raw = json.loads(error.get('raw_response', ''))
        if (not isinstance(raw, dict) or not isinstance(raw.get('error'), dict) or
                raw['error'].get('code') != 429 or
                any(field in raw for field in ('choices', 'usage', 'id'))):
            return None
        metadata = raw['error'].get('metadata', {})
        if not isinstance(metadata, dict):
            return None
        received_at = time.time() if received_at is None else received_at
        values = [metadata.get('retry_after_seconds')]
        for source in (headers or {}, metadata.get('headers', {})):
            if isinstance(source, dict):
                values.extend(value for name, value in source.items() if name.casefold() == 'retry-after')
        delays = [30]
        for value in values:
            if value is None:
                continue
            try:
                delay = int(str(value))
            except ValueError:
                try:
                    delay = parsedate_to_datetime(str(value)).timestamp() - received_at
                except (ValueError, TypeError, OverflowError):
                    continue
            delays.append(max(0, delay))
        return {'provider': metadata.get('provider_name'),
            'provider_error_code': metadata.get('provider_error_code'),
            'retry_after_seconds': max(delays)}
    except (ValueError, TypeError, AttributeError):
        return None


def submission_http_worker(connection, body, socket_timeout, directory=None):
    key = os.environ['OPENROUTER_API_KEY']
    captured = {}
    opener = urllib.request.build_opener(NoRedirect()).open
    def open_once(request, timeout):
        try:
            return opener(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            if error.headers and error.headers.get('Retry-After') is not None:
                captured['Retry-After'] = redact(error.headers['Retry-After'], key)
            raise
    try:
        connection.send({'response': request_json(ENDPOINT, body, key, 120,
            headers=openrouter_headers(), opener=open_once)})
    except Exception as error:
        if captured and directory is not None:
            directory = Path(directory)
            ledger = json.loads((directory / 'global_budget.json').read_text())
            entry = ledger['entries'][-1]
            if entry['status'] != 'reserved' or entry['request_hash'] != digest(body):
                raise ContractError('HTTP retry header does not match the reserved request') from None
            save(directory / f'retry-headers-{entry["number"]:04d}.json',
                {'request_hash': digest(body), 'headers': captured, 'received_at': time.time()})
        connection.send({'error': str(error).replace(key, '[REDACTED]'),
            'http_status': getattr(error, 'http_status', None),
            'raw_response': getattr(error, 'raw_response', '')})
    finally:
        connection.close()


def submission_transport(body, deadline, directory=None):
    if deadline != 120:
        raise ContractError('Submission socket/wall deadlines require the frozen 120-second bound')
    try:
        worker = partial(submission_http_worker, directory=directory)
        return bounded_call(body, deadline, worker=worker)
    except TimeoutError as error:
        raise TransportError(str(error)) from None


class ReplayBudgetView:
    """Successful logical-call replay only; financial dispatch always sees all holds."""

    def __init__(self, budget):
        self.budget = budget

    def __getattr__(self, name):
        return getattr(self.budget, name)

    def _read(self):
        data = self.budget._read()
        return dict(data, entries=[entry for entry in data['entries'] if entry['status'] not in {'uncertain', 'incomplete', 'rate_limited'}])


class SubmissionBudget(SharedBudget):
    hard_cap = Decimal('4.00')
    working_cap = Decimal('3.60')
    maximum_physical_calls_per_question = 8
    maximum_unknown_attempts_per_question = 4

    def __init__(self, root, authorization):
        self.workspace_root = Path(root).resolve()
        self.canonical = self.workspace_root / 'outputs/research/backbone_api_budget'
        self.authorization = Path(authorization).resolve()
        self.authorization_sha256 = file_hash(self.authorization)
        approval = json.loads(self.authorization.read_text())
        if (approval.get('allocation') != 'submission_trial_01' or
                approval.get('confirmation_source') != 'explicit_user_confirmation' or
                approval.get('workspace') != str(self.workspace_root) or
                money(approval.get('hard_cap')) != self.hard_cap or
                money(approval.get('working_cap')) != self.working_cap or
                approval.get('task') != 'unlabeled_kaggle_submission' or
                approval.get('competition') != 'WattBot2026' or
                approval.get('maximum_kaggle_submissions') != 1 or
                not approval.get('confirmation') or not approval.get('question_ids') or
                not approval.get('permitted_candidates')):
            raise ContractError('Distinct $4 submission authorization required')
        self.approval = approval
        self.cap = self.working_cap
        self.max_calls = 1585
        self.directory = self.canonical / 'allocations/submission_trial_01'
        self.path = self.directory / 'global_budget.json'
        self._active = set()
        self._fidelity_receipt = self._single_writer_receipt = None
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._locked():
            self._check_development_and_credit()
            if self.path.exists():
                data = self._read()
                failures = [entry['number'] for entry in data['entries'] if entry['status'] == 'failed']
                for number in failures:
                    self._hold_timeout(data, number)
                if failures:
                    save(self.path, data)
                reclassified = False
                for entry in data['entries']:
                    if entry['status'] == 'uncertain':
                        error_path = self.directory / f'transport-error-{entry["number"]:04d}.json'
                        error = json.loads(error_path.read_text()) if error_path.exists() else {}
                        if rate_limit_details(error) is not None:
                            self._hold_rate_limit(data, entry['number'], error)
                            reclassified = True
                if reclassified:
                    save(self.path, data)
                if any(entry['status'] not in {'completed', 'uncertain', 'incomplete', 'rate_limited'} for entry in data['entries']):
                    raise ContractError('Uncertain submission charge requires reconciliation')
                self._save_retry_state(data)
            else:
                save(self.path, {'schema': 1, 'allocation': 'submission_trial_01',
                    'hard_cap': str(self.hard_cap), 'working_cap': str(self.cap),
                    'max_calls': self.max_calls, 'authorization_sha256': self.authorization_sha256,
                    'legacy': [], 'entries': []})

    @contextmanager
    def _locked(self):
        with self._mutex:
            try:
                with run_lock(self.canonical):
                    yield
            except FileExistsError:
                raise ContractError('Canonical shared budget lock busy; no dispatch') from None

    def _check_development_and_credit(self):
        approval = self.approval
        if file_hash(self.authorization) != self.authorization_sha256:
            raise ContractError('Submission allocation authorization changed')
        development = self.canonical / 'global_budget.json'
        if file_hash(development) != approval['development_ledger_sha256']:
            raise ContractError('Development ledger changed; reconcile before trial dispatch')
        data = json.loads(development.read_text())
        if (data.get('schema') != 1 or money(data['hard_cap']) != Decimal('2.00') or
                money(data['working_cap']) != Decimal('1.80') or
                any(entry['status'] != 'completed' for entry in data['entries'])):
            raise ContractError('Development commitments are uncertain')
        credit_path = Path(approval['credit_receipt'])
        if file_hash(credit_path) != approval['credit_receipt_sha256']:
            raise ContractError('Account credit reconciliation changed')
        credit = json.loads(credit_path.read_text())
        if (credit.get('authenticated') is not True or
                money(credit['available_for_submission']) < self.cap or
                money(credit['held_development_reserve']) != Decimal('.20') or
                money(credit['held_historical_uncertainty']) < Decimal('.162631')):
            raise ContractError('Insufficient verified credit after existing holds')

    def _read(self):
        self._check_development_and_credit()
        data = json.loads(self.path.read_text())
        if (data.get('schema') != 1 or data.get('allocation') != 'submission_trial_01' or
                money(data['hard_cap']) != self.hard_cap or money(data['working_cap']) != self.cap or
                data['max_calls'] != self.max_calls or data['legacy'] or
                data.get('authorization_sha256') != self.authorization_sha256):
            raise ContractError('Submission allocation contract changed')
        for number, entry in enumerate(data['entries'], 1):
            if (entry.get('number') != number or entry.get('status') not in {'reserved', 'completed', 'failed', 'uncertain', 'incomplete', 'rate_limited'} or
                    entry.get('candidate') not in self.approval['permitted_candidates'] or
                    entry.get('question_id') not in self.approval['question_ids']):
                raise ContractError('Invalid submission reservation journal')
            money(entry['reservation_dollars'])
            if 'actual_cost' in entry:
                money(entry['actual_cost'])
            if entry['status'] == 'uncertain':
                review = self.directory / f'timeout-review-{number:04d}.json'
                if file_hash(review) != entry.get('uncertainty_review_sha256'):
                    raise ContractError('Uncertain submission liability review changed')
                original = json.loads(review.read_text())['original_failed_entry']
                if (original['status'] != 'failed' or original['request_hash'] != entry['request_hash'] or
                        original['reservation_dollars'] != entry['reservation_dollars'] or
                        'actual_cost' in original or 'actual_cost' in entry):
                    raise ContractError('Unknown charges must retain their entire original reservation')
            if entry['status'] == 'incomplete':
                review = self.directory / f'incomplete-review-{number:04d}.json'
                if file_hash(review) != entry.get('incomplete_review_sha256'):
                    raise ContractError('Incomplete charged response review changed')
                reviewed = json.loads(review.read_text())
                original = reviewed['original_failed_entry']
                response = self.directory / f'response-{number:04d}.json'
                if (original['status'] != 'failed' or original['request_hash'] != entry['request_hash'] or
                        original['reservation_dollars'] != entry['reservation_dollars'] or
                        original.get('actual_cost') != entry.get('actual_cost') or
                        file_hash(response) != reviewed['response_sha256']):
                    raise ContractError('Incomplete response cost/provenance changed')
            if entry['status'] == 'rate_limited':
                review_path = self.directory / f'rate-limit-review-{number:04d}.json'
                if file_hash(review_path) != entry.get('rate_limit_review_sha256'):
                    raise ContractError('Confirmed rate-limit review changed')
                review = json.loads(review_path.read_text())
                original = review['original_entry']
                error_path = self.directory / f'transport-error-{number:04d}.json'
                request_path = self.directory / f'request-{number:04d}.json'
                if (original['status'] not in {'failed', 'uncertain'} or 'actual_cost' in entry or
                        'actual_cost' in original or original['reservation_dollars'] != entry['reservation_dollars'] or
                        original['request_hash'] != entry['request_hash'] or
                        any(original.get(field) != entry.get(field) for field in
                            ('number', 'candidate', 'question_id', 'limits', 'error_type', 'error')) or
                        file_hash(error_path) != review['transport_error_sha256'] or
                        file_hash(request_path) != review['request_sha256'] or
                        digest(json.loads(request_path.read_text())) != entry['request_hash'] or
                        rate_limit_details(json.loads(error_path.read_text())) is None or
                        (self.directory / f'response-{number:04d}.json').exists()):
                    raise ContractError('Rate-limit classification cannot release or invent billing')
                if original['status'] == 'uncertain':
                    prior = self.directory / f'timeout-review-{number:04d}.json'
                    if file_hash(prior) != original['uncertainty_review_sha256']:
                        raise ContractError('Original unknown-liability review changed')
                headers_path = self.directory / f'retry-headers-{number:04d}.json'
                if review.get('retry_headers_sha256') and file_hash(headers_path) != review['retry_headers_sha256']:
                    raise ContractError('Original Retry-After header receipt changed')
        return data

    def _hold_rate_limit(self, data, number, error):
        entry = data['entries'][number - 1]
        request_path = self.directory / f'request-{number:04d}.json'
        error_path = self.directory / f'transport-error-{number:04d}.json'
        headers_path = self.directory / f'retry-headers-{number:04d}.json'
        headers = json.loads(headers_path.read_text()) if headers_path.exists() else {}
        received_at = headers.get('received_at', time.time())
        details = rate_limit_details(error, headers.get('headers'), received_at)
        if (entry['status'] not in {'failed', 'uncertain'} or entry.get('error_type') != 'TransportError' or
                details is None or 'actual_cost' in entry or
                (self.directory / f'response-{number:04d}.json').exists() or
                digest(json.loads(request_path.read_text())) != entry['request_hash'] or
                (headers and headers.get('request_hash') != entry['request_hash'])):
            raise ContractError('Rate-limit rejection requires source-confirmed evidence; liability held')
        streak = 1
        for previous in reversed(data['entries'][:number - 1]):
            if previous['status'] == 'completed':
                break
            if previous['status'] == 'rate_limited':
                streak += 1
        delay = max(details['retry_after_seconds'], min(900, 180 * 2 ** min(streak - 1, 3)))
        delay += max(30, details['retry_after_seconds'] * .1)
        review_path = self.directory / f'rate-limit-review-{number:04d}.json'
        save(review_path, {'original_entry': dict(entry), 'request_sha256': file_hash(request_path),
            'transport_error_sha256': file_hash(error_path),
            'retry_headers_sha256': file_hash(headers_path) if headers else None,
            'full_reservation_retained': True, 'cost_unknown_not_assumed_zero': True,
            'details': details, 'streak': streak, 'received_at': received_at,
            'not_before': received_at + delay,
            'reason': 'Confirmed HTTP429 rejection is distinct from missing completion/billing; all spending and physical-attempt limits remain unchanged'})
        entry.update(status='rate_limited', rate_limit_review_sha256=file_hash(review_path))
        self._save_retry_state(data)

    def _save_retry_state(self, data):
        latest = next((entry for entry in reversed(data['entries']) if entry['status'] == 'rate_limited'), None)
        if latest is None:
            return None
        review = json.loads((self.directory / f'rate-limit-review-{latest["number"]:04d}.json').read_text())
        recovered = any(entry['number'] > latest['number'] and entry['status'] == 'completed' for entry in data['entries'])
        state = {'request_number': latest['number'], 'model': latest['limits']['model'],
            'provider': review['details']['provider'], 'streak': review['streak'],
            'not_before': 0 if recovered else review['not_before'],
            'state': 'recovered' if recovered else 'cooldown',
            'authoritative_review_sha256': latest['rate_limit_review_sha256']}
        save(self.directory / 'retry_state.json', state)
        return state

    def _wait_rate_limit(self):
        while True:
            with self._locked():
                state = self._save_retry_state(self._read())
            remaining = state['not_before'] - time.time() if state else 0
            if remaining <= 0:
                return
            time.sleep(min(remaining, 60))

    def _hold_timeout(self, data, number):
        entry = data['entries'][number - 1]
        previous = [item for item in data['entries'] if item['question_id'] == entry['question_id'] and
                    item['status'] == 'uncertain']
        response_path = self.directory / f'response-{number:04d}.json'
        error_path = self.directory / f'transport-error-{number:04d}.json'
        error = json.loads(error_path.read_text()) if error_path.exists() else {}
        request_path = self.directory / f'request-{number:04d}.json'
        if rate_limit_details(error) is not None:
            self._hold_rate_limit(data, number, error)
            return
        if entry.get('error_type') == 'ContractError' and entry.get('error') == 'Incomplete output; raw charge retained':
            response = json.loads(response_path.read_text()) if response_path.exists() else {}
            choices = response.get('choices', [])
            if (entry['status'] != 'failed' or not response.get('id') or response.get('error') or
                    len(choices) != 1 or choices[0].get('finish_reason') != 'length' or
                    response.get('usage') != entry.get('usage') or
                    money(response.get('usage', {}).get('cost')) != money(entry.get('actual_cost')) or
                    money(entry['actual_cost']) > money(entry['reservation_dollars']) or
                    digest(json.loads(request_path.read_text())) != entry['request_hash']):
                raise ContractError('Incomplete response cannot be safely retried; charge retained')
            review_path = self.directory / f'incomplete-review-{number:04d}.json'
            save(review_path, {'original_failed_entry': dict(entry), 'response_sha256': file_hash(response_path),
                'request_sha256': file_hash(request_path), 'full_reservation_retained': True,
                'reason': 'Paid truncated output is not a successful prediction; bounded exact-body retry only'})
            entry.update(status='incomplete', incomplete_review_sha256=file_hash(review_path))
            return
        transient = any(marker in entry.get('error', '').casefold() for marker in
            ('timed out', 'broken pipe', 'connection reset', 'wall-clock deadline exceeded'))
        retry_after = 0
        provider_rejection = False
        if error.get('http_status') in {429, 502, 503, 504}:
            try:
                rejection = json.loads(error.get('raw_response', ''))
                provider_rejection = (isinstance(rejection, dict) and
                    isinstance(rejection.get('error'), dict) and
                    rejection['error'].get('code') == error['http_status'] and
                    not any(field in rejection for field in ('choices', 'usage', 'id')))
                if provider_rejection:
                    delay = rejection['error'].get('metadata', {}).get('retry_after_seconds', 30)
                    retry_after = min(300, max(30, int(delay)))
            except (ValueError, TypeError, AttributeError):
                provider_rejection = False
        if (entry['status'] != 'failed' or entry.get('error_type') != 'TransportError' or
                not (transient or provider_rejection) or 'actual_cost' in entry or
                response_path.exists() or (not provider_rejection and
                    error != {'raw_response': '', 'http_status': None}) or
                digest(json.loads(request_path.read_text())) != entry['request_hash']):
            raise ContractError('Timeout retry cannot be safely authorized; original liability retained')
        review_path = self.directory / f'timeout-review-{number:04d}.json'
        save(review_path, {'original_failed_entry': dict(entry), 'request_sha256': file_hash(request_path),
            'transport_error_sha256': file_hash(error_path), 'full_reservation_retained': True,
            'known_cost_or_success_not_fabricated': True,
            'maximum_unknown_attempts_per_question': self.maximum_unknown_attempts_per_question,
            'prior_unknown_attempts_for_question': len(previous),
            'retry_after_seconds': retry_after,
            'reason': 'Explicit trial retry authorization; unsuccessful received output; new dispatch requires another full reservation in the same allocation'})
        entry.update(status='uncertain', uncertainty_review_sha256=file_hash(review_path))

    def receipt(self):
        with self._locked():
            data = self._read()
            return {'allocation': 'submission_trial_01', 'hard_cap': str(self.hard_cap),
                'working_cap': str(self.cap), 'safety_margin': str(self.hard_cap - self.cap),
                'charged_dollars': str(self.charged(data)),
                'remaining_working_dollars': str(self.cap - self.charged(data)),
                'new_actual_dollars': str(sum((money(entry.get('actual_cost', 0))
                    for entry in data['entries']), Decimal(0))),
                'new_api_calls': len(data['entries']),
                'uncertain_requests': sum(entry['status'] == 'uncertain' for entry in data['entries']),
                'uncertain_reserved_dollars': str(sum((money(entry['reservation_dollars'])
                    for entry in data['entries'] if entry['status'] == 'uncertain'), Decimal(0))),
                'rate_limited_requests': sum(entry['status'] == 'rate_limited' for entry in data['entries']),
                'rate_limited_reserved_dollars': str(sum((money(entry['reservation_dollars'])
                    for entry in data['entries'] if entry['status'] == 'rate_limited'), Decimal(0))),
                'incomplete_requests': sum(entry['status'] == 'incomplete' for entry in data['entries']),
                'incomplete_conservative_excess_dollars': str(sum((money(entry['reservation_dollars']) -
                    money(entry['actual_cost']) for entry in data['entries'] if entry['status'] == 'incomplete'), Decimal(0))),
                'development_ledger_unchanged': True}

    def authorize_fidelity(self, receipt, protocol):
        receipt, protocol = Path(receipt), Path(protocol)
        data = json.loads(receipt.read_text())
        if (data.get('policy') != 'verified-production-submission' or
                data.get('preflight_passed') is not True or
                data.get('protocol_sha256') != file_hash(protocol) or
                data.get('allocation_authorization_sha256') != self.authorization_sha256 or
                data.get('permitted_candidates') != self.approval['permitted_candidates'] or
                not data.get('source_hashes') or any(file_hash(Path(path)) != sha
                    for path, sha in data['source_hashes'].items())):
            raise ContractError('Submission production/source preflight has not passed')
        self._fidelity_receipt = (receipt, file_hash(receipt), protocol,
                                 file_hash(protocol), data['source_hashes'])
        self._permitted_candidates = data['permitted_candidates']

    def call(self, candidate, question_id, limits, kwargs, **options):
        if (candidate not in self.approval['permitted_candidates'] or
                question_id not in self.approval['question_ids'] or
                limits.model != self.approval['model']):
            raise ContractError('Submission allocation cannot fund another task/model')
        with self._locked():
            data = self._read()
            if sum(entry['question_id'] == question_id for entry in data['entries']) >= self.maximum_physical_calls_per_question:
                raise ContractError('Per-question physical attempt ceiling exceeded')
            if sum(entry['question_id'] == question_id and entry['status'] == 'uncertain'
                    for entry in data['entries']) >= self.maximum_unknown_attempts_per_question:
                raise ContractError('Per-question unknown-attempt ceiling exceeded; liabilities held')
            pending = [entry for entry in data['entries'] if entry['status'] in {'uncertain', 'incomplete', 'rate_limited'} and
                entry['question_id'] == question_id and entry['candidate'] == candidate and not any(
                    later['number'] > entry['number'] and later['status'] == 'completed' and
                    later['question_id'] == question_id and later['candidate'] == candidate
                    for later in data['entries'])]
            if pending and digest(limits.request(kwargs)[0]) != pending[-1]['request_hash']:
                raise ContractError('An uncertain timeout may retry only its exact frozen request')
            retry_after = (json.loads((self.directory /
                f'timeout-review-{pending[-1]["number"]:04d}.json').read_text()).get('retry_after_seconds', 0)
                if pending and pending[-1]['status'] == 'uncertain' else 0)
        live = options.get('transport') is None
        if live:
            self._require_fidelity()
            self._require_single_writer()
            options['transport'] = partial(submission_transport, directory=self.directory)
            if retry_after:
                time.sleep(retry_after)
        while True:
            if live:
                self._wait_rate_limit()
                self._require_fidelity()
                self._require_single_writer()
            try:
                response = super().call(candidate, question_id, limits, kwargs, **options)
                with self._locked():
                    self._save_retry_state(self._read())
                return response
            except (TransportError, ContractError) as error:
                if isinstance(error, ContractError) and str(error) != 'Incomplete output; raw charge retained':
                    raise
                if not live:
                    raise
                with self._locked():
                    data = self._read()
                    self._hold_timeout(data, len(data['entries']))
                    save(self.path, data)
                    if sum(entry['question_id'] == question_id for entry in data['entries']) >= self.maximum_physical_calls_per_question:
                        raise ContractError('Per-question physical retry ceiling exceeded; liability held')
                    if sum(entry['question_id'] == question_id and entry['status'] == 'uncertain'
                            for entry in data['entries']) >= self.maximum_unknown_attempts_per_question:
                        raise ContractError('Per-question unknown-attempt ceiling exceeded; liabilities held')
                    retry_after = (json.loads((self.directory /
                        f'timeout-review-{len(data["entries"]):04d}.json').read_text()).get('retry_after_seconds', 0)
                        if data['entries'][-1]['status'] == 'uncertain' else 0)
                if retry_after:
                    time.sleep(retry_after)
                self._require_fidelity()
                self._require_single_writer()
