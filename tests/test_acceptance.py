"""Focused regressions for durable execution and actual source recovery."""
from dataclasses import asdict
import json
from pathlib import Path

import pytest

from wattbot.contracts import ContractError, EvidenceError, Question
from wattbot.corpus.store import Corpus
from wattbot.generation.reservations import BudgetSpec, BudgetedOpenRouter
from wattbot.native.runner import export
from wattbot.common import digest

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('bad_response',[
    {'usage':{'cost':'2'},'choices':[]},
    {'usage':{},'choices':[]},
    {'usage':{'cost':'NaN'},'choices':[]},
    {'usage':{'cost':0.001},'choices':[{'finish_reason':'length','message':{'content':'{}'}}]},
])
def test_provider_failure_raw_saved_and_run_halted(monkeypatch,tmp_path,bad_response):
    monkeypatch.setenv('OPENROUTER_API_KEY','isolated-test-key')
    spec=BudgetSpec();calls=[]
    def transport(*args):calls.append(1);return bad_response
    client=BudgetedOpenRouter(tmp_path,spec,approved_digest=digest(asdict(spec)),pricing_verified=True,
                             model_context_limit=100000,transport=transport)
    client.current_id='q1'
    with pytest.raises(ContractError):client.complete('system','prompt')
    assert json.loads((tmp_path/'response-0001.json').read_text())==bad_response
    client.current_id='q2'
    with pytest.raises(ContractError):client.complete('system','prompt')
    assert len(calls)==1


def test_unknown_request_resume_cannot_send(monkeypatch,tmp_path):
    monkeypatch.setenv('OPENROUTER_API_KEY','isolated-test-key')
    spec=BudgetSpec();kwargs={'approved_digest':digest(asdict(spec)),'pricing_verified':True,'model_context_limit':100000}
    client=BudgetedOpenRouter(tmp_path,spec,**kwargs)
    client.entries.append({'number':1,'question_id':'q1','status':'reserved','budget_digest':kwargs['approved_digest'],
                           'request_hash':'a'*64,'reservation_dollars':'.05'})
    client.persist()
    resumed=BudgetedOpenRouter(tmp_path,spec,transport=lambda *a:pytest.fail('Must never request'),**kwargs)
    resumed.current_id='q2'
    with pytest.raises(ContractError,match='run halted'):resumed.complete('system','prompt')


def test_incomplete_execution_not_exported(tmp_path):
    (tmp_path/'questions').mkdir()
    (tmp_path/'questions/q1.json').write_text(json.dumps({'id':'q1','status':'execution_error','configuration_digest':'x'}))
    with pytest.raises(ContractError,match='Execution errors'):export(tmp_path,['q1'],'x')
    assert not (tmp_path/'submission.csv').exists()


def test_original_pdf_recovery_restores_omitted_footnote(tmp_path):
    # Actual source, hash verification, native extraction and rendering. No OCR
    # or paid vision is claimed by this integration test.
    audit=json.loads((ROOT/'outputs/core_v2/fidelity_v1/audit.json').read_text(encoding='utf-8'))
    case=next(c for c in audit['cases'] if c['doc_id']=='chen2024')
    corpus=Corpus.load(ROOT)
    packet=corpus.packet(case['chunk_id'])
    recovered=corpus.recover_page(packet.doc_id,packet.page,tmp_path)
    assert 'not readily available' not in packet.text
    assert 'not readily available' in recovered.text
    assert recovered.source_sha256==packet.source_sha256
    assert recovered.source_kind=='original_pdf_page'
    assert Path(recovered.image_path).read_bytes().startswith(b'\x89PNG')
    corpus.documents[packet.doc_id]['source_sha256']='0'*64
    with pytest.raises(EvidenceError) as err:corpus.recover_page(packet.doc_id,packet.page,tmp_path)
    assert err.value.reason=='insufficient_source_fidelity'

