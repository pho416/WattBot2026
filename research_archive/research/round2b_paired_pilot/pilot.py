"""Authorized paired proof pilot on frozen real native controls; never submission."""
import argparse
import asyncio
from dataclasses import asdict
from decimal import Decimal
from functools import partial
import json
from pathlib import Path
import shutil
import time
import zipfile

from wattbot.api_budget import SharedBudget, money
from wattbot.common import file_hash, digest
from wattbot.contracts import ContractError, Question
from wattbot.corpus import Corpus
from wattbot.kohaku_production import KohakuWattBot
from wattbot.openrouter_resume import WaferLimit, load_openrouter
from wattbot.production_run import configure_native_environment
from wattbot.scientific_run import ProofCompletion, read
from wattbot.answer_serialization import serialize_answer
from wattbot.storage import run_lock, save
from wattbot.submission_run import free_get, current_worker_check
from wattbot.transport import bounded_call

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TAGS = {'B': 'round2b_paired_pilot_B', 'C': 'round2b_paired_pilot_C'}
CASES = {'q243': 'production_serialized_development', 'q133': 'source_native_integration/fresh_production',
         'q222': 'production_development'}


def check_scope(data, baseline, approval, reservation=Decimal(0)):
    count = len(baseline['entries'])
    if data['entries'][:count] != baseline['entries'] or data['legacy'] != baseline['legacy']:
        raise ContractError('Historical canonical entries changed')
    fresh = data['entries'][count:]
    if any(entry['candidate'] not in approval['candidates'] or entry['question_id'] not in approval['question_ids'] for entry in fresh):
        raise ContractError('Unexpected concurrent writer or candidate')
    extra_call = int(reservation > 0)
    if len(fresh) + extra_call > 12:
        raise ContractError('Pilot physical request ceiling reached')
    exposure = sum((money(entry['reservation_dollars']) for entry in fresh), Decimal(0))
    if exposure + reservation > Decimal('.30'):
        raise ContractError('Pilot conservative exposure ceiling reached; reserve untouched')
    return fresh


class PilotBudget(SharedBudget):
    def __init__(self):
        self.approval = read(OUT / 'authorization.json')
        self.approval_hash = file_hash(OUT / 'authorization.json')
        self.baseline = read(OUT / 'ledger_before.json')
        self.pending = Decimal(0)
        super().__init__(ROOT / 'outputs/research/backbone_api_budget',
            max_calls=self.baseline['max_calls'], workspace_root=ROOT)
        self.authorize_single_writer(ROOT / 'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')

    def _read(self):
        data = super()._read()
        if hasattr(self, 'baseline'):
            check_scope(data, self.baseline, self.approval, self.pending)
        return data

    def call(self, candidate, question_id, limits, kwargs, **options):
        self._require_single_writer()
        approval = self.approval
        if (file_hash(OUT / 'authorization.json') != self.approval_hash or
                approval['confirmation_source'] != 'explicit_user_confirmation' or
                approval['working_ceiling'] != '0.30' or approval['reserve'] != '0.05' or
                approval['maximum_new_physical_requests'] != 12 or
                candidate not in approval['candidates'] or question_id not in approval['question_ids'] or
                limits.model != approval['model'] or not isinstance(limits, WaferLimit)):
            raise ContractError('Pilot authorization/provider/model boundary changed')
        if any(file_hash(Path(path)) != sha for path, sha in approval['source_hashes'].items()):
            raise ContractError('Frozen experiment source changed')
        if (OUT / 'circuit.json').exists():
            raise ContractError('Pilot circuit open; no further requests')
        body, reservation = limits.request(kwargs)
        self.pending = reservation
        def dispatch(body, deadline):
            self.pending = Decimal(0)
            return bounded_call(body, deadline)
        try:
            result = super().call(candidate, question_id, limits, kwargs,
                pricing_verified=True, transport=dispatch)
            if result.get('provider') != 'Wafer':
                raise ContractError('Provider differed from the frozen route')
            return result
        except BaseException as error:
            save(OUT / 'circuit.json', {'state': 'open', 'automatic_retries': 0,
                'not_before': time.time()+900, 'reason': type(error).__name__, 'liabilities_retained': True})
            raise
        finally:
            self.pending = Decimal(0)


