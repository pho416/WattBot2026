"""ModelAPI preparation and explicitly capped pilot; no full-batch authorization."""
import argparse
import asyncio
from dataclasses import replace
from pathlib import Path

from wattbot.common import file_hash, load_metadata
from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_live import native_embedder, upstream
from wattbot_research.modelapi import BASE_URL, MODEL, ModelAPIClient, ModelAPILimit, PreparedModelAPIBudget, account_summary, load_key
from wattbot_research.modelapi_budget import ModelAPIBudget
from wattbot.native.production_run import configure_native_environment
from wattbot.native.scientific_run import read
from wattbot.storage import run_lock, save
from wattbot.generation.submission_budget import ReplayBudgetView
from wattbot.submission.csv_export import load_test, prediction_row, validate_rows
from wattbot.native.submission_run import SubmissionKohakuWattBot, SubmissionNativeBudget, current_worker_check, save_once, verify_sources


class ModelAPISubmissionBot(SubmissionKohakuWattBot):
    async def answer(self, question):
        result = await super().answer(question)
        result['inference_provenance'] = {
            'transport_provider': 'modelapi.vn', 'requested_model': self.limits.model,
            'accounting_scope': str(self.modelapi_scope),
            'original_submission_protocol_sha256': self.frozen_protocol_sha256,
            'adapter_sha256': file_hash(Path(__file__)),
            'total_accounted_usd': result['actual_dollars'],
            'scientific_architecture': 'kohaku_source_native/source_bound_scientific',
            'same_model_as_openrouter': False,
            'cost_basis': 'conservative_full_request_reservations_not_actual_invoice',
        }
        return result


def modelapi_pipeline(root, protocol, native_budget, limits):
    module = upstream(Path(protocol['reference']))
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.llm import OpenAIChatModel
    from kohakurag.pipeline import RAGPipeline
    from openai.types.chat import ChatCompletion
    import asyncio
    settings = protocol['native_parameters']
    def chat(system):
        client = OpenAIChatModel(model=limits.model, api_key=load_key(),
            base_url=BASE_URL, system_prompt=system, max_retries=0, max_concurrent=1)
        async def create(**kwargs):
            raw = await asyncio.to_thread(native_budget.call, 'kohaku_source_native',
                'native-closure-id', limits, kwargs, pricing_verified=True)
            return ChatCompletion.model_validate(raw)
        client._client.chat.completions.create = create
        return client
    embedder = native_embedder(root, Path(protocol['reference']))
    store = KVaultNodeStore(Path(protocol['index']) / 'native.db', dimensions=embedder.dimension)
    return module, RAGPipeline(store=store, embedder=embedder,
        chat_model=chat(module.ANSWER_SYSTEM_PROMPT),
        planner=module.LLMQueryPlanner(chat(module.PLANNER_SYSTEM_PROMPT), max_queries=settings['planner_max_queries']),
        top_k=settings['top_k'], deduplicate_retrieval=True,
        rerank_strategy=settings['rerank_strategy'], parent_depth=settings['parent_depth'],
        child_depth=settings['child_depth'], snippet_dedup=settings['snippet_dedup'], bm25_top_k=settings['bm25_top_k'])


def production_entry(root, output, *, approved_budget=None, bot_class=None):
    protocol = read(output.parent / 'protocol.json')
    verify_sources(protocol)
    draft = read(output / 'allocation_proposal.json')
    limits = approved_budget.limits if approved_budget is not None else ModelAPILimit(**draft['proposed_limits'])
    budget = ReplayBudgetView(approved_budget or PreparedModelAPIBudget(output))
    bot = (bot_class or ModelAPISubmissionBot)(root, Path(protocol['reference']), Path(protocol['index']),
        budget, limits, Path(protocol['policy']), native_tag='modelapi_trial01_native',
        scientific_tag='modelapi_trial01_scientific')
    bot.modelapi_scope = approved_budget.directory if approved_budget is not None else output
    bot.frozen_protocol_sha256 = file_hash(output.parent / 'protocol.json')
    bot.native_budget = SubmissionNativeBudget(budget, 'modelapi_trial01_native')
    bot.module, bot.pipeline = modelapi_pipeline(root, protocol, bot.native_budget,
        replace(limits, max_output_tokens=4096))
    return bot


def verify_preserved(root, trial, authorization):
    protocol = read(trial / 'protocol.json')
    verify_sources(protocol)
    if file_hash(trial / 'protocol.json') != authorization['original_protocol_sha256']:
        raise ContractError('Original submission protocol changed')
    fields, originals = load_test(root)
    if [row['id'] for row in originals] != protocol['question_ids']:
        raise ContractError('Frozen test question order changed')
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    rows, inputs = [], []
    for original in originals:
        identifier = original['id']
        target = trial / 'questions' / (identifier + '.json')
        if identifier in authorization['original_checkpoint_hashes']:
            if file_hash(target) != authorization['original_checkpoint_hashes'][identifier]:
                raise ContractError('Original completed checkpoint changed')
            rows.append(prediction_row(original, read(target), metadata, protocol['pdf_hashes']))
            inputs.append(original)
    validate_rows(fields, rows, inputs, metadata, expected_rows=82)
    return protocol, fields, originals, metadata


