"""Forecast unchanged canonical request bounds from captured public metadata."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from wattbot.native.submission_run import canonical_forecast
from wattbot.submission.csv_export import load_test


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipts', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads((ROOT / 'configs/inference/candidate.json').read_text())
    _, rows = load_test(ROOT)
    data = json.loads((args.receipts / 'openrouter_models.json').read_text())['data']
    endpoints = json.loads((args.receipts / 'openrouter_endpoints_0.json').read_text())['data']['endpoints']
    count = len(rows)
    choices = []
    for model in data:
        pricing = model.get('pricing', {})
        try:
            pin, pout = Decimal(pricing['prompt']) * 1000000, Decimal(pricing['completion']) * 1000000
            request_fee = Decimal(pricing.get('request', '0'))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            continue
        # -1 is a router's unknown/dynamic price sentinel, never a rebate.
        if not all(v.is_finite() and v >= 0 for v in (pin, pout, request_fee)):
            continue
        context = model.get('context_length', 0)
        if ':batch' in model['id'] or 'text' not in (model.get('architecture') or {}).get('output_modalities', []):
            continue
        params = set(model.get('supported_parameters', []))
        completion_limit = (model.get('top_provider') or {}).get('max_completion_tokens')
        if context < 528384 or not {'response_format', 'temperature', 'max_tokens'} <= params:
            continue
        if completion_limit is None or completion_limit < 8192 or request_fee != 0:
            continue
        alternative = json.loads(json.dumps(config))
        alternative['limits'].update(model=model['id'], input_per_million=str(pin), output_per_million=str(pout))
        full, smoke = canonical_forecast(alternative, count), canonical_forecast(alternative, 3)
        combined = Decimal(full['strict_cost_upper_bound']) + Decimal(smoke['strict_cost_upper_bound'])
        choices.append({'id': model['id'], 'context_length': context, 'maximum_completion_tokens': completion_limit,
                        'input_usd_per_million': str(pin), 'output_usd_per_million': str(pout),
                        'full_upper_bound_usd': full['strict_cost_upper_bound'],
                        'smoke_upper_bound_usd': smoke['strict_cost_upper_bound'],
                        'campaign_plus_safety_050_usd': str(combined + Decimal('.50')),
                        'affordable_with_050_reserve': combined <= Decimal('2.50'),
                        'candidate_only_not_selected': True,
                        'reasoning_reliability_and_route_not_live_validated': True})
    choices.sort(key=lambda x: Decimal(x['campaign_plus_safety_050_usd']))
    route_choices = []
    for endpoint in endpoints:
        pricing = endpoint['pricing']
        alternative = json.loads(json.dumps(config))
        alternative['limits'].update(input_per_million=str(Decimal(pricing['prompt']) * 1000000),
                                     output_per_million=str(Decimal(pricing['completion']) * 1000000))
        full, smoke = canonical_forecast(alternative, count), canonical_forecast(alternative, 3)
        route_choices.append({'provider': endpoint['provider_name'], 'status': endpoint.get('status'),
                              'context': endpoint.get('context_length'), 'pricing_per_token': pricing,
                              'supported_parameters': endpoint.get('supported_parameters'),
                              'full': full, 'smoke': smoke,
                              'unchanged_production_route': endpoint['provider_name'] == config['provider']})
    alternatives = []
    for p in sorted((args.receipts / 'metadata_recheck').glob('openrouter_endpoints_*.json')):
        model = json.loads(p.read_text())['data']
        for endpoint in model['endpoints']:
            prices = [endpoint['pricing'], *endpoint['pricing'].get('overrides', [])]
            # Use the greatest posted tier even if a shorter prompt may be cheaper.
            pin = max(Decimal(v['prompt']) for v in prices if 'prompt' in v)
            pout = max(Decimal(v['completion']) for v in prices if 'completion' in v)
            if pin < 0 or pout < 0:
                continue
            cfg = json.loads(json.dumps(config))
            cfg['limits'].update(model=model['id'], input_per_million=str(pin * 1000000), output_per_million=str(pout * 1000000))
            f, s = canonical_forecast(cfg, count), canonical_forecast(cfg, 3)
            alternatives.append({'id': model['id'], 'provider': endpoint['provider_name'],
                                 'status': endpoint.get('status'), 'context': endpoint['context_length'],
                                 'worst_tier_input_per_million': str(pin * 1000000),
                                 'worst_tier_output_per_million': str(pout * 1000000),
                                 'full_upper_bound_usd': f['strict_cost_upper_bound'],
                                 'smoke_upper_bound_usd': s['strict_cost_upper_bound'],
                                 'scientific_reliability_and_rate_quota_not_validated': True})
    result = {'decision': 'FULL_RUN_NOT_AFFORDABLE', 'question_count': count,
              'maximum_calls_full': 4 * count, 'maximum_calls_smoke': 12,
              'native_output_bound_per_request': 4096, 'proof_output_bound_per_request': 8192,
              'maximum_input_tokens_per_request': 520192, 'maximum_input_tokens_full': 520192 * 4 * count,
              'maximum_output_tokens_full': count * 2 * (4096 + 8192),
              'configured_model': config['model'], 'configured_route': config['provider'],
              'configured_historical_forecast': canonical_forecast(config, count),
              'verified_current_routes': route_choices, 'cheapest_context_parameter_eligible_catalog_candidates': choices[:12],
              'verified_alternative_endpoints_with_conservative_tiers': alternatives,
              'catalog_projection_warning': 'Catalog candidate projections use catalog base prices only, not verified dispatch ceilings; endpoint tiers must be checked. Alternatives above include worst posted endpoint tiers.',
              'suitability_limit': 'Metadata is eligibility evidence only, not scientific reasoning or source-accuracy validation.',
              'no_default_model_or_route_changed': True, 'paid_requests': 0,
              'surcharges': 'Per-request fee constrained to zero by production request. Absent endpoint request field is not an independently verified surcharge policy. Credit purchase fees and BYOK fees are not charged by these GET requests.',
              'affordable_pilot': 'Reduce question count in a future authorized pilot, retaining all proof/operand/citation gates; do not call a pilot a completed 317-question run.'}
    (args.receipts / 'CURRENT_PRICING_BUDGET_FORECAST.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'configured_route': next(r for r in route_choices if r['unchanged_production_route']),
                      'cheapest_paid_candidates': [c for c in choices if Decimal(c['input_usd_per_million']) > 0][:4],
                      'free_catalog_candidates': [c['id'] for c in choices if c['input_usd_per_million'] == '0']}, indent=2))


if __name__ == '__main__':
    main()
