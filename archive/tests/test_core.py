import copy
from dataclasses import asdict
from decimal import Decimal
import json
from pathlib import Path

import pytest

from wattbot.contracts import *
from wattbot.corpus.store import Corpus, table_rows
from wattbot.grounding.numeric import calculate, quantity, format_quantity
from wattbot.generation.planning import analyze
from wattbot.grounding.verification import verify, submission
from wattbot.retrieval.hybrid import TokenBudget, assemble
from wattbot.native.vertical_slice import WattBot
from wattbot_research.extractive import ExtractiveGenerator
from wattbot.generation.reservations import BudgetSpec, BudgetedOpenRouter
from wattbot.common import digest


def packet(text='Measured energy was 5.4 million kWh in 2024.',doc='paper'):
    return EvidencePacket(doc+':1',doc,doc+':1',2,'a'*64,text,[SourceSpan(0,len(text),text)],table=table_rows(text))


def proof(p=None):
    p=p or packet()
    return {'status':'answer','answer_type':'scalar','facts':[{'id':'f1','slot':'s0','evidence_id':p.id,
           'quote':p.text,'value':'5.4','unit':'million kWh'}], 'expression':{'fact':'f1'},
           'slot_checks':[{'slot':'s0','facts':['f1'],'judgment':'supported'}],
           'scope_checks':[{'requirement':'2024','evidence_id':p.id,'quote':p.text,'judgment':'matched','facts':['f1']}],
           'claims':[{'text':'Energy consumption','facts':['f1']}],'explanation':'Supported energy measurement.'}


def plan(unit='kWh'):
    return QuestionPlan('What was energy consumption in 2024?',unit,'scalar',(Slot('s0','energy'),),scope=('2024',))


def test_schema_and_leakage():
    with pytest.raises(ContractError):
        Question.from_dict({'id':'q1','question':'What?','answer_unit':'kWh','answer_value':'10'})
    with pytest.raises(ContractError):
        Question.from_dict({'id':'../q1','question':'What?','answer_unit':'kWh'})
    with pytest.raises(ContractError):
        SubmissionAnswer('q1','is_blank','kWh','["paper"]','No evidence')


def test_provenance_scale_citation_offsets():
    p=packet(); r=verify(proof(p),plan(),[p])
    assert r.value=='5400000' and r.citations==['paper']
    f=r.facts[0]
    assert p.text[f['source_start']:f['source_end']]==f['original_quote']
    assert f['source_sha256']=='a'*64 and f['page']==2
    assert submission(Question('q1','Question','kWh'),r).ref_id=='["paper"]'


@pytest.mark.parametrize('change',[{'quote':'Energy was 9.0 million kWh.'},{'unit':'kWh'},{'value':'54'}])
def test_reject_unanchored_or_rescaled(change):
    raw=proof();raw['facts'][0].update(change)
    with pytest.raises(EvidenceError):
        verify(raw,plan(),[packet()])


def test_no_punctuation_fabrication():
    p=packet('The energy is 1*2 kWh.')
    raw=proof(p);raw['facts'][0].update(quote='The energy is 12 kWh.',value='12',unit='kWh')
    with pytest.raises(EvidenceError):verify(raw,plan(),[p])


def test_scope_cannot_borrow_another_paper():
    p=packet();other=packet('Measurement year 2024.','other')
    raw=proof(p);raw['scope_checks'][0].update(evidence_id=other.id,quote=other.text)
    with pytest.raises(EvidenceError,match='another document'):verify(raw,plan(),[p,other])
    raw=proof(p);del raw['scope_checks'][0]['facts']
    with pytest.raises(ContractError):verify(raw,plan(),[p])


def test_table_atomic_and_column_unit_binding():
    p=packet('| Model | Energy (million kWh) | Water (liter) |\n|---|---|---|\n| A | 5.4 | 20 |')
    raw=proof(p);raw['scope_checks']=[]
    raw['facts'][0].update(quote='| A | 5.4 | 20 |',cell={'row':0,'column':1,'unit_quote':'million kWh'})
    r=verify(raw,QuestionPlan('Energy?','kWh','scalar',(Slot('s0','energy'),)),[p])
    assert r.value=='5400000'
    raw['facts'][0]['unit']='kWh'
    with pytest.raises(EvidenceError):verify(raw,plan(),[p])
    raw['facts'][0].update(unit='million kWh',cell={'row':0,'column':2,'unit_quote':'million kWh'})
    with pytest.raises(EvidenceError):verify(raw,plan(),[p])


def test_pdf_audit_table_empty_corner_and_cell_currency():
    # Shape observed in the authorized PDF audit: an empty corner header and
    # per-cell dollar/hour units must retain the H20 column association.
    p=packet('||**H100**|**H20**|\n|---|---|---|\n|**Price per chip**|$11.06/hr|$4.63/hr *|')
    assert len(p.table['header']['cells'])==3
    f={'id':'f','value':'4.63','unit':'$/hr','quote':'|**Price per chip**|$11.06/hr|$4.63/hr *|',
       'cell':{'row':0,'column':2,'unit_quote':'$4.63/hr *'}}
    assert format_quantity(quantity(f,p),'USD/hour')=='4.63'


