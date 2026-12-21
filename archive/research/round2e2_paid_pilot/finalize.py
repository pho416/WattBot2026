"""Post-pilot free account check and immutable artifact/ledger verification."""
from pathlib import Path
from decimal import Decimal
import json,sys
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget,money
from wattbot.common import file_hash
from wattbot.openrouter_resume import load_openrouter
from wattbot.scientific_run import read
from wattbot.storage import save
from wattbot.submission_run import free_get,current_worker_check

def main():
    frozen=read(OUT/'prediction_freeze.json');before=read(OUT/'ledger_before.json')
    budget=SharedBudget.for_workspace(ROOT);after=budget._read();n=len(before['entries']);fresh=after['entries'][n:]
    assert after['entries'][:n]==before['entries'] and after['legacy']==before['legacy']
    assert fresh==frozen['fresh_entries'] and len(fresh)<=8 and all(e['status']=='completed' for e in fresh)
    actual=sum((money(e['actual_cost']) for e in fresh),Decimal(0));exposure=sum((money(e['reservation_dollars']) for e in fresh),Decimal(0))
    assert actual<=exposure<=Decimal('.20')
    preserved=read(OUT/'SOURCE_HASHES_BEFORE.json');checks={p:file_hash(Path(p))==h for p,h in preserved.items()}
    assert all(checks.values())
    checkpoints=read(OUT/'checkpoint_hashes_before.json')
    assert all(file_hash(ROOT/'outputs/submission/trial_01/questions'/(i+'.json'))==h for i,h in checkpoints.items())
    approval=read(OUT/'authorization.json');assert all(file_hash(Path(p))==h for p,h in approval['source_hashes'].items())
    protocol=read(ROOT/'outputs/submission/trial_01/protocol.json');policy=read(Path(protocol['policy']))
    flags={f:policy.get(f,False) for f in ['table_geometry_adapter','source_operand_verification','operand_query_fallback','question_page_recovery','scope_operand_selection']}
    assert not any(flags.values())
    current_worker_check();load_openrouter(ROOT)
    credits=free_get('https://openrouter.ai/api/v1/credits',True)['data']
    pre=read(OUT/'PREFLIGHT.json');balance=money(credits['total_credits'])-money(credits['total_usage'])
    decrease=money(pre['account_balance'])-balance
    # API credit settlement may lag; retain the exact observation without inventing costs.
    save(OUT/'ACCOUNT_AFTER.json',{'credits':credits,'balance':str(balance),'observed_balance_decrease':str(decrease),
      'journaled_actual_cost':str(actual),'matches_usage_delta':decrease==actual,'api_requests_in_this_check':0})
    save(OUT/'LEDGER_AFTER.json',after)
    save(OUT/'PRESERVATION_RESULT.json',{'passed':True,'preserved_hashes':checks,'checkpoint_hashes_verified':len(checkpoints),
      'canonical_historical_entries_unchanged':n,'canonical_new_entries':len(fresh),'canonical_legacy_unchanged':True,
      'new_actual_cost':str(actual),'new_conservative_exposure':str(exposure),'unspent_working_ceiling':str(Decimal('.20')-actual),
      'reserve_untouched':'0.05','production_experimental_flags':flags,'production_policy_unchanged':True,
      'source_changes_during_pilot':False,'git_add_commit_push_reset_clean':False,'kaggle_submission':False,
      'full_317_rerun':False,'reindexing':False,'unknown_new_liabilities':False,'canonical_receipt_after':budget.receipt()})
    print('FINAL PASS:',len(fresh),'new requests; actual',actual,'conservative exposure',exposure,'credit delta',decrease)
    print('Production flags OFF; sources/index/Score.py/baseline CSV/317 checkpoints/historical ledger entries preserved.')
if __name__=='__main__':main()