def prepare():
    if (OUT / 'authorization.json').exists():
        raise ContractError('Pilot already prepared; resume existing operation, never recreate')
    current_worker_check()
    load_openrouter(ROOT)
    canonical = SharedBudget.for_workspace(ROOT)
    before = canonical._read()
    save(OUT / 'ledger_before.json', before)
    baseline = read(ROOT / 'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    if file_hash(ROOT / 'submission.csv') != baseline['submission_sha256']:
        raise ContractError('Submitted baseline changed')
    if any(file_hash(ROOT / 'outputs/submission/trial_01/questions' / f'{identifier}.json') != sha
           for identifier, sha in baseline['checkpoint_hashes'].items()):
        raise ContractError('Historical predictions changed')
    split = read(ROOT / 'data/splits/retrieval_seed2026.json')
    lock = read(ROOT / 'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    if not set(CASES) <= set(split['development']) - set(lock['question_ids']) or set(CASES) & set(split['validation']):
        raise ContractError('Protected/nondevelopment pilot case')
    credits = free_get('https://openrouter.ai/api/v1/credits', True)['data']
    endpoints = free_get('https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints')['data']
    eligible = [endpoint for endpoint in endpoints['endpoints'] if endpoint['provider_name']=='Wafer'
        and Decimal(endpoint['pricing']['prompt'])*1000000 <= Decimal('.038')
        and Decimal(endpoint['pricing']['completion'])*1000000 <= Decimal('.5')
        and endpoint.get('status') == 0 and endpoint.get('context_length',0)>=1048576
        and {'response_format','max_tokens','temperature'} <= set(endpoint.get('supported_parameters',[]))]
    if not eligible:
        raise ContractError('Current exact-model Wafer price/parameter gate failed')
    save(OUT / 'provider_receipt.json', {'credits': credits, 'endpoints': endpoints, 'selected': eligible[0]})
    submission = read(ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    actual = sum((money(entry.get('actual_cost',0)) for entry in submission['entries']), Decimal(0))
    holds = SharedBudget.charged(submission)-actual
    balance = money(credits['total_credits'])-money(credits['total_usage'])
    available = balance-holds-Decimal('.20')-Decimal('.40')-Decimal('.162631')
    if available < Decimal('.35') or canonical.cap-canonical.charged(before)<Decimal('.30'):
        raise ContractError('Pilot cannot fit verified credit after historical holds/reserves')
    save(OUT / 'account_reconciliation.json', {'balance':str(balance),'submission_held_liabilities':str(holds),
        'historical_uncertainty_held':'0.162631','reserves_held':'0.60', 'available_after_holds':str(available),
        'unused_authorizations_are_not_billed_liabilities':True, 'development_before':canonical.receipt(),
        'submission_ledger_sha256':file_hash(ROOT / 'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')})
    inputs, controls = [], {}
    for identifier, relative in CASES.items():
        folder = ROOT / 'outputs/research/linux_migration_20261115' / relative
        question = next(row for row in read(folder / 'inputs.json') if row['id']==identifier)
        path = folder / 'questions' / f'{identifier}.json'
        record = read(path)
        native_submission = record['native_submission']
        controls[identifier] = {'id':identifier,'status':'abstain' if native_submission['answer_value']=='is_blank' else 'answer',
            'submission':native_submission,'evidence':record['native_evidence'],'mock_inference':False,
            'historical_native_path':str(path),'historical_native_sha256':file_hash(path)}
        inputs.append(question)
    save(OUT / 'inputs.json', inputs)
    save(OUT / 'native_controls.json', controls)
    sources = {str(path):file_hash(path) for path in (ROOT / 'wattbot').glob('*.py')}
    sources.update({str(Path(__file__)):file_hash(Path(__file__)),str(ROOT/'Score.py'):file_hash(ROOT/'Score.py')})
    for filename in ['inputs.json','native_controls.json','provider_receipt.json','account_reconciliation.json','ledger_before.json']:
        sources[str(OUT/filename)]=file_hash(OUT/filename)
    with zipfile.ZipFile(OUT / 'source_snapshot.zip','x',zipfile.ZIP_DEFLATED) as archive:
        for path in (ROOT / 'wattbot').glob('*.py'):archive.write(path,path.relative_to(ROOT))
    original_policy = read(Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['policy']))
    for arm in TAGS:
        policy = dict(original_policy, controlled_experiment=True, question_page_recovery=True,
            scope_operand_selection=arm=='C', source_hashes=sources,
            note='Separate authorized experiment; inherited scientific head baseline receipt is not selector retention evidence')
        save(OUT / f'policy_{arm}.json',policy)
    approval_sources = dict(sources)
    for arm in TAGS:
        approval_sources[str(OUT/f'policy_{arm}.json')] = file_hash(OUT/f'policy_{arm}.json')
    approval_sources[str(OUT/'source_snapshot.zip')] = file_hash(OUT/'source_snapshot.zip')
    original_index = Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['index'])/'native.db'
    approval_sources[str(original_index)] = file_hash(original_index)
    save(OUT / 'authorization.json', {'confirmation_source':'explicit_user_confirmation',
        'confirmation':'User authorizes ROUND2B B/C paired pilot: .35 total, .30 working, .05 reserve, at most12 new physical OpenRouter requests; preserve all historical accounting.',
        'model':'deepseek/deepseek-v4.1-flash-1017','question_ids':list(CASES),'candidates':list(TAGS.values()),
        'working_ceiling':'0.30','total_ceiling':'0.35','reserve':'0.05','maximum_new_physical_requests':12,
        'source_hashes':approval_sources,'native_controls':'Frozen genuine historical native outputs shared by both arms; exposed diagnostics, not independent validation',
        'limits':{'model':'deepseek/deepseek-v4.1-flash-1017','input_per_million':'0.038',
            'output_per_million':'0.500','context_tokens':1048576,'max_output_tokens':8192,'max_request_bytes':512000,'deadline_seconds':120}})


async def execute():
    current_worker_check()
    load_openrouter(ROOT)
    configure_native_environment(ROOT)
    budget = PilotBudget()
    limits = WaferLimit(**budget.approval['limits'])
    original_index = Path(read(ROOT/'outputs/submission/trial_01/protocol.json')['index'])
    working_index = OUT / 'native_index'
    working_index.mkdir(exist_ok=True)
    if not (working_index/'native.db').exists():
        shutil.copy2(original_index/'native.db', working_index/'native.db')
        if file_hash(working_index/'native.db') != file_hash(original_index/'native.db'):
            raise ContractError('Native working copy does not match the frozen index')
    reference = ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku'
    bots = {arm:KohakuWattBot(ROOT, reference, working_index, budget, limits, OUT/f'policy_{arm}.json',
        native_tag='round2b_native_forbidden', scientific_tag=TAGS[arm]) for arm in TAGS}
    controls = read(OUT / 'native_controls.json')
    with run_lock(OUT):
        for row in read(OUT/'inputs.json'):
            question = Question.from_dict(row)
            for arm in TAGS:
                target = OUT/'predictions'/arm/f'{question.id}.json'
                if target.exists():
                    continue
                bot = bots[arm]
                if bots['B'].pipeline is not None:
                    bot.pipeline,bot.module = bots['B'].pipeline,bots['B'].module
                complete = ProofCompletion(budget,limits,TAGS[arm],question.id)
                start = time.perf_counter()
                result,calls = await bot.refine_native(question,controls[question.id],complete=complete)
                result = serialize_answer(question,result)
                result.update(arm=arm,scientific_calls=calls,provider='Wafer',model=limits.model,
                    native_control_origin='preserved real historical native prediction',
                    elapsed_seconds=time.perf_counter()-start,scope_operand_selection=arm=='C')
                save(target,result)
                save(OUT/'progress.json',{'last':f'{question.id}/{arm}','completed':len(list((OUT/'predictions').glob('*/*.json'))),
                    'new_requests':len(budget._read()['entries'])-len(budget.baseline['entries'])})
                print(f'{question.id}/{arm}: {result["status"]}, calls={len(calls)}',flush=True)
    save(OUT/'pilot_receipt.json',{'canonical_after':budget.receipt(),
        'fresh_entries':check_scope(budget._read(),budget.baseline,budget.approval)})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','run'])
    action=parser.parse_args().action
    if action=='prepare':prepare()
    else:asyncio.run(execute())