def test_ragged_table_fidelity():
    p=packet('| Model | kWh |\n|---|---|\n| A | 5.4 | extra |')
    f=proof(p)['facts'][0]|{'unit':'kWh','cell':{'row':0,'column':1,'unit_quote':'kWh'}}
    with pytest.raises(EvidenceError) as err:quantity(f,p)
    assert err.value.reason=='insufficient_source_fidelity'


def test_decimal_arithmetic_and_dimensions():
    p=packet('Energy was 0.1 kWh and 0.2 kWh.')
    fs={i:quantity({'id':i,'value':v,'unit':'kWh','quote':p.text},p) for i,v in [('a','0.1'),('b','0.2')]}
    result=calculate({'op':'add','args':[{'fact':'a'},{'fact':'b'}]},fs)
    assert format_quantity(result,'Wh')=='300'
    assert result.facts==frozenset({'a','b'})
    with pytest.raises(EvidenceError):format_quantity(result,'liter')
    with pytest.raises(ContractError):calculate({'constant':'2'},fs)
    assert [format_quantity(x,'kWh') for x in calculate({'op':'pair','args':[{'fact':'b'},{'fact':'a'}]},fs)]==['0.2','0.1']
    with pytest.raises(EvidenceError):calculate({'op':'range','args':[{'fact':'b'},{'fact':'a'}]},fs)
    assert format_quantity(calculate({'op':'lt','args':[{'fact':'a'},{'fact':'b'}]},fs),'1')=='1'


def test_categorical_and_boolean():
    p=packet('The provider is Backblaze B2.')
    raw=proof(p);raw['scope_checks']=[];raw['facts'][0].pop('value');raw['facts'][0].pop('unit')
    raw['facts'][0]['text']='Backblaze B2';raw['answer_type']='categorical'
    pl=QuestionPlan('Which provider?','is_blank','categorical',(Slot('s0','provider'),))
    assert verify(raw,pl,[p]).value=='Backblaze B2'
    raw['answer_type']='boolean';raw['expression']={'op':'statement','fact':'f1','verdict':'entailed','rationale':'Source names the queried provider.'}
    pl=QuestionPlan('Is the provider Backblaze B2?','is_blank','boolean',pl.slots)
    assert verify(raw,pl,[p]).value=='1'


@pytest.mark.parametrize('reason',['missing_evidence','contradictory_evidence','unsupported_inference','insufficient_source_fidelity'])
def test_refusal_reasons(reason):
    r=verify({'status':'insufficient','reason':reason,'missing':['operand unavailable'],'explanation':'Cannot support it.'},plan(),[])
    assert r.reason==reason and r.citations==[]
    assert submission(Question('q1','What?','kWh'),r).answer_value=='is_blank'


def corpus_fixture():
    chunks=[{'chunk_id':f'c{i}','doc_id':f'd{i}','section_id':'s','page_number':1,
             'text':text,'content_type':'text','section_path':[],'title':'Fixture'} for i,text in
            enumerate(['Facility Zephyr consumed 7.25 kWh.','Facility Borealis consumed 8.5 kWh.'])]
    return Corpus(chunks,{f'd{i}':{'source_sha256':'a'*64} for i in range(2)})


def test_operand_reservations_and_execution_failure():
    corpus=corpus_fixture();pl=QuestionPlan('Compare A versus B','kWh','pair',(Slot('s0','A'),Slot('s1','B')))
    c=RetrievedCandidates({'s0':[corpus.chunks[0]],'s1':[corpus.chunks[1]],'original':[corpus.chunks[0]]})
    ps,_=assemble(corpus,pl,c,TokenBudget(1000,str.split))
    assert {p.doc_id for p in ps}=={'d0','d1'}
    class Search:
        def retrieve(self,*args):return c
    class Broken:
        def complete(self,*args,**kwargs):raise TimeoutError('execution failed')
    with pytest.raises(TimeoutError):WattBot(corpus,Search(),TokenBudget(1000,str.split),Broken()).answer(Question('q','Energy?','kWh'))


def test_actual_extractor_pipeline_over_fixture_not_llm():
    corpus=corpus_fixture()
    class Search:
        def retrieve(self,*args):return RetrievedCandidates({'s0':corpus.chunks,'original':corpus.chunks})
    # This unit test isolates assembly and proof behavior. The separately recorded
    # corpus smoke uses the real BM25/BGE/cross-encoder implementation.
    r=WattBot(corpus,Search(),TokenBudget(1000,str.split),ExtractiveGenerator(),recovery_rounds=0).answer(
        Question('synthetic','What did Facility Zephyr consume in kWh?','kWh'))
    assert r['submission']['answer_value']=='7.25'
    assert r['rounds'][0]['decision_stage']=='verified_answer'
    assert r['rounds'][0]['anchored_facts']==r['rounds'][0]['proposed_facts']==1


