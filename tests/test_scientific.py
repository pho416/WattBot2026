"""Synthetic source/proof contracts, not end-to-end inference evidence."""
import json
from decimal import Decimal
import pytest
from wattbot.contracts import ContractError,EvidenceError,EvidencePacket,Question,SourceSpan
from wattbot.corpus.store import table_rows
from wattbot.grounding.scientific import evaluate_proof, numbers, refine

def packet(text):
    return EvidencePacket('source','paper','source',1,'a'*64,text,[SourceSpan(0,len(text),text)],table=table_rows(text))

def numeric_fact(fid,value,unit,**extra):
    return dict(id=fid,evidence_id='source',lines=[1,1],value=value,unit=unit,
                scope_rationale='The original source reports this requested measurement.',**extra)

def answer(facts,expr,kind='scalar'):
    return dict(status='answer',answer_type=kind,facts=facts,expression=expr,explanation='Source-grounded result.')

def test_scientific_notation_token_and_source_binding():
    assert [v for _,v in numbers('1.0 × 10−4 kWh; 103,593 kWh')]==[Decimal('.0001'),Decimal(103593)]
    p=packet('A training run takes 103,593 kWh.\nInference energy is 1.0 × 10−4 kWh per inference.')
    a=numeric_fact('a','103593','kWh');b=numeric_fact('b','1e-4','kWh/inference');b['lines']=[2,2]
    raw=answer([a,b],{'op':'divide','args':[{'fact':'a'},{'fact':'b'}]})
    result=evaluate_proof(raw,Question('example','How many inferences match training energy?','inferences'),[p])
    assert result['submission']['answer_value']=='1035930000'
    assert p.text[result['facts'][1]['source_start']:result['facts'][1]['source_end']]==result['facts'][1]['original_quote']
    raw['facts'][0]['value']='592570000'
    with pytest.raises(EvidenceError):evaluate_proof(raw,Question('example','Question','inferences'),[p])

def test_table_coordinates_copy_actual_html_footnote():
    p=packet('| Metric | L/kWh |\n|---|---|\n| WUE<sup>5</sup> | 1.65 |')
    f=numeric_fact('a','1.65','L/kWh',cell={'row':0,'column':1})
    result=evaluate_proof(answer([f],{'fact':'a'}),Question('example','What is WUE?','liters per kWh'),[p])
    assert result['submission']['answer_value']=='1.65'
    assert 'WUE<sup>5</sup>' in result['facts'][0]['original_quote']
    f['cell']['column']=0
    with pytest.raises(EvidenceError):evaluate_proof(answer([f],{'fact':'a'}),Question('example','Question','L/kWh'),[p])

def test_units_gpu_hours_and_no_implicit_magnitude():
    p=packet('Training used 30,000 GPU hours on 96 GPUs.')
    a=numeric_fact('a','30000','GPU hours');b=numeric_fact('b','96','GPUs')
    r=evaluate_proof(answer([a,b],{'op':'divide','args':[{'fact':'a'},{'fact':'b'}]}),Question('example','Wall-clock days?','days'),[p])
    assert Decimal(r['submission']['answer_value'])>13 and Decimal(r['submission']['answer_value'])<14
    p=packet('Water consumption is 5.4 million liters.')
    with pytest.raises(EvidenceError):evaluate_proof(answer([numeric_fact('a','5.4','liters')],{'fact':'a'}),Question('example','Water?','liters'),[p])


def test_compound_unit_conversion_does_not_invent_precision_tail():
    source=packet('The limit is 2.1 billion gallons per day.')
    raw=answer([numeric_fact('a','2.1','billion gallons per day')],{'fact':'a'})
    result=evaluate_proof(raw,Question('example','What is the limit?','billion gallons per day'),[source])
    assert result['submission']['answer_value']=='2.1'


def test_exact_count_does_not_match_k_plus_source_token():
    source = packet('Amazon had 19K+ electric delivery vans in 2023.')
    raw = answer([numeric_fact('vans', '19000', 'electric delivery vans')], {'fact': 'vans'})
    with pytest.raises(EvidenceError, match='original numeric token'):
        evaluate_proof(raw, Question('example', 'How many vans?', 'electric delivery vans'), [source])

def test_categorical_pair_and_original_terms_only():
    p=packet('The system outperforms Model-A and Model-B.')
    facts=[dict(id=k,evidence_id='source',lines=[1,1],text=v,scope_rationale='The source names the model.') for k,v in [('a','Model-A'),('b','Model-B')]]
    raw=answer(facts,{'op':'pair','args':[{'fact':'a'},{'fact':'b'}]},'pair')
    assert evaluate_proof(raw,Question('example','Which two models?','is_blank'),[p])['submission']['answer_value']=='(Model-A,Model-B)'
    facts[0]['text']='Model-C'
    with pytest.raises(EvidenceError):evaluate_proof(raw,Question('example','Which models?','is_blank'),[p])

def test_invalid_proof_preserves_native_answer_and_failure_reason():
    p=packet('Energy is 2 kWh.')
    native={'status':'answer','submission':dict(id='example',answer_value='2',answer_unit='kWh',ref_id='["paper"]',explanation='Native answer.')}
    raw=answer([numeric_fact('a','9','kWh')],{'fact':'a'})
    result=refine(Question('example','Energy?','kWh'),native,[p],lambda *args:{'content':json.dumps(raw)})
    assert result['submission']==native['submission'] and result['verification']=='unverified_native_fallback'
    assert len(result['proof_attempts'])==2 and result['proof_attempts'][-1]['issues']

def test_expression_cannot_execute_code_or_use_unbound_constants():
    p=packet('Energy is 2 kWh.');raw=answer([numeric_fact('a','2','kWh')],{'constant':'__import__("os")'})
    with pytest.raises(ContractError):evaluate_proof(raw,Question('example','Energy?','kWh'),[p])

def test_extra_quoted_text_cannot_erase_an_explicit_numeric_operand():
    p=packet('The reported energy is 53 kWh.')
    f=numeric_fact('a','53','kWh',text='The reported energy is 53 kWh.')
    raw=answer([f],{'op':'pair','args':[{'fact':'a'},{'fact':'a'}]})
    result=evaluate_proof(raw,Question('example','Energy?','kWh'),[p])
    assert result['submission']['answer_value']=='53'
    assert result['lossless_schema_normalizations']