async def pilot(root):
    root = Path(root).resolve()
    trial = root / 'outputs/submission/trial_01'
    output = trial / 'modelapi'
    scope = output / 'pilot'
    current_worker_check()
    with run_lock(trial):
        budget = ModelAPIBudget(scope)
        protocol, fields, originals, metadata = verify_preserved(root, trial, budget.authorization)
        try:
            budget.preflight()
        except ContractError as error:
            save(scope / 'progress.json', {'state': 'blocked_before_inference', 'error': str(error),
                'completed_original': 82, 'total': 317, 'budget': budget.receipt()})
            raise
        configure_native_environment(root)
        bot = production_entry(root, output, approved_budget=budget)
        completed = []
        try:
            for identifier in budget.authorization['question_ids']:
                original = next(row for row in originals if row['id'] == identifier)
                target = trial / 'questions' / (identifier + '.json')
                if target.exists():
                    result = read(target)
                    provenance = result.get('inference_provenance', {})
                    if (provenance.get('accounting_scope') != str(scope) or
                            provenance.get('transport_provider') != 'modelapi.vn' or
                            provenance.get('requested_model') != MODEL or
                            result.get('protocol_sha256') != file_hash(trial / 'protocol.json')):
                        raise ContractError('Existing pilot checkpoint provenance changed; no rerun')
                else:
                    result = await bot.answer(Question.from_dict({name: original[name]
                        for name in ('id', 'question', 'answer_unit')}))
                    result['protocol_sha256'] = file_hash(trial / 'protocol.json')
                    result['modelapi_authorization_sha256'] = budget.authorization_hash
                row = prediction_row(original, result, metadata, protocol['pdf_hashes'])
                validate_rows(fields, [row], [original], metadata, expected_rows=1)
                save_once(target, result)
                success = {'question_id': identifier, 'checkpoint_path': str(target),
                    'checkpoint_sha256': file_hash(target), 'csv_contract_validated': True,
                    'semantic_correctness_measured': False, 'status': result.get('status'),
                    'budget': budget.receipt()}
                success_path = scope / (identifier + '_success.json')
                if success_path.exists():
                    previous = read(success_path)
                    if previous['checkpoint_sha256'] != success['checkpoint_sha256']:
                        raise ContractError('Completed pilot checkpoint changed')
                else:
                    save(success_path, success)
                completed.append(identifier)
                print(f'{identifier}: checkpoint preserved; budget={budget.receipt()}', flush=True)
                if result.get('status') != 'answer':
                    break
            save(scope / 'progress.json', {'state': 'pilot_complete', 'pilot_completed': completed,
                'completed': 82 + len(completed), 'total': 317, 'budget': budget.receipt(),
                'full_batch_authorized': False})
        except BaseException as error:
            save(scope / 'progress.json', {'state': 'blocked', 'pilot_completed': completed,
                'error_type': type(error).__name__, 'completed': 82 + len(completed), 'total': 317,
                'budget': budget.receipt(), 'full_batch_authorized': False})
            raise
        return budget.receipt()


