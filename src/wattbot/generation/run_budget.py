"""Run-scoped allocations using the existing canonical journal/transport contract.

No authorization is inferred from configuration or a dry-run. Historical journals
are immutable anchors; new requests live in a distinct canonical allocation.
Unknown charges retain reservations and block resume. No automatic HTTP retry.
"""
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import json

from wattbot.generation.api_budget import SharedBudget, money
from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import run_lock, save
from wattbot.generation.campaign_authorization import campaign_state, runtime_protocol


def bounded_caps_valid(approval, forecast):
    """Validate the opt-in lower-dollar mode without altering request bounds."""
    try:
        working = money(approval['working_cap'])
        hard = money(approval['hard_cap'])
        reserve = money(approval['reserve'])
        maximum = money(approval['maximum_actual_spend_usd'])
        return (reserve == money('0.05') and hard == maximum and working + reserve == hard and
                0 < working <= money(forecast['required_working_cap']) and
                hard <= money(forecast['required_total_allocation']) and hard <= money('0.60'))
    except (KeyError, TypeError, ValueError):
        return False


def expected_run_candidates(protocol):
    """Return native/proof permissions without eagerly touching legacy fields."""
    candidates = protocol.get('permitted_candidates')
    if candidates is None and 'native_tag' in protocol and 'scientific_tag' in protocol:
        candidates = [protocol['native_tag'], protocol['scientific_tag']]
    call_limits = protocol.get('candidate_call_limits')
    if call_limits is None and 'native_tag' in protocol and 'scientific_tag' in protocol:
        call_limits = {protocol['native_tag']: 2, protocol['scientific_tag']: 2}
    return candidates, call_limits


def latest_live_preflight(output):
    """Resolve the current live receipt through an append-only hash chain."""
    output = Path(output)
    current = output / 'live_preflight.json'
    if not current.is_file():
        raise ContractError('Fresh credit/route preflight required')
    revisions = sorted(output.glob('LIVE_PREFLIGHT_REVISION_*.json'))
    for expected_number, path in enumerate(revisions, start=1):
        try:
            revision = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError) as exc:
            raise ContractError('Live preflight revision is unreadable') from exc
        if (path.name != f'LIVE_PREFLIGHT_REVISION_{expected_number:03d}.json' or
                revision.get('revision') != expected_number or
                revision.get('previous_receipt_sha256') != file_hash(current)):
            raise ContractError('Live preflight revision chain is invalid')
        current = path
    return current


def latest_offline_validation(output):
    """Read the newest offline receipt, validating append-only links to base."""
    output = Path(output)
    base = output / 'offline_validation.json'
    if not base.is_file():
        raise ContractError('Canonical offline validation required')
    try:
        original = json.loads(base.read_text(encoding='utf-8-sig'))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError('Offline validation receipt is unreadable') from exc
    current = original
    revisions = sorted(output.glob('OFFLINE_VALIDATION_REVISION_*.json'))
    for expected_number, path in enumerate(revisions, start=1):
        try:
            revision = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError) as exc:
            raise ContractError('Offline validation revision is unreadable') from exc
        updated = revision.get('updated_receipt')
        if (path.name != f'OFFLINE_VALIDATION_REVISION_{expected_number:03d}.json' or
                revision.get('revision') != expected_number or
                revision.get('previous_receipt_sha256') != file_hash(base) or
                not isinstance(updated, dict)):
            raise ContractError('Offline validation revision chain is invalid')
        immutable_keys = set(original) - {'protocol_sha256'}
        if any(updated.get(key) != original.get(key) for key in immutable_keys):
            raise ContractError('Offline validation revision changed test/preflight results')
        current = updated
    return current


