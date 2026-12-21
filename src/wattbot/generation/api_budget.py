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

from wattbot.common import digest, file_hash, workspace_path
from wattbot.contracts import ContractError
from wattbot.generation.llm_io import redact, TransportError
from wattbot.storage import run_lock, save
from wattbot.generation.transport import bounded_call, ENDPOINT

HARD_CAP = Decimal('2.00')
WORKING_CAP = Decimal('1.80')
_AUTHORIZED_UNVERIFIED_TIMEOUTS = {
    2094: {'candidate': 'strong_native_stage8d_ax_six_v1_paid_b867420a_90f130a4_answer_X',
           'question_id': 'q153', 'reservation_dollars': '0.009649154',
           'request_hash': 'b5788f0b643bb930839bf9f20641c95a3629b09c6bd71dde03e47c177d8d1206'},
    2104: {'candidate': 'strong_native_stage8d_ax_six_v1_paid_b867420a_083d0eae_planner',
           'question_id': 'q434', 'reservation_dollars': '0.000877192',
           'request_hash': '82b592726b5675b95cfb068be435f29809be09812e4be9c13fe1916c4ac2fa95'},
}
_TIMEOUT_ACKNOWLEDGMENT = 'UNVERIFIED_TIMEOUT_ACCEPTED_FOR_CONTINUED_DISPATCH'
_TIMEOUT_ACK_CANDIDATE_SUFFIX_SETS = (
    ('_planner', '_A_native', '_D_P'),
    ('_planner', '_A_native', '_D_P', '_E_P', '_F_P', '_G_P'),
)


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


def _validate_phase_events(events):
    if not isinstance(events, list):
        raise ContractError('Invalid campaign phase event journal')
    seen = {}
    settled = set()
    for event in events:
        if not isinstance(event, dict) or event.get('event') not in {'reserved', 'settled'}:
            raise ContractError('Invalid campaign phase event')
        rid = event.get('reservation_id')
        if not isinstance(rid, str) or not rid or event.get('phase') not in {'planners', 'answers', 'proof'}:
            raise ContractError('Invalid campaign phase identity')
        if event['event'] == 'reserved':
            if rid in seen or not event.get('run_id') or len(event.get('evidence_sha256', '')) != 64:
                raise ContractError('Duplicate or malformed phase reservation')
            money(event.get('amount_usd'))
            for field in ('authorization_sha256', 'protocol_sha256', 'single_writer_receipt_sha256'):
                if len(event.get(field, '')) != 64:
                    raise ContractError('Phase reservation missing integrity binding')
            seen[rid] = event
        else:
            prior = seen.get(rid)
            if (prior is None or prior.get('run_id') != event.get('run_id') or
                    prior.get('phase') != event.get('phase') or prior.get('settled')):
                raise ContractError('Orphan or duplicate phase settlement')
            actual = money(event.get('actual_usd'))
            if (rid in settled or actual > money(prior['amount_usd']) or
                    type(event.get('authenticated_entry_count')) is not int):
                raise ContractError('Invalid phase settlement amount/count')
            if len(event.get('run_budget_ledger_sha256', '')) != 64:
                raise ContractError('Phase settlement missing ledger identity')
            settled.add(rid)


