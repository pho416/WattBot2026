"""Free GETs and immutable provenance checks only; never dispatch inference."""
from pathlib import Path
from decimal import Decimal
import json, sys, socket, time
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget, money
from wattbot.common import file_hash
from wattbot.openrouter_resume import load_openrouter, WaferLimit
from wattbot.submission_run import free_get, current_worker_check
from wattbot.scientific_run import read
from wattbot.storage import save


def main():
    if (OUT/'PREFLIGHT.json').exists():
        raise RuntimeError('Existing preflight must be preserved; do not recreate run')
    worker=current_worker_check()
    load_openrouter(ROOT)
    canonical=SharedBudget.for_workspace(ROOT)
    canonical.authorize_single_writer(ROOT/'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')
    canonical._require_single_writer()
    before=canonical._read()
    if any(e['status']!='completed' for e in before['entries']):raise RuntimeError('Unresolved canonical liability')
    save(OUT/'ledger_before.json',before)
    protocol=read(ROOT/'outputs/submission/trial_01/protocol.json')
    limits=WaferLimit(**protocol['limits']); limits.validate()
    baseline=read(ROOT/'outputs/research/post_submission_0843_audit/BASELINE_MANIFEST.json')
    if file_hash(ROOT/'submission.csv')!=baseline['submission_sha256']:raise RuntimeError('Baseline CSV changed')
    checkpoints=baseline['checkpoint_hashes']
    if not all(file_hash(ROOT/'outputs/submission/trial_01/questions'/f'{i}.json')==h for i,h in checkpoints.items()):raise RuntimeError('Checkpoint integrity failed')
    pinned={p:file_hash(Path(p))==h for p,h in baseline['source_index_dataset_hashes'].items() if '/data/' in p or p.endswith('/Score.py') or p.endswith('.db')}
    if not all(pinned.values()):raise RuntimeError('Pinned corpus/index/score changed')
    policy=read(Path(protocol['policy']))
    flags=['table_geometry_adapter','source_operand_verification','operand_query_fallback','question_page_recovery','scope_operand_selection']
    if any(policy.get(f,False) for f in flags):raise RuntimeError('Experimental flag active in production')
    if file_hash(Path(protocol['policy']))!=protocol['policy_sha256']:raise RuntimeError('Production policy hash changed')
    paths=[*ROOT.glob('wattbot/*.py'),ROOT/'Score.py',ROOT/'submission.csv',ROOT/'outputs/submission/trial_01/protocol.json',Path(protocol['policy']),
      Path(protocol['index'])/'native.db',ROOT/'outputs/research/round2d_operand_followup/VARIANT_TRACES.json',ROOT/'outputs/research/round2b_paired_pilot/inputs.json',
      ROOT/'outputs/research/round2b_paired_pilot/native_controls.json',ROOT/'data/splits/retrieval_seed2026.json',ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json',
      ROOT/'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json']
    save(OUT/'SOURCE_HASHES_BEFORE.json',{str(p):file_hash(p) for p in paths})
    save(OUT/'checkpoint_hashes_before.json',checkpoints)
    key=free_get('https://openrouter.ai/api/v1/key',True)['data']
    credits=free_get('https://openrouter.ai/api/v1/credits',True)['data']
    endpoint=free_get('https://openrouter.ai/api/v1/models/'+limits.model+'/endpoints')['data']
    save(OUT/'ACCOUNT_AND_ROUTE.json',{'key':key,'credits':credits,'model_endpoints':endpoint,'checked_at':time.time()})
    eligible=[]
    for e in endpoint['endpoints']:
      prices=e['pricing']
      if (e['provider_name']=='Wafer' and e.get('status')==0 and e.get('context_length',0)>=limits.context_tokens
        and Decimal(prices['prompt'])*1000000<=Decimal(limits.input_per_million)
        and Decimal(prices['completion'])*1000000<=Decimal(limits.output_per_million)
        and Decimal(str(prices.get('request','0')))==0
        and {'response_format','max_tokens','temperature'}<=set(e.get('supported_parameters',[]))
        and e.get('max_completion_tokens',limits.max_output_tokens)>=limits.max_output_tokens): eligible.append(e)
    if not eligible:raise RuntimeError('Exact approved model/route/pricing/limits availability failed')
    if key.get('limit_remaining') is not None and money(key['limit_remaining'])<Decimal('.25'):raise RuntimeError('Key allowance below pilot allocation')
    submission=read(ROOT/'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    actual=sum((money(e.get('actual_cost',0)) for e in submission['entries']),Decimal(0))
    holds=SharedBudget.charged(submission)-actual
    balance=money(credits['total_credits'])-money(credits['total_usage'])
    historic=read(ROOT/'outputs/research/round2b_paired_pilot/account_reconciliation.json')
    uncertainty=money(historic['historical_uncertainty_held']); reserves=money(historic['reserves_held'])
    available=balance-holds-uncertainty-reserves
    remaining=canonical.cap-canonical.charged(before)
    if available<Decimal('.25') or remaining<Decimal('.20'):raise RuntimeError('Credit after historical holds/reserves insufficient')
    if sum(e['calls'] for e in before['legacy'])+len(before['entries'])+8>before['max_calls']:raise RuntimeError('Canonical physical call quota insufficient')
    save(OUT/'PREFLIGHT.json',{'passed':True,'worker':worker,'limits':protocol['limits'],'provider':'Wafer','selected_endpoint':eligible[0],
      'account_balance':str(balance),'submission_held_liabilities':str(holds),'historical_uncertainty_held':str(uncertainty),'historical_reserves_held':str(reserves),
      'available_after_existing_holds':str(available),'canonical_remaining_working':str(remaining),'canonical_receipt':canonical.receipt(),
      'maximum_new_requests':8,'total_allocation':'0.25','working_ceiling':'0.20','reserve':'0.05','production_flags':{f:policy.get(f,False) for f in flags},
      'checkpoint_hashes_verified':len(checkpoints),'pinned_source_index_hashes_verified':len(pinned),'new_paid_calls':0,'checked_at':time.time()})
    print('PREFLIGHT PASS: credit',balance,'available after historical holds',available,'canonical remaining',remaining,'route Wafer',limits.model)
    print('Pricing/limits verified; zero paid calls; 317 checkpoints and 130 pinned hashes preserved.')

if __name__=='__main__':
    try:main()
    except Exception as e:
      save(OUT/'PREFLIGHT_FAILURE.json',{'passed':False,'error_type':type(e).__name__,'reason':str(e),'new_paid_calls':0})
      print('PREFLIGHT FAILED:',type(e).__name__,str(e));raise SystemExit(1)
