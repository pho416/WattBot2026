"""Isolated answer-locked citation verifier; transport supplied by caller."""
import copy,json
from wattbot.grounding.citation_lock import build_packet, apply_citation_proposal
from wattbot.grounding.citation_packet import build_compact_verifier_packet, CITATION_VERIFIER_SYSTEM, parse_citation_proposal, make_parsed_verifier

def run_layer2_citation_lock(request,raw_response,question,unit,*,metadata_index,transport,parse_native_answer,validate_and_ground_citations):
    def error(ex):
        return raw_response,{'changed':False,'status':'error','reason':type(ex).__name__+': '+str(ex),'operations':[],'rejected_operations':[]}
    try:
        packet=build_packet(request,raw_response,question,unit,parse_native_answer=parse_native_answer)
        compact=build_compact_verifier_packet(packet,max_uncited_occurrences=16)
        body=copy.deepcopy(request);body.update(model='deepseek/deepseek-v4.1-flash-1017',temperature=0,reasoning={'effort':'medium'},max_tokens=4096,provider={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':0.036,'completion':0.5,'request':0}})
        body['messages']=[{'role':'system','content':CITATION_VERIFIER_SYSTEM},{'role':'user','content':json.dumps(compact,ensure_ascii=False)}]
    except (ValueError, TypeError, KeyError) as ex:
        return error(ex)
    response=transport(body)
    try:
        choices=response.get('choices',[])
        if len(choices)!=1 or choices[0].get('finish_reason')!='stop':raise ValueError('invalid or non-stop response')
        raw=choices[0].get('message',{}).get('content','');proposal,verdicts=parse_citation_proposal(raw)
        output,receipt=apply_citation_proposal(request,raw_response,question,unit,proposal,verifier=make_parsed_verifier(verdicts),metadata_index=metadata_index,parse_native_answer=parse_native_answer,validate_and_ground_citations=validate_and_ground_citations)
        before,after=json.loads(raw_response),json.loads(output)
        if any(before.get(k)!=after.get(k) for k in ('answer_value','answer','explanation')):
            raise ValueError('answer invariance violation')
        return output,receipt
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as ex:
        return error(ex)
