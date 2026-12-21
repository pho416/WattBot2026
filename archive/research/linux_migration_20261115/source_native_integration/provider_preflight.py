"""Free authenticated/provider/checkpoint metadata only; never print secrets."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import urllib.request
import urllib.error

from wattbot.common import file_hash
from wattbot.scientific_run import read
from wattbot.storage import save

OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[3]


def get(url, authorization=None):
    headers = {'Authorization': 'Bearer ' + authorization} if authorization else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers, method='GET'), timeout=30) as response:
        body = response.read(8_000_001)
        if len(body) > 8_000_000:
            raise ValueError('Metadata response exceeds safe bound')
        return json.loads(body)


def run():
    key = os.environ.get('OPENROUTER_API_KEY')
    if not key:
        raise RuntimeError('OPENROUTER_API_KEY_NOT_AVAILABLE')
    authenticated = get('https://openrouter.ai/api/v1/key', key)
    if not isinstance(authenticated.get('data'), dict):
        raise RuntimeError('Authentication failed')
    del authenticated
    prior = read(ROOT / 'outputs/research/backbone_duel_20261114/answer_contract/linux_full_prompt/provider_contract.json')
    limits = prior['limits']
    endpoints = get('https://openrouter.ai/api/v1/models/' + limits['model'] + '/endpoints')
    schema_source = 'fresh_public_metadata'
    try:
        schema = get('https://openrouter.ai/openapi.json')
    except urllib.error.HTTPError as error:
        if error.code != 403:
            raise
        saved_schema = ROOT / 'outputs/research/linux_migration_20261115/evaluation_provider_openapi.json'
        if file_hash(saved_schema) != prior['schema_sha256']:
            raise RuntimeError('Preserved official provider schema changed')
        schema = read(saved_schema)
        schema_source = 'Preserved official schema from earlier verified GET; fresh GET returned HTTP 403'
    fee = schema['components']['schemas']['ProviderPreferences']['properties']['max_price']['properties']['request']
    if not fee:
        raise RuntimeError('Zero request fee opt-in not supported')
    eligible = []
    for endpoint in endpoints['data']['endpoints']:
        price = endpoint.get('pricing', {})
        if (Decimal(price.get('prompt', 'Infinity')) * 1000000 <= Decimal(limits['input_per_million']) and
                Decimal(price.get('completion', 'Infinity')) * 1000000 <= Decimal(limits['output_per_million']) and
                endpoint.get('context_length', 0) >= limits['context_tokens'] and
                endpoint.get('max_completion_tokens', 0) >= limits['max_output_tokens']):
            eligible.append({field: endpoint.get(field) for field in ['provider_name', 'tag', 'pricing',
                             'quantization', 'context_length', 'max_completion_tokens']})
    if not eligible:
        raise RuntimeError('No provider satisfies original model/price/context/output limits')
    save(OUTPUT / 'provider_endpoints.json', endpoints)
    save(OUTPUT / 'provider_openapi.json', schema)
    receipt = dict(prior, checked_at=datetime.now(timezone.utc).isoformat(), authenticated=True,
        paid_calls=0, eligible_endpoints=eligible,
        schema_source=schema_source,
        endpoint_receipt_sha256=file_hash(OUTPUT / 'provider_endpoints.json'),
        schema_sha256=file_hash(OUTPUT / 'provider_openapi.json'))
    save(OUTPUT / 'provider_contract.json', receipt)
    try:
        checkpoint = get('https://huggingface.co/api/models/google/deplot?blobs=true')
    except urllib.error.HTTPError as error:
        save(OUTPUT / 'deplot_checkpoint_metadata.json', {'model': 'google/deplot',
            'http_error': error.code, 'checkpoint_downloaded': False, 'integration_authorized': False})
        checkpoint = {}
    if not checkpoint:
        print('Authentication passed; checkpoint metadata unavailable; zero paid calls')
        return
    save(OUTPUT / 'deplot_checkpoint_metadata.json', {'model': checkpoint.get('id'),
        'revision': checkpoint.get('sha'), 'license': checkpoint.get('cardData', {}).get('license'),
        'files': [{key: item.get(key) for key in ['rfilename', 'size']} for item in checkpoint.get('siblings', [])],
        'checkpoint_downloaded': False, 'integration_authorized': False})
    print('Authentication passed; eligible providers:', len(eligible), '; metadata only; zero paid calls')


if __name__ == '__main__':
    if (OUTPUT / 'provider_contract.json').exists():
        raise RuntimeError('Preserve completed preflight')
    run()