def _accepted_failure_events(data):
    """Validate permanent, exact-entry operator acceptance events.

    Acceptance records only suppress the global *dispatch block* for their
    immutable failed entry. The original reservation continues to contribute
    to ``charged`` and the entry itself is never rewritten.
    """
    events = data.get('failure_dispositions', [])
    if not isinstance(events, list):
        raise ContractError('Invalid failed-request disposition journal')
    rows = {entry['number']: entry for entry in data.get('entries', [])}
    accepted = {}
    for event in events:
        if (not isinstance(event, dict) or
                event.get('disposition') != 'ACCEPTED_UNRECONCILED' or
                event.get('billing_state') != 'UNKNOWN' or
                event.get('liability_retained') is not True or
                event.get('provider_confirmed') is not False):
            raise ContractError('Invalid failed-request disposition')
        number = event.get('number')
        entry = rows.get(number)
        if (type(number) is not int or entry is None or entry.get('status') != 'failed' or
                event.get('candidate') != entry.get('candidate') or
                event.get('question_id') != entry.get('question_id') or
                money(event.get('reservation_dollars')) != money(entry.get('reservation_dollars')) or
                event.get('request_hash') != entry.get('request_hash') or
                event.get('entry_sha256') != digest(entry) or
                len(event.get('authorization_receipt_sha256', '')) != 64 or
                len(event.get('request_archive_sha256', '')) != 64 or
                len(event.get('transport_error_sha256', '')) != 64):
            raise ContractError('Failed-request disposition does not match immutable ledger entry')
        receipt = Path(event.get('authorization_receipt_path', ''))
        try:
            if file_hash(receipt) != event['authorization_receipt_sha256']:
                raise ContractError('Failed-request authorization receipt changed')
        except (OSError, ValueError):
            raise ContractError('Failed-request authorization receipt unavailable') from None
        if number in accepted:
            raise ContractError('Duplicate failed-request disposition')
        accepted[number] = event
    return accepted


def _validate_capacity_events(data):
    events = data.get('capacity_events', [])
    if not isinstance(events, list):
        raise ContractError('Invalid SharedBudget capacity amendment journal')
    dispositions = _accepted_failure_events(data)
    seen = set()
    for event in events:
        if (not isinstance(event, dict) or
                event.get('event') != 'accepted_liability_capacity' or
                event.get('campaign_id') != 'option_c_6e7b8f003a29' or
                event.get('scope') != 'CAMPAIGN_PHASE_RESERVATION_ONLY' or
                event.get('authorization_receipt_sha256') is None or
                len(event.get('authorization_receipt_sha256', '')) != 64):
            raise ContractError('Invalid SharedBudget capacity authorization')
        receipt = Path(event.get('authorization_receipt_path', ''))
        try:
            if file_hash(receipt) != event['authorization_receipt_sha256']:
                raise ContractError('SharedBudget capacity authorization receipt changed')
        except (OSError, ValueError):
            raise ContractError('SharedBudget capacity authorization receipt unavailable') from None
        amount = money(event.get('amount_usd'))
        if (amount > Decimal('0.010526346') or amount <= 0 or
                event.get('referenced_failure_numbers') != [2094, 2104] or
                set(event.get('referenced_failure_numbers', [])) != set(dispositions) or
                sum((money(dispositions[n]['reservation_dollars']) for n in dispositions), Decimal(0)) < amount or
                money(data['working_cap']) + amount > HARD_CAP or event.get('campaign_id') in seen):
            raise ContractError('SharedBudget liability capacity exceeds its exact authorization')
        seen.add(event['campaign_id'])


