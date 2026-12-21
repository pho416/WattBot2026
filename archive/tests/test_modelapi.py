"""ModelAPI preparation tests: synthetic transport only; no paid calls."""
from decimal import Decimal
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from wattbot.contracts import ContractError
from wattbot.generation.llm_io import TransportError
from wattbot_research.modelapi import MODEL, ModelAPIClient, ModelAPIHTTPError, ModelAPILimit, PreparedModelAPIBudget, account_summary, load_key
from wattbot_research import modelapi_submission


@pytest.fixture
def credential(tmp_path):
    path = tmp_path / 'modelapi.env'
    path.write_text('MODELAPI_KEY=synthetic-test-credential\n')
    path.chmod(0o600)
    return path


def limits():
    return ModelAPILimit(MODEL, '12.96', '51.84', 1048576,
        max_output_tokens=8192, max_request_bytes=512000)


def request():
    return {'model': MODEL, 'messages': [{'role': 'user', 'content': 'original evidence “energy”'}],
        'temperature': 0, 'max_tokens': 4096, 'response_format': {'type': 'json_object'},
        'provider': {'max_price': {'request': '0'}}}


def test_owner_only_credentials_and_no_symlink(credential, tmp_path):
    assert load_key(credential) == 'synthetic-test-credential'
    credential.chmod(0o644)
    with pytest.raises(ContractError, match='owner-only'):
        load_key(credential)
    credential.chmod(0o600)
    link = tmp_path / 'link'
    link.symlink_to(credential)
    with pytest.raises(ContractError, match='regular'):
        load_key(link)


@pytest.mark.parametrize('text', ['MODELAPI_KEY=\n', 'MODELAPI_KEY=a b\n', 'MODELAPI_KEY=a\nMODELAPI_KEY=b\n'])
def test_malformed_credentials_fail_closed(credential, text):
    credential.write_text(text)
    with pytest.raises(ContractError, match='malformed'):
        load_key(credential)


def test_chat_payload_preserves_contract_without_openrouter_fields():
    kwargs = request()
    body, reservation = limits().request(kwargs)
    assert body['model'] == MODEL
    for field in ('messages', 'temperature', 'response_format', 'max_tokens'):
        assert body[field] == kwargs[field]
    assert body['stream'] is False
    assert not {'usage', 'provider', 'reasoning'} & set(body)
    assert reservation > Decimal(0)
    full = dict(kwargs, messages=[{'role': 'user', 'content': 'a' * 512000}])
    with pytest.raises(ContractError, match='context'):
        limits().request(full)


@pytest.mark.parametrize('changes', [
    {'model': 'deepseek-v4-pro'}, {'stream': True}, {'max_tokens': 8193},
    {'reasoning': {'enabled': False}}, {'provider': {'allow_fallbacks': True}},
])
def test_unsupported_model_or_semantic_controls_fail_closed(changes):
    with pytest.raises(ContractError):
        limits().request(dict(request(), **changes))


def test_standard_curl_get_no_key_in_arguments(credential):
    seen = []
    def runner(arguments, **options):
        seen.append(arguments)
        assert 'synthetic-test-credential' not in repr(arguments)
        assert 'Authorization: Bearer synthetic-test-credential' in options['input']
        assert '--location' not in arguments and '--insecure' not in arguments
        assert arguments[arguments.index('--retry') + 1] == '0'
        assert 'data-binary' not in options['input']
        return SimpleNamespace(returncode=0, stdout='{"data": []}\nWATTBOT_HTTP_STATUS:200')
    assert ModelAPIClient(credential, runner=runner).read_only('/v1/models') == {'data': []}
    assert len(seen) == 1


def test_read_only_transport_cannot_call_chat(credential):
    def forbidden(*arguments, **options):
        raise AssertionError('Inference must not be dispatched')
    client = ModelAPIClient(credential, runner=forbidden)
    with pytest.raises(ContractError, match='cannot dispatch'):
        client.read_only('/v1/chat/completions')
    with pytest.raises(ContractError, match='Unapproved'):
        client._request('https://other-provider.example/v1/models')


@pytest.mark.parametrize('status', [403, 429])
def test_provider_rejections_capture_retry_after_without_retry(credential, status):
    seen = []
    def runner(arguments, **options):
        seen.append(arguments)
        path = Path(arguments[arguments.index('--dump-header') + 1])
        path.write_text('HTTP/2 ' + str(status) + '\nRetry-After: 180\nServer: cloudflare\n')
        return SimpleNamespace(returncode=0,
            stdout='{"error": "synthetic-test-credential"}\nWATTBOT_HTTP_STATUS:' + str(status))
    with pytest.raises(ModelAPIHTTPError) as caught:
        ModelAPIClient(credential, runner=runner).read_only('/v1/models')
    assert caught.value.http_status == status
    assert caught.value.headers['retry-after'] == '180'
    assert 'synthetic-test-credential' not in caught.value.raw_response
    assert len(seen) == 1