def prepare(root, *, client=None):
    root = Path(root).resolve()
    trial = root / 'outputs/submission/trial_01'
    output = trial / 'modelapi'
    output.mkdir(exist_ok=True)
    current_worker_check()
    protocol = read(trial / 'protocol.json')
    verify_sources(protocol)
    fields, originals = load_test(root)
    if [row['id'] for row in originals] != protocol['question_ids']:
        raise ContractError('Frozen test question order changed')
    preservation = read(trial / 'confirmed_429_preservation.json')['verified_predictions']
    metadata = {row['id']: row for row in load_metadata(root / 'data/raw/metadata.csv')}
    checkpoint_rows = []
    manifest = {}
    for original in originals:
        identifier = original['id']
        path = trial / 'questions' / (identifier + '.json')
        if path.exists():
            if identifier not in preservation or file_hash(path) != preservation[identifier]:
                raise ContractError('Original completed checkpoint changed')
            result = read(path)
            allowed = [file_hash(trial / 'protocol.json')] + protocol.get('compatible_prior_protocols', [])
            if result['protocol_sha256'] not in allowed:
                raise ContractError('Original checkpoint protocol changed')
            checkpoint_rows.append((original, prediction_row(original, result, metadata, protocol['pdf_hashes'])))
            manifest[identifier] = {'state': 'completed_preserved', 'provider': 'openrouter.ai',
                'model': protocol['limits']['model'], 'checkpoint_sha256': file_hash(path)}
        else:
            manifest[identifier] = {'state': 'planned_not_generated', 'provider': 'modelapi.vn', 'model': MODEL}
    if len(checkpoint_rows) != 82 or set(preservation) != {row['id'] for row, _ in checkpoint_rows}:
        raise ContractError('Expected all 82 preserved checkpoints')
    validate_rows(fields, [row for _, row in checkpoint_rows], [original for original, _ in checkpoint_rows],
        metadata, expected_rows=82)
    old_paths = [root / 'outputs/research/backbone_api_budget/global_budget.json',
        root / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json']
    old_hashes = {str(path): file_hash(path) for path in old_paths}
    old = read(old_paths[1])
    client = client or ModelAPIClient()
    models = client.read_only('/v1/models')
    identifiers = [item['id'] for item in models.get('data', [])]
    if MODEL not in identifiers:
        raise ContractError('Requested ModelAPI alias unavailable to account')
    pricing = client.read_only('/api/pricing')
    status = client.read_only('/api/status')
    token = client.read_only('/api/usage/token/')
    subscription = client.read_only('/v1/dashboard/billing/subscription')
    usage = client.read_only('/v1/dashboard/billing/usage')
    price = next(item for item in pricing['data'] if item['model_name'] == MODEL)
    account = account_summary(token, subscription, usage, status)
    receipt = {'provider': 'modelapi.vn', 'authenticated_models': identifiers,
        'chat_endpoint_advertised': pricing['supported_endpoint']['openai'],
        'chat_post_verified': False, 'pricing_record': price,
        'published_group_ratios': pricing['group_ratio'], 'pricing_version': pricing['pricing_version'],
        'effective_account_pricing_verified': False, 'account': account,
        'client': 'standard curl with TLS verification; no challenge bypass, retries or redirects',
        'inference_requests_dispatched': 0}
    limits = dict(protocol['limits'], model=MODEL,
        input_per_million='12.96', output_per_million='51.84')
    proposal = {'provider': 'modelapi.vn', 'state': 'draft_not_authorized',
        'funding_source': 'independent_prepaid_modelapi_account_explicit_user_clarification',
        'openrouter_submission_cap_applies': False, 'model': MODEL,
        'pilot_question_ids': ['q147', 'q152'], 'proposed_pilot_hard_cap_usd': '10.00',
        'proposed_pilot_working_cap_usd': '9.00', 'proposed_pilot_reserve_usd': '1.00',
        'proposed_limits': limits, 'proposed_concurrency': 1,
        'proposed_physical_calls_per_question': 6, 'proposed_unknown_attempts_per_question': 1,
        'billing_contract_verified': False, 'credit_gate_passed': False,
        'reasoning_control_equivalence_verified': False,
        'original_openrouter_ledger_hashes': old_hashes,
        'original_checkpoint_hashes': preservation, 'full_batch_authorized': False,
        'missing_gates': ['explicit pilot approval', 'prepaid account balance and billing-unit conversion',
            'effective token group/pricing', 'context/output and reasoning controls',
            'runtime durable reservation/reconciliation guard', 'approved mixed-provider protocol and source preflight']}
    ledger = {'schema': 1, 'provider': 'modelapi.vn', 'state': 'draft_not_authorized',
        'entries': [], 'known_new_actual_usd': '0', 'historical_openrouter_ledger_hashes': old_hashes,
        'unknown_modelapi_cost_must_not_be_assumed_zero': True}
    q145 = [entry for entry in old['entries'] if entry['question_id'] == 'q145']
    recovery = {'state': 'proposed_not_authorized', 'question_id': 'q145',
        'old_provider': 'openrouter.ai', 'old_physical_attempts': len(q145),
        'old_attempt_numbers': [entry['number'] for entry in q145],
        'old_ledger_sha256': old_hashes[str(old_paths[1])],
        'new_provider': 'modelapi.vn', 'new_model': MODEL,
        'independent_scope_requires_explicit_approval': True,
        'old_counters_and_liabilities_retained': True,
        'cross_model_native_response_replay_prohibited': True,
        'policy': 'New provider scope is explicit migration, not a reset. q145 is excluded from the pilot; source-grounded new-model native/proof generation needs full migration approval.'}
    for name, value in (('account_inspection.json', receipt), ('allocation_proposal.json', proposal),
            ('global_budget.json', ledger), ('mixed_provider_plan.json', manifest), ('q145_recovery_proposal.json', recovery)):
        save_once(output / name, value)
    if any(file_hash(Path(path)) != sha for path, sha in old_hashes.items()):
        raise ContractError('Historical OpenRouter ledger changed during preparation')
    save(output / 'preparation_validation.json', {'preserved_checkpoints': 82, 'total': 317,
        'checkpoint_rows_validated': True, 'historical_ledgers_unchanged': True,
        'paid_calls': 0, 'worker_launched': False, 'dispatch_enabled': False})
    return {'completed': 82, 'total': 317, 'account_balance_verified': False,
        'effective_account_pricing_verified': False, 'proposed_pilot_hard_cap_usd': '10.00', 'paid_calls': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'pilot'])
    parser.add_argument('--root', type=Path, default=Path.cwd())
    options = parser.parse_args()
    print(prepare(options.root) if options.action == 'prepare' else asyncio.run(pilot(options.root)))


if __name__ == '__main__':
    main()
