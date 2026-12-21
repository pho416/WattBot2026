"""One explicitly authorized q145 recovery, within the original submission cap."""
import argparse
import asyncio
from decimal import Decimal
from functools import partial
import os
from pathlib import Path
import time

from wattbot.generation.api_budget import ModelLimit, SharedBudget, money
from wattbot.common import file_hash, load_metadata
from wattbot.contracts import ContractError, Question
from wattbot.generation.openrouter_resume import CircuitBudget, WaferLimit, load_openrouter
from wattbot.native.production_run import configure_native_environment
from wattbot.native.scientific_run import read
from wattbot.storage import run_lock, save
from wattbot.generation.submission_budget import ReplayBudgetView, submission_transport
from wattbot.submission.csv_export import load_test, prediction_row, validate_rows
from wattbot.native.submission_run import SubmissionKohakuWattBot, SubmissionNativeBudget, SubmissionProofCompletion, current_worker_check, export, free_get, save_once, verify_sources


def no_competing_worker():
    current_worker_check()
    for directory in Path('/proc').glob('[0-9]*'):
        try:
            if directory.stat().st_uid != os.getuid() or int(directory.name) == os.getpid():
                continue
            arguments = (directory / 'cmdline').read_bytes().decode(errors='replace').split('\x00')
            if arguments and 'python' in Path(arguments[0]).name and any(
                    marker in ' '.join(arguments) for marker in
                    ('wattbot.generation.openrouter_resume', 'wattbot_research.modelapi', 'wattbot_research.q145_recovery')):
                raise ContractError('Another submission inference worker is active')
        except (OSError, ValueError):
            continue


def verify_checkpoints(trial, protocol, hashes):
    if set(hashes) != set(protocol['question_ids']) - {'q145'}:
        raise ContractError('Expected exactly 316 checkpoints, missing only q145')
    if {path.stem for path in (trial / 'questions').glob('*.json')} != set(hashes):
        raise ContractError('Unexpected prediction checkpoint set')
    if any(file_hash(trial / 'questions' / (identifier + '.json')) != digest
            for identifier, digest in hashes.items()):
        raise ContractError('Existing completed checkpoint changed')


class RecoveryBudget(CircuitBudget):
    def __init__(self, root, authorization, route, recovery):
        self.recovery_path = Path(recovery)
        self.recovery_hash = file_hash(self.recovery_path)
        self.recovery = read(self.recovery_path)
        super().__init__(root, authorization, route)
        self.circuit_path = self.recovery_path.parent / 'circuit.json'

    def guard_recovery(self, data, question_id, reservation):
        approval = self.recovery
        if (file_hash(self.recovery_path) != self.recovery_hash or
                file_hash(Path(__file__)) != approval['implementation_sha256'] or
                approval['confirmation_source'] != 'explicit_user_confirmation' or
                approval['question_id'] != 'q145' or question_id != 'q145' or
                approval['maximum_new_physical_requests'] != 8 or
                money(approval['maximum_new_conservative_exposure']) != Decimal('.15') or
                approval['original_hard_cap'] != '4.00' or approval['reserve'] != '0.40'):
            raise ContractError('Narrow q145 recovery authorization changed')
        baseline = read(self.recovery_path.parent / 'ledger_before.json')
        if file_hash(self.recovery_path.parent / 'ledger_before.json') != approval['ledger_before_sha256']:
            raise ContractError('Historical ledger snapshot changed')
        count = len(baseline['entries'])
        if data['entries'][:count] != baseline['entries']:
            raise ContractError('Historical entries changed during recovery')
        added = data['entries'][count:]
        if any(entry['question_id'] != 'q145' for entry in added):
            raise ContractError('Recovery scope includes another question')
        if len(added) >= 8:
            raise ContractError('New recovery physical request ceiling reached')
        reserved = sum((money(entry['reservation_dollars']) for entry in added), Decimal(0))
        if reserved + reservation > Decimal('.15'):
            raise ContractError('New recovery conservative exposure ceiling reached')
        if any(entry['status'] != 'completed' for entry in added):
            raise ContractError('Unresolved new recovery attempt; no automatic retry')
        if sum(entry['question_id'] == 'q145' and entry['status'] == 'uncertain'
                for entry in data['entries']) >= self.maximum_unknown_attempts_per_question:
            raise ContractError('Unknown-liability ceiling retained')
        new_exposure = self.charged(data) - money(self.route['baseline_guarded_exposure'])
        if new_exposure + reservation > money(self.route['available_new_account_exposure']):
            raise ContractError('Account credit bound reached after original liabilities')
        if self.charged(data) - money(approval['baseline_guarded_exposure']) + reservation > money(approval['available_new_credit']):
            raise ContractError('Fresh account credit bound reached')

    def call(self, candidate, question_id, limits, kwargs, **options):
        self._require_fidelity()
        self._require_single_writer()
        if (candidate not in self.approval['permitted_candidates'] or
                limits.model != self.approval['model'] or not isinstance(limits, WaferLimit) or
                file_hash(self.route_path) != self.route_hash or
                read(self.route_path.parent.parent / 'active_provider.json')['provider'] != 'openrouter.ai'):
            raise ContractError('Recovery production/provider/model boundary changed')
        if self.circuit_path.exists():
            raise ContractError('Recovery circuit open; intervention required after cooldown')
        body, reservation = limits.request(kwargs)
        with self._locked():
            data = self._read()
            self.guard_recovery(data, question_id, reservation)
            before = len(data['entries'])
            save(self.recovery_path.parent / 'dispatch.json', {
                'authorization_sha256': self.recovery_hash, 'request_number': before + 1,
                'question_id': question_id, 'candidate': candidate,
                'provider': 'Wafer', 'model': limits.model,
                'reservation_dollars': str(reservation), 'historical_attempts_retained': 8})
        try:
            response = SharedBudget.call(self, candidate, question_id, limits, kwargs,
                pricing_verified=True, transport=partial(submission_transport, directory=self.directory))
            if response.get('provider') != 'Wafer':
                raise ContractError('Recovery response did not confirm Wafer')
            return response
        except BaseException as error:
            with self._locked():
                data = self._read()
                latest = data['entries'][-1] if len(data['entries']) > before else None
                if latest and latest['status'] == 'failed':
                    try:
                        self._hold_timeout(data, latest['number'])
                        save(self.path, data)
                    except ContractError:
                        pass
                rate_limited = latest is not None and latest['status'] == 'rate_limited'
                not_before = time.time() + 900
                if rate_limited:
                    review = read(self.directory / f'rate-limit-review-{latest["number"]:04d}.json')
                    not_before = max(not_before, review['not_before'])
                save(self.circuit_path, {'state': 'open', 'not_before': not_before,
                    'rate_limited': rate_limited, 'automatic_retries': 0,
                    'request_number': latest['number'] if latest else None,
                    'error_type': type(error).__name__, 'liabilities_retained': True})
            raise