def valid_authorization_successor(output, ledger_authorization_sha256, current_authorization_sha256):
    """Allow only hash-linked run authorization revisions with unchanged spend scope.

    Request-bound amendments may follow only 128000→160000→256000;
    protocol/source-only revisions may change their protocol hash. Budget dollars,
    request count, cohort, route, model and permitted candidates must stay fixed.
    """
    output = Path(output)
    paths = [output / 'authorization.json'] + sorted(output.glob('AUTHORIZATION_REVISION_*.json'))
    prior = None
    anchor_index = None
    current_index = None
    bound_amendments = 0
    allowed_bound_steps = {(128000, 160000), (160000, 256000)}
    seen_bound_steps = set()
    for index, path in enumerate(paths):
        if not path.is_file():
            continue
        try:
            current = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError):
            return False
        current_hash = file_hash(path)
        if index == 0:
            if current.get('_revision') is not None:
                return False
        else:
            revision = current.get('_revision') or {}
            if revision.get('previous_authorization_sha256') != file_hash(paths[index - 1]):
                return False
            left = {k: v for k, v in prior.items() if k not in {'_revision', 'protocol_sha256'}}
            right = {k: v for k, v in current.items() if k not in {'_revision', 'protocol_sha256'}}
            old_limits = dict(left.get('limits', {})); new_limits = dict(right.get('limits', {}))
            old_request = old_limits.pop('max_request_bytes', None)
            new_request = new_limits.pop('max_request_bytes', None)
            if 'limits' in left:
                left['limits'] = old_limits
            if 'limits' in right:
                right['limits'] = new_limits
            if left != right:
                return False
            if old_request != new_request:
                bound = revision.get('request_bound_amendment') or {}
                step = (old_request, new_request)
                if (step not in allowed_bound_steps or step in seen_bound_steps or
                        bound.get('old_bytes') != old_request or bound.get('new_bytes') != new_request or
                        bound.get('physical_request_ceiling') not in (None, current.get('maximum_physical_requests'))):
                    return False
                seen_bound_steps.add(step)
                bound_amendments += 1
                if bound_amendments > len(allowed_bound_steps):
                    return False
            elif revision.get('request_bound_amendment') not in (None, {}):
                return False
        if current_hash == ledger_authorization_sha256:
            anchor_index = index
        if current_hash == current_authorization_sha256:
            current_index = index
        prior = current
    return anchor_index is not None and current_index is not None and anchor_index <= current_index