def test_transport_deadline_does_not_leak_key_or_retry(credential):
    def runner(arguments, **options):
        raise subprocess.TimeoutExpired(arguments, 30, output='synthetic-test-credential')
    with pytest.raises(TransportError, match='billing unknown') as caught:
        ModelAPIClient(credential, runner=runner).read_only('/v1/models')
    assert 'synthetic-test-credential' not in str(caught.value)


def test_unlimited_token_and_synthetic_limit_are_not_balance():
    summary = account_summary({'data': {'unlimited_quota': True,
        'total_available': -123, 'total_used': 123}}, {'hard_limit_usd': 100000000},
        {'total_usage': .0246}, {'data': {'quota_per_unit': 500000, 'quota_display_type': 'USD'}})
    assert summary['account_balance_verified'] is False
    assert summary['billing_unit_verified'] is False
    assert summary['token_total_available_raw'] == -123


def test_separate_draft_guard_and_restart_never_authorize_paid_calls(tmp_path):
    old = tmp_path / 'openrouter.json'
    old.write_text('{"entries": [{"question_id": "q145", "status": "uncertain"}]}')
    original = old.read_bytes()
    draft = tmp_path / 'modelapi'
    draft.mkdir()
    ledger = {'provider': 'modelapi.vn', 'state': 'draft_not_authorized', 'entries': []}
    (draft / 'global_budget.json').write_text(json.dumps(ledger))
    for _ in range(2):
        budget = PreparedModelAPIBudget(draft)
        with pytest.raises(ContractError, match='paid dispatch disabled'):
            budget.call('native', 'q145', limits(), request())
        assert budget._read()['entries'] == []
        assert old.read_bytes() == original
    ledger['entries'] = [{'status': 'uncertain'}]
    (draft / 'global_budget.json').write_text(json.dumps(ledger))
    with pytest.raises(ContractError, match='journal changed'):
        PreparedModelAPIBudget(draft).call()


def test_production_entry_wires_existing_scientific_bot(tmp_path, monkeypatch):
    output = tmp_path / 'modelapi'
    output.mkdir()
    protocol = {'reference': 'native-source', 'index': 'preserved-index', 'policy': 'selected-policy'}
    (tmp_path / 'protocol.json').write_text(json.dumps(protocol))
    (output / 'allocation_proposal.json').write_text(json.dumps({'proposed_limits': {
        'model': MODEL, 'input_per_million': '12.96', 'output_per_million': '51.84',
        'context_tokens': 1048576, 'max_output_tokens': 8192, 'max_request_bytes': 512000}}))
    (output / 'global_budget.json').write_text(json.dumps({
        'provider': 'modelapi.vn', 'state': 'draft_not_authorized', 'entries': []}))
    monkeypatch.setattr(modelapi_submission, 'verify_sources', lambda value: None)
    seen = []
    def constructor(*arguments, **options):
        seen.append((arguments, options))
        return SimpleNamespace()
    def pipeline(root, value, native_budget, model_limits):
        assert value == protocol and model_limits.model == MODEL
        assert model_limits.max_output_tokens == 4096
        return 'native-module', 'native-pipeline'
    monkeypatch.setattr(modelapi_submission, 'ModelAPISubmissionBot', constructor)
    monkeypatch.setattr(modelapi_submission, 'modelapi_pipeline', pipeline)
    bot = modelapi_submission.production_entry(tmp_path, output)
    assert bot.pipeline == 'native-pipeline'
    assert seen[0][1]['scientific_tag'] == 'modelapi_trial01_scientific'
    bot.native_budget.begin('q147')
    with pytest.raises(ContractError, match='paid dispatch disabled'):
        bot.native_budget.call('kohaku_source_native', 'native-closure-id', limits(), request())


def test_prediction_records_separate_provider_without_changing_answer(monkeypatch, tmp_path):
    import asyncio
    result = {'submission': {'answer_value': '2.1', 'ref_id': '["paper2026"]'},
        'actual_dollars': '.15', 'facts': [{'original_quote': 'Energy was 2.1 kWh.'}]}
    async def answer(self, question):
        return dict(result)
    monkeypatch.setattr(modelapi_submission.SubmissionKohakuWattBot, 'answer', answer)
    bot = object.__new__(modelapi_submission.ModelAPISubmissionBot)
    bot.limits = limits()
    bot.modelapi_scope = tmp_path
    bot.frozen_protocol_sha256 = 'a' * 64
    output = asyncio.run(bot.answer(SimpleNamespace(id='q147')))
    assert output['submission'] == result['submission'] and output['facts'] == result['facts']
    assert output['inference_provenance']['transport_provider'] == 'modelapi.vn'
    assert output['inference_provenance']['requested_model'] == MODEL
    assert output['inference_provenance']['total_accounted_usd'] == '.15'
    assert output['inference_provenance']['same_model_as_openrouter'] is False
