"""ModelAPI preparation transport and request contracts; no authorized inference."""
from dataclasses import dataclass
from pathlib import Path
import json
import os
import stat
import subprocess
import tempfile

from wattbot.generation.api_budget import ModelLimit
from wattbot.contracts import ContractError
from wattbot.generation.llm_io import MAX_RESPONSE_BYTES, TransportError

BASE_URL = 'https://modelapi.vn/v1'
MODEL = 'deepseek-v4-flash'
READ_ONLY_ROUTES = {
    '/v1/models', '/api/usage/token/', '/api/pricing', '/api/status',
    '/v1/dashboard/billing/subscription', '/v1/dashboard/billing/usage',
}


def load_key(path=None):
    path = Path(path) if path is not None else Path.home() / '.config/wattbot/modelapi.env'
    details = path.lstat()
    if (not stat.S_ISREG(details.st_mode) or details.st_uid != os.getuid() or
            stat.S_IMODE(details.st_mode) & 0o077):
        raise ContractError('ModelAPI credential file must be owner-only and regular')
    values = [line.split('=', 1)[1].strip() for line in path.read_text().splitlines()
              if line.startswith('MODELAPI_KEY=')]
    if len(values) != 1 or not values[0] or any(char.isspace() for char in values[0]):
        raise ContractError('Missing or malformed ModelAPI credential')
    return values[0]


class ModelAPIHTTPError(TransportError):
    def __init__(self, status, *, raw_response, headers):
        super().__init__(f'ModelAPI HTTP {status}', raw_response=raw_response, http_status=status)
        self.headers = headers


class ModelAPIClient:
    def __init__(self, key_path=None, *, runner=subprocess.run):
        self.key_path, self.runner = key_path, runner

    def _request(self, route, *, body=None, deadline=30):
        if route not in READ_ONLY_ROUTES | {'/v1/chat/completions'}:
            raise ContractError('Unapproved ModelAPI endpoint')
        if (body is None) != (route in READ_ONLY_ROUTES):
            raise ContractError('Endpoint/method mismatch')
        if type(deadline) is not int or not 2 <= deadline <= 120:
            raise ContractError('Invalid ModelAPI deadline')
        key = load_key(self.key_path)
        configuration = 'header = ' + json.dumps('Authorization: Bearer ' + key) + '\n'
        configuration += 'header = "Accept: application/json"\n'
        if body is not None:
            configuration += 'header = "Content-Type: application/json"\n'
            configuration += 'data-binary = ' + json.dumps(json.dumps(body, ensure_ascii=False), ensure_ascii=False) + '\n'
        with tempfile.TemporaryDirectory(prefix='wattbot-modelapi-') as directory:
            headers_path = Path(directory) / 'headers'
            arguments = ['curl', '--silent', '--show-error', '--config', '-',
                '--proto', '=https', '--max-redirs', '0', '--retry', '0',
                '--connect-timeout', '15', '--max-time', str(deadline - 1),
                '--max-filesize', str(MAX_RESPONSE_BYTES), '--dump-header', str(headers_path),
                '--write-out', '\nWATTBOT_HTTP_STATUS:%{http_code}',
                'https://modelapi.vn' + route]
            try:
                result = self.runner(arguments, input=configuration, text=True,
                    capture_output=True, timeout=deadline)
            except subprocess.TimeoutExpired:
                raise TransportError('ModelAPI wall deadline; completion/billing unknown') from None
            if result.returncode:
                raise TransportError('ModelAPI client failure; completion/billing unknown')
            raw, separator, status = result.stdout.rpartition('\nWATTBOT_HTTP_STATUS:')
            raw = raw.replace(key, '[REDACTED_API_KEY]')
            if not separator or not status.isdigit() or len(raw.encode('utf-8')) > MAX_RESPONSE_BYTES:
                raise TransportError('Invalid bounded ModelAPI HTTP response')
            headers = {}
            if headers_path.exists():
                for line in headers_path.read_text(errors='replace').splitlines():
                    if line.startswith('HTTP/'):
                        headers = {}
                    elif ':' in line:
                        name, value = line.split(':', 1)
                        if name.lower() in {'retry-after', 'content-type', 'server'}:
                            headers[name.lower()] = value.strip().replace(key, '[REDACTED_API_KEY]')
            if int(status) != 200:
                raise ModelAPIHTTPError(int(status), raw_response=raw, headers=headers)
            try:
                data = json.loads(raw)
            except ValueError:
                raise TransportError('Invalid ModelAPI JSON; billing unknown', raw_response=raw) from None
            if not isinstance(data, dict):
                raise TransportError('ModelAPI JSON must be an object')
            return data

    def read_only(self, route):
        if route not in READ_ONLY_ROUTES:
            raise ContractError('Read-only investigation cannot dispatch inference')
        return self._request(route)


@dataclass(frozen=True)
class ModelAPILimit(ModelLimit):
    def validate(self):
        if self.model != MODEL:
            raise ContractError('Explicit approved ModelAPI alias required')
        self._surrogate().validate()

    def _surrogate(self):
        return ModelLimit('modelapi/' + MODEL, self.input_per_million,
            self.output_per_million, self.context_tokens, self.max_output_tokens,
            self.max_request_bytes, self.deadline_seconds)

    def request(self, kwargs):
        self.validate()
        if kwargs.get('model') != self.model:
            raise ContractError('ModelAPI model switch or fallback prohibited')
        if kwargs.get('reasoning') is not None:
            raise ContractError('ModelAPI reasoning controls require provider verification')
        provider = kwargs.get('provider', {})
        if provider not in ({}, {'max_price': {'request': '0'}}):
            raise ContractError('Cannot silently translate OpenRouter routing controls')
        body, reserve = self._surrogate().request(dict(kwargs, model='modelapi/' + MODEL))
        body.update(model=MODEL)
        for name in ('provider', 'reasoning', 'usage'):
            body.pop(name)
        return body, reserve


def account_summary(token, subscription, usage, status):
    values = token.get('data', {})
    return {
        'token_unlimited_quota': values.get('unlimited_quota'),
        'token_total_granted_raw': values.get('total_granted'),
        'token_total_used_raw': values.get('total_used'),
        'token_total_available_raw': values.get('total_available'),
        'quota_per_unit_advertised': status.get('data', {}).get('quota_per_unit'),
        'display_currency_advertised': status.get('data', {}).get('quota_display_type'),
        'billing_total_usage_raw': usage.get('total_usage'),
        'subscription_hard_limit_usd': subscription.get('hard_limit_usd'),
        'account_balance_verified': False,
        'billing_unit_verified': False,
        'reason': 'Unlimited token quota and subscription limits do not establish prepaid account balance or billing conversion',
    }


class PreparedModelAPIBudget:
    def __init__(self, directory):
        self.directory = Path(directory)

    def _read(self):
        data = json.loads((self.directory / 'global_budget.json').read_text())
        if data.get('provider') != 'modelapi.vn' or data.get('state') != 'draft_not_authorized' or data.get('entries'):
            raise ContractError('ModelAPI preparation journal changed')
        return data

    def call(self, *arguments, **options):
        self._read()
        raise ContractError('ModelAPI paid dispatch disabled: explicit pilot approval, verified credits/billing and runtime reservation guard required')