class RunBudget(SharedBudget):
    def __init__(self, root, output, authorization):
        self.workspace_root = Path(root).resolve()
        self.output = Path(output).resolve()
        self.authorization = Path(authorization).resolve()
        self.authorization_hash = file_hash(self.authorization)
        self.approval = json.loads(self.authorization.read_text())
        self.protocol_path = self.output / 'protocol.json'
        self.protocol = runtime_protocol(self.workspace_root, self.output)
        a, p = self.approval, self.protocol
        # Evaluate legacy fallbacks lazily. Dict.get evaluates its default
        # argument eagerly, which made native-only protocols without a
        # scientific/proof tag fail even when they declared explicit permitted
        # candidates and call limits.
        expected_candidates, expected_call_limits = expected_run_candidates(p)
        self.campaign = None
        self.external_liability = money('0')
        if a.get('budget_mode') == 'progressive_campaign':
            self.campaign_path = Path(a['campaign_authorization']).resolve()
            self.campaign_hash = file_hash(self.campaign_path)
            self.campaign = json.loads(self.campaign_path.read_text())
            original = self.campaign
            self.amendment_state = campaign_state(self.workspace_root, self.campaign_path, self.campaign_hash)
            self.campaign = self.amendment_state['effective']
            self.external_liability = self.amendment_state['liability']
            c = self.campaign
            if p['run_id'] in self.amendment_state['grants'] and a.get('campaign_amendment_sha256') != self.amendment_state['head_sha256']:
                raise ContractError('Explicit amended run authorization required')
            if (self.campaign_hash != a.get('campaign_authorization_sha256') or
                    c.get('authorized') is not True or c.get('confirmation_source') != 'explicit_user_confirmation' or
                    not c.get('confirmation') or c.get('workspace') != str(self.workspace_root) or
                    c.get('working_cap') != '2.50' or c.get('hard_cap') != '3.00' or c.get('reserve') != '0.50' or
                    c.get('maximum_physical_requests') != 1280 or
                    c.get('runs', {}).get(p['run_id']) != {'output': str(self.output),
                        'protocol_sha256': file_hash(self.protocol_path), 'question_ids': p['question_ids'],
                        'permitted_candidates': expected_candidates,
                        'maximum_physical_requests': p['forecast']['maximum_physical_requests'], 'cohort': p['cohort']} or
                    p.get('profile') != 'candidate' or a.get('campaign_id') != c.get('campaign_id')):
                raise ContractError('Explicit shared $3 campaign authorization/protocol required')
            if (len(original['runs']) != 2 or sorted(v['cohort'] for v in original['runs'].values()) != ['full', 'smoke'] or
                    sum(v['maximum_physical_requests'] for v in original['runs'].values()) != 1280 or
                    any(len(v['question_ids']) != (3 if v['cohort'] == 'smoke' else 317) for v in original['runs'].values())):
                raise ContractError('Campaign must contain exactly one 3-question smoke and one full317 run')
        caps_valid = (a.get('working_cap') == p['forecast'].get('required_working_cap') and
                      a.get('hard_cap') == p['forecast'].get('required_total_allocation') and a.get('reserve') == '0.05')
        if a.get('budget_mode') == 'bounded_incremental':
            # A bounded allocation may stop a prepared run early. Physical request
            # limits and per-request reservations remain frozen in the protocol;
            # only the cumulative dollars available to SharedBudget are reduced.
            caps_valid = bounded_caps_valid(a, p['forecast'])
        if self.campaign:
            caps_valid = (a.get('working_cap') == '2.50' and a.get('hard_cap') == '3.00' and a.get('reserve') == '0.50')
        if (a.get('budget_mode') not in (None, 'bounded_incremental') or
                a.get('authorized') is not True or a.get('confirmation_source') != 'explicit_user_confirmation' or
                not a.get('confirmation') or a.get('workspace') != str(self.workspace_root) or
                a.get('output') != str(self.output) or a.get('protocol_sha256') != file_hash(self.protocol_path) or
                a.get('question_ids') != p['question_ids'] or a.get('limits') != p['limits'] or
            a.get('provider') != 'Wafer' or a.get('permitted_candidates') != expected_candidates or
            a.get('candidate_call_limits', expected_call_limits) != expected_call_limits or
                a.get('maximum_physical_requests') != p['forecast']['maximum_physical_requests'] or
                not caps_valid):
            raise ContractError('Explicit run-specific authorization required; drafts cannot dispatch')
        if a.get('budget_mode') == 'bounded_incremental' and (
                p.get('profile') != 'semantic_candidate' or
                not str(p.get('cohort', '')).startswith('development-manifest:') or
                len(p.get('question_ids', [])) > 20 or self.campaign):
            raise ContractError('Bounded incremental authorization is limited to semantic development manifests of at most 20 questions')
        self.cap = money(a['working_cap'])
        self.hard_cap = money(a['hard_cap'])
        self.max_calls = self.campaign['maximum_physical_requests'] if self.campaign else a['maximum_physical_requests']
        self.canonical = self.workspace_root / 'outputs/research/backbone_api_budget'
        allocation = 'campaign_' + self.campaign['campaign_id'] if self.campaign else 'canonical_' + p['run_id']
        if not allocation.replace('_', '').isalnum():
            raise ContractError('Invalid allocation identity')
        self.directory = self.canonical / 'allocations' / allocation
        self.path = self.directory / 'global_budget.json'
        self._active = set()
        self._single_writer_receipt = None
        self._fidelity_receipt = None
        self._verify_preflight()
        self.directory.mkdir(parents=True, exist_ok=True)
        with self._locked():
            if not self.path.exists():
                save(self.path, {'schema': 1, 'allocation': allocation,
                     'hard_cap': str(self.hard_cap), 'working_cap': str(self.cap),
                     'max_calls': self.max_calls, 'authorization_sha256': self.campaign_hash if self.campaign else self.authorization_hash,
                     'legacy': [], 'entries': []})
            data = self._read()
            if any(e['status'] != 'completed' for e in data['entries']):
                raise ContractError('Unknown/failed charge retained; reconcile before resume')
        ownership = self.workspace_root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json'
        if 'ownership_receipt' in a:
            ownership = Path(a['ownership_receipt']).resolve()
            if (not ownership.is_relative_to(self.output) or
                    file_hash(ownership) != a.get('ownership_receipt_sha256')):
                raise ContractError('Run-local single-writer receipt changed')
        self.authorize_single_writer(ownership)

    @contextmanager
    def _locked(self):
        with self._mutex:
            try:
                with run_lock(self.canonical):
                    yield
            except FileExistsError:
                raise ContractError('Canonical accounting lock busy; no dispatch') from None

    def _verify_preflight(self):
        if (self.output / 'route_violation.json').exists():
            raise ContractError('Prior serving-route violation requires explicit review; no resume')
        if file_hash(self.authorization) != self.authorization_hash:
            raise ContractError('Run authorization changed')
        if self.campaign and file_hash(self.campaign_path) != self.campaign_hash:
            raise ContractError('Shared campaign authorization changed')
        if self.campaign:
            state = campaign_state(self.workspace_root, self.campaign_path, self.campaign_hash)
            if state['index']['records'] and json.loads(latest_live_preflight(self.output).read_text()).get('campaign_amendment_sha256') != state['head_sha256']:
                raise ContractError('Campaign amendment changed; repeat live preflight')
        live = json.loads(latest_live_preflight(self.output).read_text(encoding='utf-8-sig'))
        if (live.get('passed') is not True or live['authorization_sha256'] != self.authorization_hash or
                live['protocol_sha256'] != file_hash(self.protocol_path) or
                money(live['available_after_holds']) < money(live.get('remaining_allocation_required', self.hard_cap))):
            raise ContractError('Fresh credit/route preflight required')
        checked = datetime.fromisoformat(live['checked_at'])
        if not self.campaign and (datetime.now(timezone.utc) - checked).total_seconds() > 3600:
            raise ContractError('Live credit/route preflight expired; repeat before dispatch')
        for path, sha in live['historical_ledger_hashes'].items():
            if file_hash(Path(path)) != sha:
                raise ContractError('Historical liabilities changed; repeat live preflight')
        tests = latest_offline_validation(self.output)
        if tests.get('passed') is not True or tests['protocol_sha256'] != file_hash(self.protocol_path):
            raise ContractError('Canonical offline validation required')
        # Full candidate inference needs a successful real E2E smoke on identical
        # runtime source/profile/index/limits; a proof-head pilot is insufficient.
        if self.protocol['cohort'] == 'full' and self.protocol['profile'] == 'candidate':
            path = Path(self.approval.get('smoke_receipt', ''))
            expected = self.approval.get('smoke_receipt_sha256')
            if not path.is_file() or file_hash(path) != expected:
                raise ContractError('Successful candidate end-to-end smoke receipt required')
            smoke = json.loads(path.read_text())
            if (smoke.get('actual_end_to_end_inference') is not True or smoke.get('passed') is not True or
                    smoke.get('compatibility_digest') != self.protocol['compatibility_digest'] or
                    smoke.get('question_ids') != ['q222', 'q243', 'q133']):
                raise ContractError('Candidate smoke/profile/source compatibility failed')
            if self.campaign:
                review_path = Path(self.approval.get('smoke_review', ''))
                if (not review_path.is_file() or file_hash(review_path) != self.approval.get('smoke_review_sha256') or
                        json.loads(review_path.read_text()).get('passed') is not True or
                        json.loads(review_path.read_text()).get('smoke_receipt_sha256') != expected):
                    raise ContractError('Campaign requires independently graded smoke answers/citations')
            base = path.parent
            smoke_protocol_path = base / 'protocol.json'
            if file_hash(smoke_protocol_path) != smoke.get('protocol_sha256'):
                raise ContractError('Smoke protocol changed')
            smoke_protocol = json.loads(smoke_protocol_path.read_text())
            if (smoke_protocol.get('cohort') != 'smoke' or smoke_protocol.get('profile') != 'candidate' or
                    smoke_protocol.get('compatibility_digest') != self.protocol['compatibility_digest']):
                raise ContractError('Smoke receipt belongs to a different configuration')
            for identifier, sha in smoke['checkpoint_hashes'].items():
                result_path = base / 'questions' / (identifier + '.json')
                if file_hash(result_path) != sha:
                    raise ContractError('Smoke checkpoint changed')
                result = json.loads(result_path.read_text())
                if result.get('mock_inference') is not False or result.get('protocol_sha256') != smoke['protocol_sha256']:
                    raise ContractError('Real canonical smoke checkpoint required')
                calls = result.get('native_calls', []) + result.get('scientific_calls', [])
                if not calls or not all(c.get('response_id') for c in calls):
                    raise ContractError('Real smoke call receipts required')

    def _read(self):
        data = json.loads(self.path.read_text())
        if getattr(self, 'campaign', None):
            state = campaign_state(self.workspace_root, self.campaign_path, self.campaign_hash)
            self.campaign = state['effective']
            self.external_liability = state['liability']
        if (data.get('schema') != 1 or money(data['hard_cap']) != self.hard_cap or
                money(data['working_cap']) != self.cap or data['max_calls'] != self.max_calls or
                data['legacy']):
            raise ContractError('Run budget journal changed')
        ledger_auth = data.get('authorization_sha256')
        if getattr(self, 'campaign', None):
            if ledger_auth != self.campaign_hash:
                raise ContractError('Run budget journal changed')
        elif ledger_auth != self.authorization_hash and not valid_authorization_successor(
                self.output, ledger_auth, self.authorization_hash):
            raise ContractError('Run budget journal authorization has no valid append-only successor')
        allowed = {tag: set(self.protocol['question_ids']) for tag in self.approval['permitted_candidates']}
        if getattr(self, 'campaign', None):
            allowed = {tag: set(run['question_ids']) for run in self.campaign['runs'].values() for tag in run['permitted_candidates']}
        for n, entry in enumerate(data['entries'], 1):
            if (entry.get('number') != n or entry.get('status') not in {'reserved', 'completed', 'failed'} or
                    entry['candidate'] not in allowed or entry['question_id'] not in allowed[entry['candidate']]):
                raise ContractError('Invalid run-scoped journal')
            money(entry['reservation_dollars'])
            if 'actual_cost' in entry:
                money(entry['actual_cost'])
        return data

    def charged(self, data):
        return SharedBudget.charged(data) + getattr(self, 'external_liability', money('0'))

    def _validate_reservation(self, data, candidate, question_id, reserve):
        entries = data['entries']
        if self.campaign:
            state = campaign_state(self.workspace_root, self.campaign_path, self.campaign_hash)
            if len(entries) + state['liability_requests'] >= self.max_calls:
                raise ContractError('INSUFFICIENT_BUDGET: cumulative physical request ceiling')
        stage_limit = self.protocol.get('candidate_call_limits', {}).get(candidate, 2)
        if sum(e['candidate'] == candidate and e['question_id'] == question_id for e in entries) >= stage_limit:
            raise ContractError('Per-stage physical request bound exceeded')
        if sum(e['candidate'] in self.approval['permitted_candidates'] for e in entries) >= self.approval['maximum_physical_requests']:
            raise ContractError('Run physical request ceiling reached within shared campaign')

    def receipt(self):
        with self._locked():
            data = self._read()
            return {'hard_cap': str(self.hard_cap), 'working_cap': str(self.cap), 'reserve': self.approval.get('reserve', '0.05'),
                    'charged_dollars': str(self.charged(data)), 'physical_requests': len(data['entries']),
                    'accepted_historical_liability': str(self.external_liability),
                    'accepted_historical_requests': self.amendment_state['liability_requests'] if self.campaign else 0,
                    'remaining_working_dollars': str(self.cap - self.charged(data)),
                    'maximum_physical_requests': self.max_calls, 'directory': str(self.directory)}

    def call(self, candidate, question_id, limits, kwargs, *, pricing_verified=False, transport=None):
        if transport is not None:
            raise ContractError('Canonical live entrypoint does not accept a replacement HTTP transport')
        self._verify_preflight()
        self._require_single_writer()
        from wattbot.native.submission_run import verify_sources
        verify_sources(self.protocol)
        if candidate not in self.approval['permitted_candidates'] or question_id not in self.protocol['question_ids']:
            raise ContractError('Question/candidate is outside the authorized run')
        expected = dict(self.protocol['limits'])
        if candidate == self.protocol['native_tag']:
            expected['max_output_tokens'] = self.protocol['native_max_output_tokens']
        elif candidate == self.protocol.get('semantic_planner_tag'):
            expected = self.protocol['semantic_runtime']['planner']['limits']
        elif candidate == self.protocol.get('semantic_assessor_tag'):
            expected = self.protocol['semantic_runtime']['assessor']['limits']
        if asdict(limits) != expected:
            raise ContractError('Fixed model/request limits changed')
        from wattbot.generation.openrouter_resume import WaferLimit
        if not isinstance(limits, WaferLimit):
            raise ContractError('Pinned Wafer routing required')
        if kwargs.get('temperature', 0) != 0 or kwargs.get('reasoning', {'enabled': False}) != {'enabled': False}:
            raise ContractError('Frozen decoding settings changed')
        with self._locked():
            entries = self._read()['entries']
            per_stage = [e for e in entries if e['candidate'] == candidate and e['question_id'] == question_id]
            stage_limit = self.protocol.get('candidate_call_limits', {}).get(candidate, 2)
            if len(per_stage) >= stage_limit:
                raise ContractError('Per-stage physical request bound exceeded')
            phase_entries = [e for e in entries if e['candidate'] in self.approval['permitted_candidates']]
            if len(phase_entries) >= self.approval['maximum_physical_requests']:
                raise ContractError('Run physical request ceiling reached within shared campaign')
        if self.campaign:
            _, liability = limits.request(kwargs)
            # Free authenticated account/route GETs before every physical POST.
            # SharedBudget then atomically reserves liability under the canonical
            # lock against actual completed spend plus all outstanding holds.
            from wattbot.native.submission_run import canonical_credit_route
            credit = canonical_credit_route(self.workspace_root, self.protocol, self.approval, self.directory / 'global_budget.json')
            if liability + money(self.campaign['reserve']) > money(credit['available_after_holds']):
                raise ContractError('INSUFFICIENT_ACCOUNT_CREDIT: next liability plus campaign safety reserve cannot fit')
            save(self.output / 'dispatch_credit.json', credit)
        from wattbot.generation.transport import bounded_call
        # Reuse SharedBudget's durable reservation, response validation, unknown
        # liability handling and request journal; only this scoped guard dispatches.
        result = super().call(candidate, question_id, limits, kwargs,
                              pricing_verified=True, transport=bounded_call)
        if self.campaign:
            save(self.campaign_path.parent / 'spending.json', self.receipt())
        if result.get('provider') != 'Wafer':
            save(self.output / 'route_violation.json', {'provider': result.get('provider'),
                'response_id': result.get('id'), 'action': 'halt; charge retained'})
            raise ContractError('Serving provider differed from the pinned route; halt')
        return result
