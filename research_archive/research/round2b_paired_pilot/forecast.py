"""Unlabeled cohort-specific token forecasts; authorization remains unchanged."""
import csv
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path

from wattbot.scientific_run import read
from wattbot.storage import save

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    with (OUT/'TEST_IMPACT.csv').open() as stream:rows=list(csv.DictReader(stream))
    changed={row['id'] for row in rows if row['category']=='changed'}
    unknown={row['id'] for row in rows if row['category']=='unknown'}
    ledger=read(ROOT/'outputs/research/backbone_api_budget/allocations/submission_trial_01/global_budget.json')
    def estimate(ids,cached_native=False):
        means={};samples={}
        for stage in ['native','scientific']:
            entries=[entry for entry in ledger['entries'] if entry['status']=='completed' and stage in entry['candidate'] and entry['question_id'] in ids]
            quoted=sum((Decimal(entry['usage']['prompt_tokens'])*Decimal('.038')+
                Decimal(entry['usage']['completion_tokens'])*Decimal('.500') for entry in entries),Decimal(0))/1000000
            means[stage]=quoted/len(entries) if entries else Decimal(0)
            samples[stage]=len(entries)
        count=len(ids); typical=count*(2*means['scientific']+(0 if cached_native else 2*means['native']))
        requests=int((Decimal(count*(2 if cached_native else 4))*Decimal('1.25')).to_integral_value(rounding=ROUND_CEILING))
        hard=Decimal(requests)*Decimal('.023865')
        return {'questions':count,'native_cache_reused':cached_native,'historical_completed_calls_used':samples,
            'uncached_token_mean_projection':str(typical),
            'projection_15pct_tokens_25pct_retries_10pct_margin':str(typical*Decimal('1.15')*Decimal('1.25')*Decimal('1.10')),
            'max_physical_requests_with_retry_allowance':requests,'strict_exposure_bound':str(hard),
            'strict_bound_plus_10pct_margin':str(hard*Decimal('1.10'))}
    result={'not_authorized':True,'price_caps_input_output_per_million':['0.038','0.500'],
        'cache_discounts_not_assumed':True,'selector_accuracy_gain_not_assumed':True,
        'selective_28_full_pipeline':estimate(changed), 'selective_28_native_cached':estimate(changed,True),
        'selective_32_including_unknown':estimate(changed|unknown),
        'full_317':estimate({row['id'] for row in rows}),
        'limits':'Statistical estimates, not guaranteed bills. Strict request bounds assume same text-only byte/output limits and at most the declared retry count; no automatic new allocation.'}
    save(OUT/'COST_FORECAST.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
