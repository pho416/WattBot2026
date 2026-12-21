"""Offline regressions for shared transport/parser repairs; no network calls."""
from dataclasses import asdict, replace
import io
import json
from pathlib import Path
import urllib.error

import pytest

from wattbot.generation.llm_io import TransportError, request_json
from wattbot.common import digest
from wattbot.generation.transport import _worker, bounded_call, ENDPOINT
from wattbot.generation.reservations import BudgetSpec, BudgetedOpenRouter
from wattbot.contracts import ContractError


def response(raw):
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self,size): return raw
    return Response()


def test_raw_invalid_http_json_retained_and_redacted():
    with pytest.raises(TransportError) as caught:
        request_json(ENDPOINT, {}, 'isolated-key', 1,
                     opener=lambda *a,**k:response(b'proxy failed isolated-key'))
    assert caught.value.raw_response == 'proxy failed [REDACTED_API_KEY]'


def test_worker_preserves_http_error_body(monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY','isolated-key')
    def fail(*args,**kwargs):
        raise urllib.error.HTTPError(ENDPOINT,401,'Unauthorized',{},io.BytesIO(b'invalid isolated-key'))
    class Opener:
        open = staticmethod(fail)
    monkeypatch.setattr('urllib.request.build_opener',lambda *a:Opener())
    class Connection:
        def send(self,value): self.value=value
        def close(self): pass
    connection=Connection()
    _worker(connection,{},1)
    assert connection.value['http_status']==401
    assert connection.value['raw_response']=='invalid [REDACTED_API_KEY]'
    assert 'isolated-key' not in str(connection.value)


def error_worker(connection,body,timeout):
    connection.send({'error':'HTTP 502 proxy failed','http_status':502,'raw_response':'proxy raw'})
    connection.close()


def test_actual_bounded_process_preserves_diagnostics():
    with pytest.raises(TransportError) as caught:
        bounded_call({},5,worker=error_worker)
    assert caught.value.http_status==502
    assert caught.value.raw_response=='proxy raw'


def deadline_echo_worker(connection,body,timeout):
    connection.send({'response':{'timeout':timeout}})
    connection.close()


def test_bounded_transport_honors_locked_deadline_above_30_seconds():
    assert bounded_call({},120,worker=deadline_echo_worker)=={'timeout':120}


def test_v2_transport_error_is_durable_and_halts(monkeypatch,tmp_path):
    monkeypatch.setenv('OPENROUTER_API_KEY','isolated-key')
    calls=[]
    def fail(*args):
        calls.append(1)
        raise TransportError('HTTP 502',raw_response='upstream proxy failure',http_status=502)
    spec=BudgetSpec(provider_order=('provider-a',))
    client=BudgetedOpenRouter(tmp_path,spec,approved_digest=digest(asdict(spec)),pricing_verified=True,
                             model_context_limit=100000,transport=fail)
    client.current_id='q1'
    with pytest.raises(TransportError): client.complete('system','prompt')
    raw=json.loads((tmp_path/'transport-error-0001.json').read_text())
    assert raw=={'raw_response':'upstream proxy failure','http_status':502}
    request=json.loads((tmp_path/'request-0001.json').read_text())
    assert request['provider']['order']==['provider-a']
    client.current_id='q2'
    with pytest.raises(ContractError,match='run halted'): client.complete('system','prompt')
    assert len(calls)==1


@pytest.mark.parametrize('changes', [{'model':''}, {'model':'no-provider-slash'},
    {'endpoint':'https://other.example/chat/completions'}, {'provider_order':(' ',)}])
def test_v2_model_provider_endpoint_validation(changes):
    with pytest.raises(ContractError): replace(BudgetSpec(),**changes).validate()

