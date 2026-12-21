"""Free authentication/catalog checks only; no generation or spending approval."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import urllib.error
import urllib.request


def get_json(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {}, method='GET')
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = response.read(8_000_001)
        if len(payload) > 8_000_000:
            raise ValueError('Metadata response exceeds bound')
        return json.loads(payload)


def run():
    output = Path(__file__).parent / 'openrouter_metadata_check.json'
    if output.exists():
        raise RuntimeError('Refusing to replace an existing metadata check')
    key = os.environ.get('OPENROUTER_API_KEY')
    result = {'checked_at': datetime.now(timezone.utc).isoformat(), 'key_available': bool(key),
              'authenticated': False, 'paid_inference_calls': 0,
              'paid_execution_authorized': False,
              'remaining_gates': ['Windows workers stopped', 'Current source/protocol fidelity authorization',
                                  'Current per-request pricing and canonical budget reservations']}
    if key:
        try:
            authenticated = get_json('https://openrouter.ai/api/v1/key', {'Authorization': 'Bearer ' + key})
            result['authenticated'] = isinstance(authenticated.get('data'), dict)
            result['authentication_http_status'] = 200
            del authenticated
            if result['authenticated']:
                catalog = get_json('https://openrouter.ai/api/v1/models')
                model_id = 'deepseek/deepseek-v4.1-flash-1017'
                model = next((entry for entry in catalog.get('data', []) if entry.get('id') == model_id), None)
                result['historical_model_available'] = model is not None
                if model:
                    pricing = model['pricing']
                    result['model'] = model_id
                    result['input_per_million'] = str(Decimal(pricing['prompt']) * 1_000_000)
                    result['output_per_million'] = str(Decimal(pricing['completion']) * 1_000_000)
                    result['context_tokens'] = model['context_length']
                result['catalog_is_not_provider_or_fidelity_authorization'] = True
        except urllib.error.HTTPError as error:
            result['metadata_http_error'] = error.code
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, StopIteration) as error:
            result['metadata_error_type'] = type(error).__name__
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    run()
