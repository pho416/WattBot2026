"""Durable, candidate-independent OpenRouter reservations; no automatic retries.

Transport adapters preserve upstream prompts/tool requests. Every physical HTTP
attempt must use this ledger. Unknown charges retain their full reservation and
halt new dispatches. Completed authenticated charges reconcile reservations.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import socket
import threading
import time

from .common import digest, file_hash, workspace_path
from .contracts import ContractError
from .llm_io import redact, TransportError
from .storage import run_lock, save
from .transport import bounded_call, ENDPOINT

HARD_CAP = Decimal('2.00')
WORKING_CAP = Decimal('1.80')


def _environment_worker(connection, body, timeout):
    import sys
    try:
        connection.send({'response': {'python_executable': sys.executable,
            'pid': os.getpid(), 'parent_pid': os.getppid(),
            'key_available': bool(os.environ.get('OPENROUTER_API_KEY'))}})
    finally:
        connection.close()


def execution_environment():
    """Check exactly the spawn boundary used by the paid HTTP transport."""
    import sys
    return {'python_executable': sys.executable, 'pid': os.getpid(),
        'parent_pid': os.getppid(), 'key_available': bool(os.environ.get('OPENROUTER_API_KEY')),
        'http_worker': bounded_call({}, 10, worker=_environment_worker), 'paid_api_calls': 0}


def money(value) -> Decimal:
    if isinstance(value, bool):
        raise ContractError('Invalid cost receipt')
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ContractError('Invalid cost receipt') from None
    if not amount.is_finite() or amount < 0:
        raise ContractError('Invalid cost receipt')
    return amount


def safe_json(value):
    """Sanitize remote responses before any persistence or propagation."""
    return json.loads(redact(json.dumps(value, ensure_ascii=False),
                             os.environ.get('OPENROUTER_API_KEY', '')))


def validate_replay_response(entry, response):
    """Require a completion-time digest; never upgrade unbound legacy artifacts.

    Historical journals remain readable for accounting. Their responses cannot
    be trusted for automatic replay without independent integrity evidence.
    """
    expected = entry.get('response_digest')
    if not expected:
        raise ContractError('REPLAY_INTEGRITY_UNAVAILABLE: historical response lacks completion-time digest; no duplicate charge permitted')
    if (digest(response) != expected or response.get('usage') != entry.get('usage')
            or not response.get('id')):
        raise ContractError('Journaled response artifact changed; no duplicate charge permitted')


@dataclass(frozen=True)
class ModelLimit:
    model: str
    input_per_million: str
    output_per_million: str
    context_tokens: int
    max_output_tokens: int = 4096
    max_request_bytes: int = 120000
    deadline_seconds: int = 120

    def validate(self):
        if not self.model or '/' not in self.model:
            raise ContractError('Explicit OpenRouter model required')
        if not (0 < money(self.input_per_million) and 0 < money(self.output_per_million)):
            raise ContractError('Positive verified price ceilings required')
        if (type(self.context_tokens) is not int or
                type(self.max_output_tokens) is not int or
                not 1 <= self.max_output_tokens <= 16384 or
                not 1000 <= self.max_request_bytes <= 512000 or
                not 1 <= self.deadline_seconds <= 300):
            raise ContractError('Invalid context/output/byte/deadline bounds')

    def request(self, kwargs: dict) -> tuple[dict, Decimal]:
        self.validate()
        if kwargs.get('model') not in {self.model, 'openrouter/' + self.model}:
            raise ContractError('Unapproved model or fallback')
        if kwargs.get('stream') or kwargs.get('n', 1) != 1:
            raise ContractError('Streaming/multiple choices require another cost contract')
        messages = kwargs.get('messages')
        if not isinstance(messages, list) or not messages:
            raise ContractError('Nonempty native messages required')
        for message in messages:
            if not isinstance(message, dict):
                raise ContractError('Native messages must be dictionaries')
            content = message.get('content')
            if isinstance(content, list):
                if any(not isinstance(p, dict) or p.get('type') != 'text' for p in content):
                    raise ContractError('Media has no approved image-token reservation')
            elif content is not None and not isinstance(content, str):
                raise ContractError('Unsupported native message content')
        body = {k: kwargs[k] for k in ('messages', 'tools', 'tool_choice', 'session_id',
            'parallel_tool_calls', 'response_format', 'temperature', 'top_p',
            'stop', 'seed', 'presence_penalty', 'frequency_penalty') if k in kwargs}
        if 'session_id' in body and (not isinstance(body['session_id'], str) or
                not body['session_id'] or len(body['session_id']) > 256):
            raise ContractError('Invalid request session identity')
        cap = kwargs.get('max_completion_tokens', kwargs.get('max_tokens'))
        if cap is None:
            cap = self.max_output_tokens
        if type(cap) is not int or not 1 <= cap <= self.max_output_tokens:
            raise ContractError('Request output exceeds declared token cap')
        body.update(model=self.model, max_tokens=cap, stream=False,
                    reasoning=kwargs.get('reasoning', {'enabled': False}),
                    usage={'include': True}, provider={
                        'allow_fallbacks': False, 'require_parameters': True,
                        'max_price': {'prompt': float(self.input_per_million),
                                      'completion': float(self.output_per_million)}})
        supplied_provider = kwargs.get('provider', {})
        if not isinstance(supplied_provider, dict):
            raise ContractError('Invalid provider price contract')
        supplied_prices = supplied_provider.get('max_price', {})
        if not isinstance(supplied_prices, dict):
            raise ContractError('Invalid provider price contract')
        if 'request' in supplied_prices:
            if money(supplied_prices['request']) != 0:
                raise ContractError('Only zero per-request fees are authorized')
            body['provider']['max_price']['request'] = '0'
        # Serialized UTF-8 bounds text and tool-schema tokens; fixed overhead
        # covers role delimiters/chat framing. Only text requests are accepted.
        encoded = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
        input_bound = encoded + 8192
        if encoded > self.max_request_bytes or input_bound + cap > self.context_tokens:
            raise ContractError('Native context exceeds conservative token/byte bound')
        reserve = (Decimal(input_bound) * money(self.input_per_million) +
                   Decimal(cap) * money(self.output_per_million)) / 1000000
        return body, reserve


class SharedBudget:
    """One ledger for all candidates, including crash-unknown requests.

    Lock contention fails closed. No stale lock is removed automatically. A
    process-wide mutex and exclusive filesystem lock serialize reservations
    across threads and processes. HTTP runs outside the lock for concurrency.
    """
    _mutex = threading.RLock()

    @classmethod
    def for_workspace(cls, root: Path):
        """Every production candidate must use this canonical workspace ledger."""
        root = Path(root).resolve()
        directory = root / 'outputs/research/backbone_api_budget'
        legacy = sorted((root / 'outputs').rglob('requests.json'))
        ledger = directory / 'global_budget.json'
        max_calls = json.loads(ledger.read_text())['max_calls'] if ledger.exists() else 256
        return cls(directory, max_calls=max_calls, legacy_ledgers=legacy, workspace_root=root)

    def __init__(self, directory: Path, *, cap='1.80', max_calls=256,
                 legacy_ledgers=(), workspace_root: Path | None = None):
        self.directory = Path(directory)
        self.workspace_root = Path(workspace_root).resolve() if workspace_root is not None else None
        if (self.workspace_root is not None and self.directory.resolve() !=
                self.workspace_root / 'outputs/research/backbone_api_budget'):
            raise ContractError('Migrated budget must use the canonical workspace ledger')
        self.cap = money(cap)
        if not 0 < self.cap <= WORKING_CAP or type(max_calls) is not int or not 1 <= max_calls <= 4096:
            raise ContractError('Working budget must be at most $1.80; hard cap is $2.00')
        self.max_calls = max_calls
        self._active = set()
        self._fidelity_receipt = None
        self._single_writer_receipt = None
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'global_budget.json'
        with self._locked():
            if self.path.exists():
                data = self._read()
                if money(data['working_cap']) != self.cap or data['max_calls'] != max_calls:
                    raise ContractError('Global budget cannot be reset or widened on resume')
                if any(e['status'] == 'reserved' for e in data['entries']):
                    raise ContractError('Crash-unknown reservation requires reconciliation; no automatic resume')
            else:
                carried = []
                for path in legacy_ledgers:
                    path = Path(path)
                    raw = json.loads(path.read_text(encoding='utf-8'))
                    entries = raw.get('entries')
                    if not isinstance(entries, list):
                        raise ContractError('Unknown historical request ledger format')
                    cost = Decimal(0)
                    for entry in entries:
                        if entry.get('status') == 'completed' and 'actual_cost' in entry:
                            cost += money(entry['actual_cost'])
                        elif 'reservation_dollars' in entry:
                            cost += max(money(entry['reservation_dollars']), money(entry.get('actual_cost', 0)))
                        else:
                            raise ContractError('Unaccounted historical request')
                    carried.append({'path': str(path.resolve()), 'sha256': file_hash(path),
                                    'calls': len(entries), 'charged_dollars': str(cost)})
                save(self.path, {'schema': 1, 'hard_cap': str(HARD_CAP),
                    'working_cap': str(self.cap), 'max_calls': max_calls,
                    'legacy': carried, 'entries': []})

    def amend_call_bound(self, maximum, reason):
        """Change only an implementation call bound; never widen dollar approval."""
        if type(maximum) is not int or not self.max_calls <= maximum <= 4096:
            raise ContractError('Invalid bounded request amendment')
        with self._locked():
            data = self._read()
            if any(e['status'] != 'completed' for e in data['entries']):
                raise ContractError('Cannot amend while outcomes are uncertain')
            data.setdefault('call_bound_amendments', []).append({'previous': self.max_calls,
                'maximum': maximum, 'reason': reason, 'completed_calls': len(data['entries']),
                'hard_cap_unchanged': str(HARD_CAP), 'working_cap_unchanged': str(self.cap)})
            data['max_calls'] = maximum
            self.max_calls = maximum
            save(self.path, data)

    def authorize_single_writer(self, receipt: Path):
        """Record explicit operator confirmation, never infer Windows inactivity."""
        self._single_writer_receipt = None
        if self.workspace_root is None:
            raise ContractError('CANONICAL_GLOBAL_BUDGET_REQUIRED: live execution needs the workspace ledger')
        receipt = Path(receipt)
        data = json.loads(receipt.read_text(encoding='utf-8'))
        if (data.get('schema') != 1 or data.get('workspace') != str(self.workspace_root) or
                data.get('hostname') != socket.gethostname() or
                data.get('windows_workers_stopped') is not True or
                data.get('windows_workers_will_not_resume_concurrently') is not True or
                data.get('confirmation_source') != 'explicit_user_confirmation' or
                not isinstance(data.get('confirmation'), str) or not data['confirmation'].strip()):
            raise ContractError('WINDOWS_SINGLE_WRITER_NOT_CONFIRMED: no paid inference')
        self._single_writer_receipt = (receipt, file_hash(receipt), socket.gethostname())

    def _require_single_writer(self):
        if self.workspace_root is None:
            raise ContractError('CANONICAL_GLOBAL_BUDGET_REQUIRED: live execution needs the workspace ledger')
        if self._single_writer_receipt is None:
            raise ContractError('WINDOWS_SINGLE_WRITER_NOT_CONFIRMED: no paid inference')
        receipt, expected, hostname = self._single_writer_receipt
        try:
            changed = file_hash(receipt) != expected or socket.gethostname() != hostname
        except OSError:
            changed = True
        if changed:
            raise ContractError('Windows single-writer confirmation changed; no paid inference')

    def authorize_fidelity(self, receipt: Path, protocol: Path):
        """A real HTTP transport cannot dispatch until the paired gates pass."""
        data = json.loads(Path(receipt).read_text(encoding='utf-8'))
        original_gates = (data.get('all_fidelity_gates_passed') is True and
            all(data.get('gates', {}).get(str(n)) == 'passed' for n in range(1, 5)))
        # The user explicitly revised the comparison scope: disclosed figure /
        # equation limitations need not block current-adapter comparisons. Keep
        # that authorization separate from the historical four-gate protocol.
        current_comparison = (data.get('policy') == 'current-backbone-comparison' and
            data.get('comparison_ready') is True and data.get('adapter_checks_passed') is True and
            data.get('authorization') == 'User instruction 2026-11-14: compare current candidates with disclosed figure/equation limitations' and
            bool(data.get('permitted_candidates')) and not data.get('blocking_issues'))
        if (not (original_gates or current_comparison) or
                data.get('protocol_sha256') != file_hash(Path(protocol))):
            raise ContractError('FIDELITY_GATES_NOT_PASSED: no paid inference')
        if not data.get('source_hashes') or any(
                file_hash(Path(path)) != sha for path, sha in data['source_hashes'].items()):
            raise ContractError('Fidelity/source contract changed')
        self._fidelity_receipt = (Path(receipt), file_hash(Path(receipt)),
                                  Path(protocol), file_hash(Path(protocol)), data['source_hashes'])
        self._permitted_candidates = data.get('permitted_candidates')

    def _require_fidelity(self):
        if self._fidelity_receipt is None:
            raise ContractError('FIDELITY_GATES_NOT_PASSED: no paid inference')
        receipt, sha, protocol, protocol_sha, sources = self._fidelity_receipt
        if (file_hash(receipt) != sha or file_hash(protocol) != protocol_sha or
                any(file_hash(Path(p)) != h for p, h in sources.items())):
            raise ContractError('Fidelity evidence changed; no paid inference')

    @contextmanager
    def _locked(self):
        with self._mutex:
            try:
                with run_lock(self.directory):
                    yield
            except FileExistsError:
                raise ContractError('Global budget is locked; no request dispatched') from None

    def _read(self):
        data = json.loads(self.path.read_text(encoding='utf-8'))
        if (data.get('schema') != 1 or money(data['hard_cap']) != HARD_CAP or
                money(data['working_cap']) != self.cap or data['max_calls'] != self.max_calls):
            raise ContractError('Global budget contract changed')
        for n, entry in enumerate(data['entries'], 1):
            if entry.get('number') != n or entry.get('status') not in {'reserved', 'completed', 'failed'}:
                raise ContractError('Invalid global reservation journal')
            money(entry['reservation_dollars'])
            if 'actual_cost' in entry:
                money(entry['actual_cost'])
        for prior in data['legacy']:
            try:
                path = (workspace_path(self.workspace_root, prior['path'])
                        if self.workspace_root is not None else Path(prior['path']))
                actual_hash = file_hash(path)
            except (OSError, ValueError):
                raise ContractError('Historical ledger unavailable; no paid inference') from None
            if actual_hash != prior['sha256']:
                raise ContractError('Historical ledger changed; reconcile global spend before dispatch')
        return data

    @staticmethod
    def charged(data):
        return (sum((money(e['charged_dollars']) for e in data['legacy']), Decimal(0)) +
                sum((money(e['actual_cost']) if e['status'] == 'completed' and 'actual_cost' in e
                     else max(money(e['reservation_dollars']), money(e.get('actual_cost', 0)))
                     for e in data['entries']), Decimal(0)))

    def receipt(self):
        with self._locked():
            data = self._read()
            actual = sum((money(e.get('actual_cost', 0)) for e in data['entries']), Decimal(0))
            return {'hard_cap': str(HARD_CAP), 'working_cap': str(self.cap),
                    'charged_dollars': str(self.charged(data)),
                    'remaining_working_dollars': str(self.cap - self.charged(data)),
                    'new_actual_dollars': str(actual), 'new_api_calls': len(data['entries']),
                    'legacy': data['legacy']}

    def _validate_reservation(self, data, candidate, question_id, reserve):
        """Subclass quota checks run inside the same lock as durable reservation."""

    def call(self, candidate, question_id, limits: ModelLimit, kwargs,
             *, pricing_verified=False, transport=None):
        if not pricing_verified:
            raise ContractError('Current pricing is unverified; no request dispatched')
        if not os.environ.get('OPENROUTER_API_KEY'):
            raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
        if transport is None:
            self._require_fidelity()
            self._require_single_writer()
            if self._permitted_candidates and candidate not in self._permitted_candidates:
                raise ContractError('Candidate is not authorized by the comparison receipt')
        body, reserve = limits.request(kwargs)
        # Defense in depth: never persist authentication in a native body.
        key = os.environ['OPENROUTER_API_KEY']
        if key in json.dumps(body, ensure_ascii=False):
            raise ContractError('Credential appeared in model input; no request dispatched')
        with self._locked():
            data = self._read()
            if any(e['status'] == 'failed' or (e['status'] == 'completed' and
                money(e.get('actual_cost', 0)) > money(e['reservation_dollars'])) for e in data['entries']):
                raise ContractError('Uncertain/failed charge; halt all candidates')
            if any(e['status'] == 'reserved' and e['number'] not in self._active for e in data['entries']):
                raise ContractError('Unknown in-flight request requires reconciliation')
            prior_calls = sum(e['calls'] for e in data['legacy'])
            if prior_calls + len(data['entries']) >= self.max_calls or self.charged(data) + reserve > self.cap:
                raise ContractError('INSUFFICIENT_BUDGET: reservation rejected before dispatch')
            self._validate_reservation(data, candidate, question_id, reserve)
            n = len(data['entries']) + 1
            entry = {'number': n, 'candidate': candidate, 'question_id': question_id,
                     'status': 'reserved', 'reservation_dollars': str(reserve),
                     'request_hash': digest(body), 'limits': asdict(limits)}
            data['entries'].append(entry)
            save(self.directory / f'request-{n:04d}.json', body)
            save(self.path, data)  # durable BEFORE physical HTTP
            self._active.add(n)
        start = time.perf_counter()
        outcome = {'status': 'failed'}
        try:
            response = (transport or bounded_call)(body, limits.deadline_seconds)
            response = safe_json(response)
            save(self.directory / f'response-{n:04d}.json', response)
            cost = money(response.get('usage', {}).get('cost'))
            outcome.update(actual_cost=str(cost), usage=response['usage'])
            if cost > reserve:
                raise ContractError('Provider cost exceeded reserved ceiling; halt all candidates')
            choices = response.get('choices')
            if response.get('error') or not isinstance(choices, list) or len(choices) != 1:
                raise ContractError('Invalid provider response; raw charge retained')
            choice = choices[0]
            message = choice.get('message', {})
            if choice.get('finish_reason') not in {'stop', 'tool_calls'}:
                raise ContractError('Incomplete output; raw charge retained')
            if not isinstance(message.get('content'), str) and not message.get('tool_calls'):
                raise ContractError('Empty/nontext output; not a scientific abstention')
            outcome.update(status='completed', response_digest=digest(response))
            return response
        except BaseException as exc:
            outcome.update(error_type=type(exc).__name__, error=redact(str(exc), key))
            if hasattr(exc, 'raw_response'):
                save(self.directory / f'transport-error-{n:04d}.json', safe_json({
                    'raw_response': exc.raw_response, 'http_status': getattr(exc, 'http_status', None)}))
            if isinstance(exc, TransportError):
                raise TransportError(redact(str(exc), key),
                    raw_response=redact(exc.raw_response, key), http_status=exc.http_status) from None
            if isinstance(exc, Exception):
                raise ContractError(redact(str(exc), key)) from None
            raise
        finally:
            with self._locked():
                data = self._read()
                data['entries'][n - 1].update(outcome, seconds=time.perf_counter() - start)
                data['entries'][n - 1]['remaining_working_dollars'] = str(self.cap - self.charged(data))
                save(self.path, data)
                self._active.discard(n)