def _is_accepted_failure(data, entry):
    return entry.get('number') in _accepted_failure_events(data)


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
        self._timeout_exception_ack = None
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
        _validate_phase_events(data.get('phase_events', []))
        _accepted_failure_events(data)
        _validate_capacity_events(data)
        return data

    @staticmethod
    def _phase_reserved(data):
        events = data.get('phase_events', [])
        settled = {event['reservation_id'] for event in events if event['event'] == 'settled'}
        return sum((money(event['amount_usd']) for event in events
                    if event['event'] == 'reserved' and event['reservation_id'] not in settled), Decimal(0))

    @staticmethod
    def _campaign_capacity_extension(data, run_id):
        return sum((money(event['amount_usd']) for event in data.get('capacity_events', [])
                    if event.get('campaign_id') == run_id), Decimal(0))

    def unaccepted_failed_entries(self):
        """Return failed rows that still block every new physical dispatch."""
        with self._locked():
            data = self._read()
            accepted = _accepted_failure_events(data)
            return [entry for entry in data['entries']
                    if entry.get('status') == 'failed' and entry['number'] not in accepted]

    def record_accepted_unreconciled(self, receipt_path: Path):
        """Append an explicit, permanent disposition for named failed entries.

        This does not settle/refund/erase the request or release its reservation.
        It only prevents that exact, user-accepted historical uncertainty from
        deadlocking unrelated later dispatches. New failures remain blocking.
        """
        receipt_path = Path(receipt_path).resolve()
        if (self.workspace_root is None or self.path.resolve() !=
                self.workspace_root / 'outputs/research/backbone_api_budget/global_budget.json' or
                self.workspace_root not in receipt_path.parents):
            raise ContractError('CANONICAL_GLOBAL_BUDGET_REQUIRED: no permanent disposition')
        receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
        if (receipt.get('schema') != 'shared-budget-failed-request-disposition-v1' or
                receipt.get('authorization_source') != 'explicit_user_confirmation' or
                receipt.get('disposition') != 'ACCEPTED_UNRECONCILED' or
                receipt.get('billing_state') != 'UNKNOWN' or
                receipt.get('liability_retained') is not True or
                receipt.get('provider_confirmed') is not False or
                not isinstance(receipt.get('requests'), list) or not receipt['requests']):
            raise ContractError('Explicit accepted-unreconciled authorization receipt required')
        self._require_single_writer()
        with self._locked():
            data = self._read()
            rows = {e['number']: e for e in data['entries']}
            proposed = []
            for request in receipt['requests']:
                number = request.get('number')
                entry = rows.get(number)
                if (type(number) is not int or entry is None or entry.get('status') != 'failed' or
                        entry.get('candidate') != request.get('candidate') or
                        entry.get('question_id') != request.get('question_id') or
                        entry.get('request_hash') != request.get('request_hash') or
                        money(entry.get('reservation_dollars')) != money(request.get('reservation_dollars')) or
                        entry.get('actual_cost') is not None):
                    raise ContractError('Accepted request does not match a failed canonical ledger entry')
                request_path = self.directory / f'request-{number:04d}.json'
                error_path = self.directory / f'transport-error-{number:04d}.json'
                response_path = self.directory / f'response-{number:04d}.json'
                if (not request_path.is_file() or not error_path.is_file() or response_path.exists() or
                        file_hash(request_path) != request.get('request_archive_sha256') or
                        file_hash(error_path) != request.get('transport_error_sha256') or
                        digest(json.loads(request_path.read_text(encoding='utf-8'))) != entry['request_hash']):
                    raise ContractError('Accepted request transport archives do not authenticate')
                proposed.append({'number': number, 'candidate': entry['candidate'],
                    'question_id': entry['question_id'],
                    'reservation_dollars': entry['reservation_dollars'],
                    'request_hash': entry['request_hash'], 'entry_sha256': digest(entry),
                    'request_archive_sha256': file_hash(request_path),
                    'transport_error_sha256': file_hash(error_path)})
            if (sum((money(row['reservation_dollars']) for row in proposed), Decimal(0)) !=
                    money(receipt.get('accepted_liability_dollars'))):
                raise ContractError('Accepted liability total does not match exact failed entries')
            existing = _accepted_failure_events(data)
            for row in proposed:
                prior = existing.get(row['number'])
                if prior and (prior.get('authorization_receipt_sha256') != file_hash(receipt_path) or
                              any(prior.get(k) != v for k, v in row.items())):
                    raise ContractError('Failed request already has a different permanent disposition')
            events = data.setdefault('failure_dispositions', [])
            for row in proposed:
                if row['number'] in existing:
                    continue
                events.append({'disposition': 'ACCEPTED_UNRECONCILED',
                    'billing_state': 'UNKNOWN', 'liability_retained': True,
                    'provider_confirmed': False, **row,
                    'authorization_receipt_path': str(receipt_path),
                    'authorization_receipt_sha256': file_hash(receipt_path)})
            if len(events) != len(existing):
                save(self.path, data)
            return events

    def authorize_campaign_liability_capacity(self, receipt_path: Path):
        """Record a bounded extension against the existing hard-cap margin.

        The extension is usable only by the exact campaign's atomic phase
        reservations. It never increases ordinary call capacity or provider
        credit and cannot push effective exposure above the unchanged hard cap.
        """
        receipt_path = Path(receipt_path).resolve()
        if self.workspace_root is None or self.workspace_root not in receipt_path.parents:
            raise ContractError('CANONICAL_GLOBAL_BUDGET_REQUIRED: no capacity amendment')
        receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
        if (receipt.get('schema') != 'shared-budget-liability-capacity-v1' or
                receipt.get('authorization_source') != 'explicit_user_confirmation' or
                receipt.get('campaign_id') != 'option_c_6e7b8f003a29' or
                receipt.get('scope') != 'CAMPAIGN_PHASE_RESERVATION_ONLY' or
                receipt.get('referenced_failure_numbers') != [2094, 2104]):
            raise ContractError('Capacity extension is not explicitly scoped to this campaign')
        amount = money(receipt.get('amount_usd'))
        if amount <= 0 or amount > Decimal('0.010526346') or self.cap + amount > HARD_CAP:
            raise ContractError('Capacity extension exceeds user authorization or hard-cap margin')
        self._require_single_writer()
        with self._locked():
            data = self._read()
            if set(_accepted_failure_events(data)) != {2094, 2104}:
                raise ContractError('Capacity extension requires both exact accepted liability events')
            events = data.setdefault('capacity_events', [])
            sha = file_hash(receipt_path)
            if events:
                if (len(events) != 1 or events[0].get('authorization_receipt_sha256') != sha or
                        money(events[0].get('amount_usd')) != amount):
                    raise ContractError('Campaign capacity amendment already differs')
                return events[0]
            event = {'event': 'accepted_liability_capacity',
                'campaign_id': receipt['campaign_id'], 'scope': receipt['scope'],
                'amount_usd': str(amount), 'referenced_failure_numbers': [2094, 2104],
                'authorization_receipt_path': str(receipt_path),
                'authorization_receipt_sha256': sha,
                'base_working_cap_unchanged': str(self.cap),
                'hard_cap_unchanged': str(HARD_CAP)}
            data['capacity_events'] = [event]
            _validate_capacity_events(data)
            save(self.path, data)
            return event

    @staticmethod
    def charged(data):
        return (sum((money(e['charged_dollars']) for e in data['legacy']), Decimal(0)) +
                sum((money(e['actual_cost']) if e['status'] == 'completed' and 'actual_cost' in e
                     else max(money(e['reservation_dollars']), money(e.get('actual_cost', 0)))
                     for e in data['entries']), Decimal(0)) +
                sum((money(event['actual_usd']) for event in data.get('phase_events', [])
                     if event['event'] == 'settled'), Decimal(0)))

    def receipt(self):
        with self._locked():
            data = self._read()
            actual = (sum((money(e.get('actual_cost', 0)) for e in data['entries']), Decimal(0)) +
                      sum((money(e['actual_usd']) for e in data.get('phase_events', [])
                           if e['event'] == 'settled'), Decimal(0)))
            held = self._phase_reserved(data)
            accepted = _accepted_failure_events(data)
            campaign_extensions = {e['campaign_id']: e['amount_usd']
                for e in data.get('capacity_events', [])}
            return {'hard_cap': str(HARD_CAP), 'working_cap': str(self.cap),
                    'charged_dollars': str(self.charged(data)),
                    'phase_reserved_dollars': str(held),
                    'remaining_working_dollars': str(max(Decimal(0), self.cap - self.charged(data) - held)),
                    'over_working_cap_dollars': str(max(Decimal(0), self.charged(data) + held - self.cap)),
                    'remaining_hard_capacity_dollars': str(max(Decimal(0), HARD_CAP - self.charged(data) - held)),
                    'accepted_unreconciled_liability_dollars': str(sum((
                        money(event['reservation_dollars']) for event in accepted.values()), Decimal(0))),
                    'campaign_capacity_extensions': campaign_extensions,
                    'new_actual_dollars': str(actual), 'new_api_calls': len(data['entries']),
                    'legacy': data['legacy']}

    def reserve_campaign_phase(self, *, run_id: str, phase: str, amount,
                               authorization: Path, protocol: Path,
                               evidence_sha256: str):
        """Atomically hold one frozen campaign phase in canonical SharedBudget.

        This is an append-only capacity reservation, not an authorization or a
        per-request substitute. Physical requests still use RunBudget. The
        matching settlement is charged from authenticated RunBudget entries.
        """
        from wattbot.common import file_hash
        approval_path, protocol_path = Path(authorization).resolve(), Path(protocol).resolve()
        approval = json.loads(approval_path.read_text(encoding='utf-8-sig'))
        reserve = money(amount)
        if (self.workspace_root is None or approval.get('authorized') is not True or
                approval.get('confirmation_source') != 'explicit_user_confirmation' or
                approval.get('campaign_id') != run_id or approval.get('workspace') != str(self.workspace_root) or
                approval.get('hard_cap') != '2.00' or approval.get('working_cap') != '1.95' or
                approval.get('protocol_sha256') != file_hash(protocol_path) or
                json.loads(protocol_path.read_text(encoding='utf-8-sig')).get('run_id') != run_id or
                len(evidence_sha256) != 64 or phase not in {'planners', 'answers', 'proof'}):
            raise ContractError('CAMPAIGN_PHASE_RESERVATION_SCOPE_INVALID')
        self._require_single_writer()
        reservation_id = f'{run_id}:{phase}'
        with self._locked():
            data = self._read()
            events = data.setdefault('phase_events', [])
            for failed in (entry for entry in data['entries'] if entry['status'] == 'failed'):
                if not _is_accepted_failure(data, failed):
                    if (not self._failed_entry_carried_forward(data, failed) or
                            not self._timeout_exception_candidate_allowed(run_id + '_B')):
                        raise ContractError('Unacknowledged failed SharedBudget request blocks campaign dispatch')
            if any(e.get('reservation_id') == reservation_id for e in events):
                raise ContractError('CAMPAIGN_PHASE_ALREADY_RESERVED')
            if any(e['status'] == 'reserved' for e in data['entries']):
                raise ContractError('UNKNOWN_GLOBAL_REQUEST_LIABILITY')
            phase_capacity = self.cap + self._campaign_capacity_extension(data, run_id)
            if self.charged(data) + self._phase_reserved(data) + reserve > phase_capacity:
                raise ContractError('INSUFFICIENT_BUDGET: campaign phase reservation rejected')
            event = {'event': 'reserved', 'reservation_id': reservation_id,
                'run_id': run_id, 'phase': phase, 'amount_usd': str(reserve),
                'evidence_sha256': evidence_sha256,
                'authorization_sha256': file_hash(approval_path),
                'protocol_sha256': file_hash(protocol_path),
                'single_writer_receipt_sha256': self._single_writer_receipt[1]}
            events.append(event)
            save(self.path, data)
            return event

    def settle_campaign_phase(self, *, run_id: str, phase: str, reservation_id: str,
                              run_budget_ledger: Path, actual_usd):
        """Convert an active phase hold to authenticated settled expenditure."""
        from wattbot.common import file_hash
        ledger_path = Path(run_budget_ledger).resolve()
        expected_path = (self.workspace_root / 'outputs/research/backbone_api_budget/allocations' /
                         ('canonical_' + run_id) / 'global_budget.json').resolve()
        if self.workspace_root is None or ledger_path != expected_path:
            raise ContractError('CAMPAIGN_PHASE_LEDGER_SCOPE_INVALID')
        self._require_single_writer()
        raw = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
        actual = money(actual_usd)
        tags = {'planners': {run_id + '_planner'},
                'answers': {run_id + '_' + arm for arm in ('B', 'BD', 'BF')},
                'proof': {run_id + '_proof'}}[phase]
        rows = [e for e in raw.get('entries', []) if e.get('candidate') in tags]
        if ((not rows and not (phase == 'proof' and actual == 0)) or
                any(e.get('status') != 'completed' for e in rows)):
            raise ContractError('CAMPAIGN_PHASE_NOT_FULLY_SETTLED')
        authenticated_actual = sum((money(e.get('actual_cost', 0)) for e in rows), Decimal(0))
        if actual != authenticated_actual:
            raise ContractError('CAMPAIGN_PHASE_ACTUAL_MISMATCH')
        with self._locked():
            data = self._read()
            events = data.setdefault('phase_events', [])
            prior = [e for e in events if e.get('reservation_id') == reservation_id]
            if (len(prior) != 1 or prior[0].get('event') != 'reserved' or
                    prior[0].get('run_id') != run_id or prior[0].get('phase') != phase):
                raise ContractError('CAMPAIGN_PHASE_RESERVATION_MISSING_OR_SETTLED')
            if actual > money(prior[0]['amount_usd']):
                raise ContractError('CAMPAIGN_PHASE_ACTUAL_EXCEEDED_RESERVE')
            events.append({'event': 'settled', 'reservation_id': reservation_id,
                'run_id': run_id, 'phase': phase, 'actual_usd': str(actual),
                'run_budget_ledger_sha256': file_hash(ledger_path),
                'authenticated_entry_count': len(rows)})
            save(self.path, data)
            return events[-1]

    def _validate_reservation(self, data, candidate, question_id, reserve):
        """Subclass quota checks run inside the same lock as durable reservation."""

    def _failed_entry_carried_forward(self, data, entry):
        """A failed physical attempt blocks dispatch unless a run-scoped policy
        explicitly carries that exact uncertain reservation forward.

        The default is deliberately fail-closed.  Subclasses may authorize a
        single immutable ledger entry; this never changes or releases it.
        """
        ack = getattr(self, '_timeout_exception_ack', None)
        if not ack or entry.get('status') != 'failed':
            return False
        if self.workspace_root is None or self.path.resolve() != (
                self.workspace_root / 'outputs/research/backbone_api_budget/global_budget.json'):
            return False
        try:
            receipt_path, receipt_hash, allowed = ack
            if file_hash(receipt_path) != receipt_hash:
                return False
        except OSError:
            return False
        expected = _AUTHORIZED_UNVERIFIED_TIMEOUTS.get(entry.get('number'))
        if expected is None:
            return False
        return all(entry.get(field) == value for field, value in {
            'number': entry.get('number'), **expected, 'status': 'failed'}.items()) and \
            entry.get('number') in allowed

    def authorize_unverified_timeout_acknowledgment(self, receipt: Path):
        """Acknowledge only the two user-authorized historical timeouts.

        Their failed rows and reservations remain untouched and included in
        ``charged``.  New or modified failed rows continue to fail closed.
        """
        receipt = Path(receipt).resolve()
        self._timeout_exception_ack = None
        if (self.workspace_root is None or self.path.resolve() !=
                self.workspace_root / 'outputs/research/backbone_api_budget/global_budget.json' or
                not receipt.is_relative_to(self.workspace_root)):
            raise ContractError('TIMEOUT_ACK_REQUIRES_CANONICAL_WORKSPACE_RECEIPT')
        try:
            ack = json.loads(receipt.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            raise ContractError('TIMEOUT_ACK_RECEIPT_INVALID') from None
        permitted = ack.get('permitted_candidates')
        suffix_match = bool(ack.get('run_id')) and any(
            permitted == [ack['run_id'] + suffix for suffix in suffixes]
            for suffixes in _TIMEOUT_ACK_CANDIDATE_SUFFIX_SETS)
        if (ack.get('schema') != 1 or ack.get('acknowledgment') != _TIMEOUT_ACKNOWLEDGMENT or
                ack.get('user_authorized') is not True or not ack.get('run_id') or
                ack.get('workspace') != str(self.workspace_root) or
                not suffix_match):
            raise ContractError('TIMEOUT_ACK_SCOPE_INVALID')
        with self._locked():
            data = self._read()
            exact_snapshot = file_hash(self.path) == ack.get('ledger_sha256_at_acknowledgment')
            if not exact_snapshot:
                continuation = ack.get('append_only_ledger_continuation')
                if not self._valid_timeout_ack_continuation(data, ack, continuation):
                    raise ContractError('TIMEOUT_ACK_LEDGER_SNAPSHOT_MISMATCH')
            rows = [e for e in data['entries'] if e.get('number') in _AUTHORIZED_UNVERIFIED_TIMEOUTS]
            if len(rows) != 2:
                raise ContractError('TIMEOUT_ACK_HISTORICAL_ROWS_MISSING')
            expected_rows = []
            for number, expected in _AUTHORIZED_UNVERIFIED_TIMEOUTS.items():
                row = next((e for e in rows if e.get('number') == number), None)
                if row is None or any(row.get(k) != v for k, v in expected.items()) or row.get('status') != 'failed':
                    raise ContractError('TIMEOUT_ACK_HISTORICAL_ROW_MISMATCH')
                expected_rows.append({'number': number, **expected, 'status': 'failed'})
            if ack.get('entries') != expected_rows:
                raise ContractError('TIMEOUT_ACK_ENTRIES_MISMATCH')
        self._timeout_exception_ack = (receipt, file_hash(receipt),
                                       frozenset(_AUTHORIZED_UNVERIFIED_TIMEOUTS))

    def _valid_timeout_ack_continuation(self, data, ack, continuation):
        """Validate a run-local append-only planner suffix after the original ack.

        This does not re-acknowledge any failed call. It only permits resuming
        the exact authorized run when its appended planner responses are
        authenticated and the frozen global budget contract remains unchanged.
        """
        if not isinstance(continuation, dict):
            return False
        run_id = ack.get('run_id')
        try:
            base = continuation['base_entry_count']
            through = continuation['through_entry_count']
            if (continuation.get('schema') != 1 or
                    continuation.get('run_id') != run_id or
                    continuation.get('base_ledger_sha256') != ack.get('ledger_sha256_at_acknowledgment') or
                    type(base) is not int or type(through) is not int or
                    not 0 <= base < through <= len(data['entries'])):
                return False
            static = {key:data[key] for key in ('hard_cap','working_cap','max_calls','legacy')}
            if digest(static) != continuation.get('static_budget_sha256'):
                return False
            suffix = data['entries'][base:through]
            if digest(suffix) != continuation.get('planner_entries_sha256'):
                return False
            qids = continuation.get('question_ids')
            if not isinstance(qids,list) or not qids or len(set(qids)) != len(qids):
                return False
            seen = []
            for entry in suffix:
                if (entry.get('candidate') != run_id + '_planner' or
                        entry.get('status') != 'completed' or
                        entry.get('question_id') not in qids or
                        money(entry.get('actual_cost',0)) > money(entry['reservation_dollars'])):
                    return False
                number = entry['number']
                request_path = self.directory / f'request-{number:04d}.json'
                response_path = self.directory / f'response-{number:04d}.json'
                request = json.loads(request_path.read_text(encoding='utf-8'))
                response = json.loads(response_path.read_text(encoding='utf-8'))
                if digest(request) != entry.get('request_hash'):
                    return False
                validate_replay_response(entry,response)
                seen.append(entry['question_id'])
            if len(seen) != len(set(seen)):
                return False
            # Any later ledger additions must belong to this same frozen run.
            permitted = set(ack.get('permitted_candidates', []))
            if run_id + '_planner' not in permitted:
                return False
            if any(entry.get('candidate') not in permitted or entry.get('question_id') not in qids
                   for entry in data['entries'][through:]):
                return False
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError, ContractError):
            return False
        return True

    def _timeout_exception_candidate_allowed(self, candidate):
        ack = getattr(self, '_timeout_exception_ack', None)
        if not ack or candidate not in json.loads(ack[0].read_text(encoding='utf-8')).get('permitted_candidates', []):
            return False
        try:
            return file_hash(ack[0]) == ack[1]
        except OSError:
            return False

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
            if any((e['status'] == 'failed' and
                    (not _is_accepted_failure(data, e) and
                     (not self._failed_entry_carried_forward(data, e) or
                     (getattr(self, '_timeout_exception_ack', None) is not None and
                      not self._timeout_exception_candidate_allowed(candidate))))) or
                   (e['status'] == 'completed' and
                    money(e.get('actual_cost', 0)) > money(e['reservation_dollars']))
                   for e in data['entries']):
                raise ContractError('Uncertain/failed charge; halt all candidates')
            if any(e['status'] == 'reserved' and e['number'] not in self._active for e in data['entries']):
                raise ContractError('Unknown in-flight request requires reconciliation')
            prior_calls = sum(e['calls'] for e in data['legacy'])
            if (prior_calls + len(data['entries']) >= self.max_calls or
                    self.charged(data) + self._phase_reserved(data) + reserve > self.cap):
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
                data['entries'][n - 1]['remaining_working_dollars'] = str(
                    self.cap - self.charged(data) - self._phase_reserved(data))
                save(self.path, data)
                self._active.discard(n)
