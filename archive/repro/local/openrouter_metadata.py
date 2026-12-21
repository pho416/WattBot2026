"""GET-only OpenRouter verification. Never emits or persists credentials."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from dotenv import dotenv_values
from wattbot.generation.llm_io import NoRedirect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--model', action='append', default=[])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    key = os.environ.get('OPENROUTER_API_KEY') or dotenv_values(ROOT / '.env.openrouter').get('OPENROUTER_API_KEY')
    receipt = {'checked_at': datetime.now(timezone.utc).isoformat(), 'method': 'GET',
               'key_present': bool(key), 'physical_completion_calls': 0, 'requests': []}
    opener = urllib.request.build_opener(NoRedirect())

    def get(path, name, authenticated=False, fields=None):
        if authenticated and not key:
            receipt['requests'].append({'path': path, 'state': 'MISSING_CREDENTIAL'})
            return
        headers = {'Authorization': 'Bearer ' + key} if authenticated else {}
        request = urllib.request.Request('https://openrouter.ai/api/v1/' + path, headers=headers, method='GET')
        item = {'path': path, 'authenticated': authenticated}
        try:
            with opener.open(request, timeout=30) as response:
                data = json.load(response)
                item['http_status'] = response.status
            if fields is not None:
                data = {'data': {k: v for k, v in data.get('data', {}).items() if k in fields}}
            (args.output / name).write_text(json.dumps(data, indent=2), encoding='utf-8')
            item.update(state='PASS', receipt=name)
        except urllib.error.HTTPError as exc:
            item.update(state='HTTP_FAILURE', http_status=exc.code)
        except Exception as exc:
            message = str(exc)
            if key:
                message = message.replace(key, '[REDACTED]')
            item.update(state='NETWORK_FAILURE', error_type=type(exc).__name__, error=message)
        receipt['requests'].append(item)

    get('key', 'openrouter_key_sanitized.json', True,
        {'limit', 'limit_remaining', 'limit_reset', 'usage', 'usage_daily', 'usage_weekly',
         'usage_monthly', 'is_free_tier', 'is_provisioning_key', 'rate_limit', 'include_byok_in_limit'})
    get('credits', 'openrouter_credits.json', True, {'total_credits', 'total_usage'})
    get('models', 'openrouter_models.json')
    for index, model in enumerate(args.model):
        if len(model.split('/')) != 2 or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.:/' for c in model):
            raise ValueError('Invalid model identifier')
        get('models/' + model + '/endpoints', 'openrouter_endpoints_' + str(index) + '.json')
    (args.output / 'OPENROUTER_GET_RECEIPT.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