class RecoveryBot(SubmissionKohakuWattBot):
    async def refine_native(self, question, native, *, complete=None):
        complete = SubmissionProofCompletion(self.budget, WaferLimit(**self.recovery_limits),
            self.scientific_tag, question.id)
        return await super().refine_native(question, native, complete=complete)


async def run(root):
    root = Path(root).resolve()
    trial = root / 'outputs/submission/trial_01'
    output = trial / 'openrouter_return/q145_recovery'
    output.mkdir(exist_ok=True)
    no_competing_worker()
    load_openrouter(root)
    protocol = read(trial / 'protocol.json')
    verify_sources(protocol)
    hashes = read(trial / 'checkpoint_hashes.json')
    fields, originals = load_test(root)
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    original = next(row for row in originals if row['id'] == 'q145')
    with run_lock(trial):
        verify_checkpoints(trial, protocol, hashes)
        for existing in originals:
            if existing['id'] == 'q145':
                continue
            checkpoint = read(trial / 'questions' / (existing['id'] + '.json'))
            if checkpoint.get('protocol_sha256') not in [file_hash(trial / 'protocol.json')] + protocol.get('compatible_prior_protocols', []):
                raise ContractError('Completed checkpoint has incompatible production protocol')
            validate_rows(fields, [prediction_row(existing, checkpoint, metadata, protocol['pdf_hashes'])],
                [existing], metadata, expected_rows=1)
        if (output / 'authorization.json').exists():
            raise ContractError('Recovery operation already initiated; inspect persisted state, do not recreate authorization')
        base = CircuitBudget(root, trial / 'allocation_authorization.json', trial / 'openrouter_return/route.json')
        data = base._read()
        old_attempts = [entry for entry in data['entries'] if entry['question_id'] == 'q145']
        if len(old_attempts) != 8:
            raise ContractError('Unexpected q145 historical attempt count')
        endpoints = free_get('https://openrouter.ai/api/v1/models/' + protocol['limits']['model'] + '/endpoints')['data']['endpoints']
        eligible = [endpoint for endpoint in endpoints if endpoint.get('provider_name') == 'Wafer'
            and endpoint.get('status') == 0
            and money(endpoint['pricing']['prompt']) * 1000000 <= money(protocol['limits']['input_per_million'])
            and money(endpoint['pricing']['completion']) * 1000000 <= money(protocol['limits']['output_per_million'])]
        if not eligible:
            raise ContractError('Verified Wafer same-model price-limited route unavailable')
        credits = free_get('https://openrouter.ai/api/v1/credits', authenticated=True)['data']
        available = money(credits['total_credits']) - money(credits['total_usage'])
        actual = sum((money(entry.get('actual_cost', 0)) for entry in data['entries']), Decimal(0))
        available_new = available - Decimal('.20') - Decimal('.162631') - Decimal('.40') - (base.charged(data) - actual)
        if available_new < Decimal('.15') or base.cap - base.charged(data) < Decimal('.15'):
            raise ContractError('Recovery maximum cannot be reserved within credit/global limits')
        save_once(output / 'ledger_before.json', data)
        save_once(output / 'checkpoints_before.json', hashes)
        save_once(output / 'route_credit_check.json', {'eligible_endpoints': eligible,
            'account_credits': credits, 'available_new_credit_after_holds_and_reserves': str(available_new),
            'checked_at': time.time(), 'paid_health_calls': 0})
        save_once(output / 'authorization.json', {'confirmation_source': 'explicit_user_confirmation',
            'confirmation': 'User authorizes ONE q145 recovery operation; maximum 8 NEW physical requests and $0.15 NEW conservative exposure under existing $4 allocation, retaining historical eight attempts and liabilities.',
            'question_id': 'q145', 'maximum_new_physical_requests': 8,
            'maximum_new_conservative_exposure': '.15', 'original_hard_cap': '4.00', 'reserve': '0.40',
            'provider': 'openrouter.ai', 'serving_provider': 'Wafer', 'model': protocol['limits']['model'],
            'ledger_before_sha256': file_hash(output / 'ledger_before.json'),
            'checkpoints_before_sha256': file_hash(output / 'checkpoints_before.json'),
            'implementation_sha256': file_hash(Path(__file__)),
            'historical_request_numbers': [entry['number'] for entry in old_attempts],
            'baseline_guarded_exposure': str(base.charged(data)), 'available_new_credit': str(available_new),
            'reason': 'Original Sail HTTP429 exhausted old ceiling; distinct user-authorized Wafer recovery, not a counter reset',
            'start_time': time.time()})
        budget = RecoveryBudget(root, trial / 'allocation_authorization.json',
            trial / 'openrouter_return/route.json', output / 'authorization.json')
        budget.authorize_fidelity(trial / 'live_authorization.json', trial / 'protocol.json')
        budget.authorize_single_writer(root / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')
        save(output / 'state.json', {'state': 'running', 'question_id': 'q145', 'completed': 316})
        try:
            configure_native_environment(root)
            bot = RecoveryBot(root, Path(protocol['reference']), Path(protocol['index']),
                ReplayBudgetView(budget), ModelLimit(**protocol['limits']), Path(protocol['policy']),
                native_tag=protocol['native_tag'], scientific_tag=protocol['scientific_tag'])
            bot.recovery_limits = protocol['limits']
            bot.native_budget = SubmissionNativeBudget(bot.budget, protocol['native_tag'])
            result = await bot.answer(Question.from_dict({name: original[name] for name in ('id', 'question', 'answer_unit')}))
            result['protocol_sha256'] = file_hash(trial / 'protocol.json')
            result['inference_provenance'] = {'provider': 'openrouter.ai', 'serving_provider': 'Wafer',
                'model': protocol['limits']['model'], 'recovery_authorization_sha256': file_hash(output / 'authorization.json'),
                'accounting_scope': str(budget.directory), 'native_receipts_replayed': [301, 302],
                'historical_attempts_retained': [entry['number'] for entry in old_attempts]}
            row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
            validate_rows(fields, [row], [original], metadata, expected_rows=1)
            verify_checkpoints(trial, protocol, hashes)
            save_once(trial / 'questions/q145.json', result)
            hashes['q145'] = file_hash(trial / 'questions/q145.json')
            save(trial / 'checkpoint_hashes.json', hashes)
            save_once(trial / 'prediction_freeze.json', {'protocol_sha256': file_hash(trial / 'protocol.json'),
                'predictions': hashes, 'budget': budget.receipt()})
            validation = export(root, trial)
            current = budget._read()
            if current['entries'][:len(data['entries'])] != data['entries']:
                raise ContractError('Historical ledger changed')
            added = current['entries'][len(data['entries']):]
            receipt = {'state': 'complete', 'question_id': 'q145', 'completed': 317,
                'new_physical_calls': len(added),
                'new_actual_dollars': str(sum((money(entry.get('actual_cost', 0)) for entry in added), Decimal(0))),
                'new_conservative_reservations': str(sum((money(entry['reservation_dollars']) for entry in added), Decimal(0))),
                'budget': budget.receipt(), 'validation': validation, 'end_time': time.time()}
            save(output / 'state.json', receipt)
            save(trial / 'openrouter_return/progress.json', receipt)
            print('q145 complete; 317/317; validated final submission.csv', flush=True)
        except BaseException as error:
            save(output / 'state.json', {'state': 'blocked', 'error_type': type(error).__name__,
                'error': str(error), 'budget': budget.receipt(), 'end_time': time.time()})
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    options = parser.parse_args()
    asyncio.run(run(options.root))


if __name__ == '__main__':
    main()
