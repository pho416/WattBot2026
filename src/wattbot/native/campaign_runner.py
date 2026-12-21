"""Run-scoped Option C campaign adapter; preserves the historical Stage 9 runner."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'repro/stage8d'))
sys.path.insert(0, str(ROOT / 'repro/stage8f'))

from wattbot.common import file_hash
from wattbot.contracts import ContractError
from wattbot.storage import save

BASE = ROOT / 'outputs/research/full_development_evaluation'
FROZEN = BASE / 'FRESH_COHORT_MANIFEST.json'
FROZEN_MANIFEST_SHA256 = '5d9f43a03b90e5e0d35f8caaa9a7bdbf40d9f6ad0e8db4ddc17391a2f236c4d5'
FROZEN_QUESTION_SET_SHA256 = 'c25dc2f2984d65e930e189a2493871be97cf5a84c23f15a6e794b312d8068a2a'
CAMPAIGN_CAP = Decimal('2.00')
CAMPAIGN_WORKING = Decimal('1.95')
CAMPAIGN_RESERVE = Decimal('0.05')
MAX_QUESTIONS = 24
PROOF_ATTEMPTS_PER_ABSTENTION = 2
MAX_PROOF_CALLS = MAX_QUESTIONS * PROOF_ATTEMPTS_PER_ABSTENTION


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write_once(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) != value:
            raise ContractError(f'Refusing to overwrite immutable campaign artifact: {path}')
        return
    save(path, value)


def source_cohort():
    if file_hash(FROZEN) != FROZEN_MANIFEST_SHA256:
        raise ContractError('Frozen Option C cohort manifest hash mismatch')
    manifest = read(FROZEN)
    ids = manifest['selection']['selected_question_ids']
    rows = {r['id']: r for r in manifest['questions']}
    payload = [{k: rows[qid][k] for k in ('id', 'question', 'answer_unit')} for qid in ids]
    computed = sha(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
    if len(ids) != MAX_QUESTIONS or computed != FROZEN_QUESTION_SET_SHA256:
        raise ContractError('Frozen question identity/count mismatch')
    if manifest.get('labels_accessed') is not False or manifest.get('protected_test_labels_accessed') is not False:
        raise ContractError('Frozen cohort receipt does not prove label blindness')
    if set(rows) != set(ids):
        raise ContractError('Frozen cohort rows and selected IDs differ')
    return manifest, ids, rows


def import_stage9_runner():
    path = ROOT / 'src/wattbot/native/bd_requests.py'
    spec = importlib.util.spec_from_file_location('wattbot_frozen_stage9_bdbf', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.MAX_QUESTIONS = MAX_QUESTIONS
    module.NEW_RUN_CAP = CAMPAIGN_CAP
    module.NEW_RUN_WORKING = CAMPAIGN_WORKING
    module.NEW_RUN_RESERVE = CAMPAIGN_RESERVE
    return module


def freeze() -> Path:
    manifest, ids, rows = source_cohort()
    prep = import_stage9_runner()
    identity = sha((FROZEN_MANIFEST_SHA256 + file_hash(Path(__file__))).encode())[:12]
    run_id = 'option_c_' + identity
    run = BASE / 'paid_runs' / run_id
    if run.exists():
        raise ContractError('Immutable campaign run directory already exists; use its recorded resume command')
    run.mkdir(parents=True)
    selected = [{k: rows[qid][k] for k in ('id', 'question', 'answer_unit')}
                for qid in ids]
    runner_manifest = {
        'schema': 'option-c-runner-cohort-v1', 'question_ids': ids,
        'selected_questions': selected, 'question_set_sha256': manifest['question_set_sha256'],
        'source_manifest_path': str(FROZEN.resolve()),
        'source_manifest_sha256': FROZEN_MANIFEST_SHA256,
        'selected_ids_sha256': sha(json.dumps(ids, ensure_ascii=False, separators=(',', ':')).encode()),
        'labels_accessed': False, 'protected_test_labels_accessed': False,
    }
    write_once(run / 'FRESH_COHORT_MANIFEST.json', runner_manifest)
    write_once(run / 'COHORT_SELECTION_RECEIPT.json', manifest)
    protocol = prep.make_protocol(run)
    protocol_path = run / 'protocol.json'
    protocol['source_hashes'][str(Path(__file__).resolve())] = file_hash(Path(__file__))
    phase_path = ROOT / 'src/wattbot/native/campaign_phases.py'
    protocol['source_hashes'][str(phase_path.resolve())] = file_hash(phase_path)
    proof_tag = run_id + '_proof'
    protocol['permitted_candidates'].append(proof_tag)
    protocol['candidate_call_limits'][proof_tag] = PROOF_ATTEMPTS_PER_ABSTENTION
    answers = Decimal(protocol['forecast']['worst_case_unique_answer_usd'])
    proof_bound = answers / Decimal(MAX_QUESTIONS * len(prep.ARMS))
    planner = Decimal(protocol['forecast']['worst_case_planner_usd'])
    native = answers
    # The frozen native-first proof profile permits two source-bound attempts
    # per explicit native abstention. Reserve both for every question before
    # dispatch; do not understate exposure based on an unknown future abstention
    # rate.
    proof_total = proof_bound * MAX_PROOF_CALLS
    worst = planner + native + proof_total
    if worst + CAMPAIGN_RESERVE > CAMPAIGN_CAP or worst > CAMPAIGN_WORKING:
        raise ContractError(f'Full no-dedup campaign including proof reserve exceeds $2: {worst}')
    protocol['maximum_physical_calls_per_question'] = 1 + len(prep.ARMS) + PROOF_ATTEMPTS_PER_ABSTENTION
    protocol['forecast'].update({
        'maximum_physical_requests': MAX_QUESTIONS * (1 + len(prep.ARMS)) + MAX_PROOF_CALLS,
        'required_working_cap': str(CAMPAIGN_WORKING),
        'required_total_allocation': str(CAMPAIGN_CAP),
        'reserve': str(CAMPAIGN_RESERVE),
        'worst_case_usd': str(worst),
        'worst_case_unique_answer_usd': str(native),
        'worst_case_proof_usd': str(proof_total),
        'no_dedup_assumed': True,
        'proof_calls_reserved_for_every_question': MAX_PROOF_CALLS,
        'proof_attempts_per_native_abstention': PROOF_ATTEMPTS_PER_ABSTENTION,
        'campaign_cap_usd': str(CAMPAIGN_CAP),
    })
    protocol['proof_phase'] = {
        'mode': 'P1_NATIVE_FIRST_PROOF_ON_ABSTENTION',
        'selected_retrieval_arm_at_execution': 'frozen after Phase I/II scoring',
        'tag': proof_tag, 'maximum_calls': MAX_PROOF_CALLS,
        'max_output_tokens': prep.MAX_OUTPUT,
        'uses_frozen_native_predictions': True,
        'never_calls_for_nonabstention': True,
        'retired_operand_role_verifier': False,
    }
    save(protocol_path, protocol)
    # The run-specific RunBudget allocation is independent of, and does not
    # reset or widen, the canonical SharedBudget ledger.
    authorization = {
        'schema': 1, 'authorized': True,
        'confirmation_source': 'explicit_user_confirmation',
        'confirmation': 'User authorized this complete Option C evaluation campaign up to $2.00 total new exposure, across all phases, in the pasted campaign instruction.',
        'campaign_id': run_id, 'workspace': str(ROOT.resolve()), 'output': str(run.resolve()),
        'protocol_sha256': file_hash(protocol_path), 'question_ids': ids,
        'limits': protocol['limits'], 'provider': 'Wafer',
        'permitted_candidates': protocol['permitted_candidates'],
        'candidate_call_limits': protocol['candidate_call_limits'],
        'maximum_physical_requests': protocol['forecast']['maximum_physical_requests'],
        'working_cap': str(CAMPAIGN_WORKING), 'hard_cap': str(CAMPAIGN_CAP),
        'reserve': str(CAMPAIGN_RESERVE), 'budget_mode': None,
        'campaign_authorization_scope': 'single run-scoped RunBudget allocation covering shared planners, B/BD/BF answer requests and P1 proof requests',
        'source_manifest_sha256': FROZEN_MANIFEST_SHA256,
        'selected_ids_sha256': sha(json.dumps(ids, ensure_ascii=False, separators=(',', ':')).encode()),
    }
    auth_path = run / 'authorization.json'
    draft = read(auth_path)
    if (draft.get('budget_mode') != 'bounded_incremental' or
            draft.get('hard_cap') != '2.00' or
            draft.get('question_ids') != ids or
            Path(draft.get('output', '')).resolve() != run.resolve() or
            any((run / name).exists() for name in ('live_preflight.json', 'BUDGET_LEDGER.json', 'RAW_PREDICTIONS.jsonl'))):
        raise ContractError('Unexpected/non-draft authorization generated by the historical runner')
    # Replace only the fresh, unexecuted draft created in this new directory.
    # No historical or completed authorization is edited.
    save(auth_path, authorization)
    # Append-only campaign receipt separate from RunBudget's dispatch receipt.
    write_once(run / 'CAMPAIGN_AUTHORIZATION.json', {
        'schema': 'option-c-user-authorization-v1', 'campaign_id': run_id,
        'authorized': True, 'dispatchable': False,
        'maximum_new_exposure_usd': '2.00', 'scope': 'this complete Option C campaign only',
        'model': protocol['model_route']['model'], 'provider': protocol['model_route']['provider'],
        'protocol_sha256': file_hash(protocol_path),
        'cohort_manifest_sha256': FROZEN_MANIFEST_SHA256,
        'question_set_sha256': FROZEN_QUESTION_SET_SHA256,
        'selected_ids_sha256': sha(json.dumps(ids, ensure_ascii=False, separators=(',', ':')).encode()),
        'historical_shared_budget_is_unchanged': True,
        'recorded_at_utc': datetime.now(timezone.utc).isoformat(),
    })
    return run


def patch_executor(run: Path):
    """Use native runner unchanged except for the authorized separate $2 allocation."""
    prep = import_stage9_runner()
    import wattbot.native.bd_executor as executor
    executor.prep.MAX_QUESTIONS = MAX_QUESTIONS
    executor.prep.NEW_RUN_CAP = CAMPAIGN_CAP
    executor.prep.NEW_RUN_WORKING = CAMPAIGN_WORKING
    executor.prep.NEW_RUN_RESERVE = CAMPAIGN_RESERVE
    # Keep the original helper callable for any future non-campaign invocation.
    def campaign_auth(run_dir):
        run_dir = Path(run_dir).resolve()
        protocol = read(run_dir / 'protocol.json')
        approval = read(run_dir / 'authorization.json')
        if (approval.get('campaign_id') != protocol.get('run_id') or
                approval.get('hard_cap') != '2.00' or approval.get('working_cap') != '1.95' or
                approval.get('protocol_sha256') != file_hash(run_dir / 'protocol.json') or
                approval.get('maximum_physical_requests') != 144):
            raise ContractError('New campaign authorization/protocol binding mismatch')
        from wattbot.native.production_run import configure_native_environment
        from wattbot.generation.openrouter_resume import load_openrouter
        from wattbot.native.submission_run import canonical_credit_route, current_worker_check
        from wattbot.generation.api_budget import SharedBudget, money
        from wattbot.generation.run_budget import RunBudget
        configure_native_environment(ROOT)
        load_openrouter(ROOT)
        current_worker_check()
        owner = read(run_dir / 'ownership_receipt.json')
        if owner.get('hostname') != socket.gethostname() or owner.get('confirmation_source') != 'explicit_user_confirmation':
            raise ContractError('Fresh machine-bound single-writer receipt required')
        auth_path = run_dir / 'authorization.receipt.json'
        auth = dict(approval, ownership_receipt=str((run_dir / 'ownership_receipt.json').resolve()),
                    ownership_receipt_sha256=file_hash(run_dir / 'ownership_receipt.json'))
        write_once(auth_path, auth)
        allocation = ROOT / 'outputs/research/backbone_api_budget/allocations' / ('canonical_' + protocol['run_id']) / 'global_budget.json'
        route = canonical_credit_route(ROOT, protocol, auth, allocation)
        if money(route['available_after_holds']) < CAMPAIGN_CAP:
            raise ContractError('Live provider credit/holds cannot cover full $2 campaign allocation')
        if route.get('endpoint', {}).get('provider_name') != 'Wafer' or route.get('endpoint', {}).get('tag') != 'wafer/us':
            raise ContractError('Pinned Wafer wafer/us route unavailable or changed')
        shared = SharedBudget.for_workspace(ROOT).receipt()
        # Existing global funds remain unchanged; the new $2 is a distinct
        # canonical RunBudget allocation. Preserve the existing $0.50 shared
        # working headroom floor for independent/global calls.
        if money(shared['remaining_working_dollars']) < Decimal('0.50'):
            raise ContractError('Existing SharedBudget headroom is below the preserved $0.50 floor')
        live = dict(route, protocol_sha256=file_hash(run_dir / 'protocol.json'),
            authorization_sha256=file_hash(auth_path), remaining_allocation_required='2.00',
            shared_budget_receipt=shared, campaign_cap_usd='2.00', inference_requests=0,
            labels_accessed=False, passed=True)
        base_live = run_dir / 'live_preflight.json'
        if base_live.exists():
            revisions = sorted(run_dir.glob('LIVE_PREFLIGHT_REVISION_*.json'))
            active = revisions[-1] if revisions else base_live
            prior = read(active)
            stable = ('protocol_sha256', 'authorization_sha256', 'remaining_allocation_required',
                      'historical_ledger_hashes')
            if any(prior.get(k) != live.get(k) for k in stable):
                raise ContractError('Refreshed campaign preflight changed frozen scope or liabilities')
            number = len(revisions) + 1
            live.update(revision=number, previous_receipt_sha256=file_hash(active))
            write_once(run_dir / f'LIVE_PREFLIGHT_REVISION_{number:03d}.json', live)
        else:
            write_once(base_live, live)
        fidelity = read(run_dir / 'FIDELITY_RECEIPT.json')
        if fidelity.get('all_fidelity_gates_passed') is not True:
            raise ContractError('Authenticated source fidelity receipt required')
        budget = RunBudget(ROOT, run_dir, auth_path)
        budget.authorize_fidelity(run_dir / 'FIDELITY_RECEIPT.json', run_dir / 'protocol.json')
        return protocol, budget, live
    def remaining_with_proof(protocol, entries, completed_slots):
        normal = executor._remaining_worst(protocol, entries, completed_slots)
        if protocol['proof_phase']['tag'] in {tag for _, tag in completed_slots}:
            completed = {qid for qid, tag in completed_slots if tag == protocol['proof_phase']['tag']}
        else:
            completed = set()
        per_answer = (Decimal(prep.BYTE_LIMIT + 8192) * Decimal(prep.INPUT_PRICE) +
                      Decimal(prep.MAX_OUTPUT) * Decimal(prep.OUTPUT_PRICE)) / Decimal(1000000)
        completed_counts = {qid: sum(1 for entry in entries
            if entry.get('question_id') == qid and entry.get('candidate') == protocol['proof_phase']['tag']
            and entry.get('status') == 'completed') for qid in protocol['question_ids']}
        outstanding = sum(max(0, PROOF_ATTEMPTS_PER_ABSTENTION - completed_counts[qid])
                          for qid in protocol['question_ids'])
        return normal + per_answer * outstanding
    executor._auth_and_live_preflight = campaign_auth
    executor._remaining_worst = remaining_with_proof
    return executor


def verify(run: Path):
    run = Path(run).resolve()
    protocol = read(run / 'protocol.json')
    auth = read(run / 'authorization.json')
    if file_hash(run / 'FRESH_COHORT_MANIFEST.json') != protocol['cohort_manifest_sha256']:
        raise ContractError('Run manifest changed')
    if (auth['question_ids'] != protocol['question_ids'] or auth['hard_cap'] != '2.00' or
            auth['maximum_physical_requests'] != 144 or
            Decimal(protocol['forecast']['worst_case_usd']) > CAMPAIGN_WORKING):
        raise ContractError('Campaign cap, count, or protocol mismatch')
    return {'run_id': protocol['run_id'], 'questions': len(protocol['question_ids']),
            'max_physical_requests': protocol['forecast']['maximum_physical_requests'],
            'hard_cap_usd': auth['hard_cap'], 'working_cap_usd': auth['working_cap'],
            'worst_case_usd': protocol['forecast']['worst_case_usd'],
            'proof_calls_reserved': protocol['proof_phase']['maximum_calls'],
            'provider_calls': 0, 'labels_read': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('freeze', 'preflight', 'verify', 'execute'))
    p.add_argument('--run-dir', type=Path)
    args = p.parse_args()
    if args.action == 'freeze':
        run = freeze()
        print(json.dumps({'run_dir': str(run), **verify(run)}, indent=2))
        return
    if not args.run_dir:
        p.error('--run-dir is required')
    run = args.run_dir.resolve()
    if args.action == 'verify':
        print(json.dumps(verify(run), indent=2)); return
    if args.action == 'preflight':
        prep = import_stage9_runner()
        rows = asyncio.run(prep.build_local_preflight(run))
        print(json.dumps({'status': 'OFFLINE_PREFLIGHT_PASS', 'questions': 24,
                          'logical_arm_contexts': len(rows),
                          'provider_calls': 0, 'labels_read': False}, indent=2)); return
    if args.action == 'execute':
        executor = patch_executor(run)
        print(json.dumps(asyncio.run(executor.execute(run)), indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(2)