@pytest.mark.parametrize('status',['insufficient','answer'])
def test_diagnostics_do_not_turn_null_facts_into_execution_or_scientific_errors(status):
    corpus=corpus_fixture()
    class Search:
        def retrieve(self,*args):return RetrievedCandidates({'s0':corpus.chunks})
    class Response:
        def complete(self,*args,**kwargs):
            raw={'status':status,'facts':None,'reason':'missing_evidence',
                 'missing':['No supporting source for the requested property.'],
                 'explanation':'The supplied passages concern a different property.'}
            return {'content':json.dumps(raw)}
    bot=WattBot(corpus,Search(),TokenBudget(1000,str.split),Response(),recovery_rounds=0)
    if status=='answer':
        with pytest.raises(ContractError):bot.answer(Question('q','What is the property?','kWh'))
    else:
        result=bot.answer(Question('q','What is the property?','kWh'))
        assert result['status']=='abstain'
        assert result['rounds'][0]['decision_stage']=='generation'
        assert result['rounds'][0]['anchored_facts']==result['rounds'][0]['proposed_facts']==0


def test_budget_approval_and_fail_stop(monkeypatch,tmp_path):
    monkeypatch.setenv('OPENROUTER_API_KEY','test-secret')
    spec=BudgetSpec();approved=digest(asdict(spec));calls=[]
    def transport(body,deadline):
        calls.append(body)
        return {'choices':[{'finish_reason':'stop','message':{'content':'{}'}}],'usage':{'cost':0.001}}
    with pytest.raises(ContractError):BudgetedOpenRouter(tmp_path,spec,approved_digest='no',pricing_verified=True,model_context_limit=100000,transport=transport)
    client=BudgetedOpenRouter(tmp_path,spec,approved_digest=approved,pricing_verified=True,model_context_limit=100000,transport=transport)
    client.current_id='q1';client.complete('system','prompt')
    assert len(calls)==1 and (tmp_path/'response-0001.json').exists()
    assert client.entries[0]['status']=='completed'
    client.transport=lambda *args: {'usage':{},'error':{'message':'test'}}
    client.current_id='q2'
    with pytest.raises(ContractError):client.complete('system','prompt')
    client.current_id='q3'
    with pytest.raises(ContractError,match='run halted'):client.complete('system','prompt')
    assert len(client.entries)==2


def test_official_scorer_contracts():
    from wattbot.evaluation import grade_rows
    root=Path(__file__).resolve().parents[2]
    gold=[{'id':'synthetic1','answer_value':'(1, 2)','answer_unit':'kWh','ref_id':'["a", "b", "c"]'},
          {'id':'synthetic2','answer_value':'is_blank','answer_unit':'kWh','ref_id':'is_blank'}]
    perfect=[g|{'explanation':'Synthetic scorer fixture.'} for g in gold]
    assert grade_rows(root,gold,perfect)['official_score']==1
    partial=copy.deepcopy(perfect);partial[0]['ref_id']='["a"]'
    r=grade_rows(root,gold,partial)
    assert r['per_question'][0]['citation_f1']==0.5
    assert r['official_score']==pytest.approx(.95)
    partial[0]['answer_value']='is_blank';partial[0]['ref_id']='is_blank'
    partial[1]['answer_value']='9';partial[1]['ref_id']='["a"]'
    r=grade_rows(root,gold,partial)
    assert r['false_abstentions']==1 and r['false_answers_on_na']==1
    with pytest.raises(ContractError):grade_rows(root,gold,partial[:1])

@pytest.mark.parametrize('quote,value,source,target,expected',[
    ('The plant uses 6 million gallons of water per day.','6','million gallons per day','million gallons per day','6'),
    ('Waste reached 31 million tonnes.','31','million tonnes','metric tons','31000000'),
    ('A request uses 0.6 watt-hours (Wh) of electricity.','0.6','watt-hours (Wh)','Wh','0.6'),
    ('The service costs 140% more.','140','percent','percent','140'),
    ('The system uses 8- bit quantization.','8','bits','bits','8'),
    ('Demand fell to 12 gigawatts.','12','gigawatts','GW','12'),
    ('Throughput increased 3 times.','3','times','multiplier','3'),
])
def test_exact_unit_aliases_preserve_source_scale(quote,value,source,target,expected):
    p=packet(quote)
    q=quantity({'id':'f','quote':quote,'value':value,'unit':source},p)
    assert format_quantity(q,target)==expected


@pytest.mark.parametrize('quote,value,source,target',[
    ('Waste reached 31 million tonnes.','31','tonnes','metric tons'),
    ('Demand reached 12 gigawatts.','12','watts','W'),
    ('The rate was 140 basis points.','140','percent','percent'),
    ('The memory uses 8 bytes.','8','bits','bits'),
    ('The plant uses 6 gallons.','6','gallons','liters'),
])
def test_unit_aliases_do_not_license_scale_or_dimension_guesses(quote,value,source,target):
    p=packet(quote)
    with pytest.raises(EvidenceError):
        q=quantity({'id':'f','quote':quote,'value':value,'unit':source},p)
        format_quantity(q,target)
