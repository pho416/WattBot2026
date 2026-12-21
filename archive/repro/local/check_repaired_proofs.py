"""Explicit analyst-proof/counterfactual checks on the after-delivery packets."""
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from wattbot.contracts import EvidencePacket, SourceSpan, Question
from wattbot.grounding.scientific import numbers
from wattbot.retrieval.source_selection import evaluate_source_bound
from wattbot.grounding.operand_verification import verify_operand_bindings
from wattbot.retrieval.scope_selection import requirements
from wattbot.corpus.table_geometry import numeric_cell_binding

OUT=ROOT/'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'


def main():
    packets=[]
    for item in json.loads((OUT/'q222_AFTER_PACKETS.json').read_text()):
        item['spans']=[SourceSpan(**s) for s in item['spans']]
        packets.append(EvidencePacket(**item))
    packet=next(p for p in packets if p.source_kind=='original_pdf_geometry_table' and p.doc_id=='gao2025')
    q=Question.from_dict(json.loads((OUT/'prompt_0003.json').read_text())['question'])
    column=next(i for i,h in enumerate(packet.table['header']['cells']) if 'tCO2e' in h)
    facts=[]
    for index,role in enumerate(requirements(q)):
        if not role['numeric']:
            continue
        entity=role['entity']
        row=next(i for i,r in enumerate(packet.table['rows']) if entity and entity.casefold() in ' '.join(r['cells'][:2]).casefold())
        annotation=numeric_cell_binding(packet,row,column)
        value=annotation['value'] if annotation else next(numbers(packet.table['rows'][row]['cells'][column]))[1]
        facts.append({'id':'operand'+str(index),'evidence_id':packet.id,'lines':[1,1],
            'cell':{'row':row,'column':column,'row_label_column':1}, 'value':str(value),'unit':'tCO2e',
            'scope_rationale':'Direct reported training-emissions cell with source row identity, header and local notes preserved.'})
    assert len(facts)==2
    raw={'status':'answer','answer_type':'scalar','facts':facts,'expression':{'op':'divide','args':[{'fact':f['id']} for f in facts]},
         'explanation':'Ratio of the two reported source-bound measurements.'}
    observations=[]
    def check(label,proof,source_packets,expected):
        try:
            evaluated=evaluate_source_bound(ROOT,proof,q,source_packets)
            assessment=verify_operand_bindings(q,evaluated,source_packets)
            result={'label':label,'passed':True,'answer':evaluated['submission'], 'bindings':assessment}
        except Exception as error:
            result={'label':label,'passed':False,'error_type':type(error).__name__,'error':str(error)}
        assert result['passed']==expected, result
        observations.append(result)
    check('analyst_constructed_correct_table_cells_not_model_output',raw,packets,True)
    wrong=deepcopy(raw);wrong['facts'][0]['cell']['row']=wrong['facts'][1]['cell']['row']
    check('wrong_row_must_reject',wrong,packets,False)
    wrong=deepcopy(raw);wrong['facts'][0]['unit']='kg CO2e'
    check('invented_unit_must_reject',wrong,packets,False)
    wrong=deepcopy(raw);wrong['expression']['args'].reverse()
    check('reversed_roles_must_reject',wrong,packets,False)
    check('absent_table_must_reject',raw,[p for p in packets if p.id!=packet.id],False)
    (OUT/'REPAIRED_TABLE_PROOF_COUNTERFACTUALS.json').write_text(json.dumps(observations,indent=2),encoding='utf-8')
    print(json.dumps([{k:v for k,v in r.items() if k!='bindings'} for r in observations],indent=2))


if __name__=='__main__':main()
