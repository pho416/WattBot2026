"""Injected Frozen CP answer-stage orchestration; no provider or profile setup."""
import re
from wattbot.cp_scope_v2 import make_scope_v2_request
from wattbot.cp_vote import select_exact_adaptive_e5
from wattbot.cp_tolerance import select_e5_vote, should_run_layer2_citation_lock
from wattbot.cp_layer2 import run_layer2_citation_lock


def run_cp_answer_stage(request, question, unit, *, candidate_v2, metadata_index,
                        dispatch, parse_native_answer, validate_and_ground_citations,
                        serialize):
    """Sequentially select intact responses; optionally run the citation lock once.

    ``dispatch`` must enforce the caller's actual budget. This function is not
    an official entrypoint and does not provide retrieval or visual stages.
    """
    effective=make_scope_v2_request(request,enabled=candidate_v2)
    visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',effective['messages'][1]['content']))
    samples=[]
    for _ in range(5):
        response=dispatch(effective)
        choices=response.get('choices') or []
        if len(choices)!=1 or choices[0].get('finish_reason')!='stop':
            raise ValueError('M1 response missing or non-stop')
        raw=choices[0].get('message',{}).get('content')
        if not isinstance(raw,str) or not raw:
            raise ValueError('M1 response empty')
        parsed=parse_native_answer(raw,question,unit,deterministic_v2=True)
        grounded,receipt=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=metadata_index)
        samples.append({'raw':raw,'parsed':grounded,'grounding':receipt})
        if candidate_v2:
            decision=select_e5_vote(samples)
            selected=decision['selected_index']
        else:
            decision=select_exact_adaptive_e5(samples)
            selected=decision['selected_index']
        if selected is not None:
            break
    chosen=samples[selected]
    final_raw=chosen['raw']; layer2=None
    if candidate_v2 and should_run_layer2_citation_lock(chosen['parsed'],chosen['grounding']):
        final_raw,layer2=run_layer2_citation_lock(effective,final_raw,question,unit,
            metadata_index=metadata_index,transport=dispatch,parse_native_answer=parse_native_answer,
            validate_and_ground_citations=validate_and_ground_citations)
    final_parsed=parse_native_answer(final_raw,question,unit,deterministic_v2=True)
    final_grounded,final_receipt=validate_and_ground_citations(final_parsed,visible_refs=visible,metadata_index=metadata_index)
    return {'output':serialize(final_grounded), 'samples':samples,'selected_index':selected,
            'selection':decision,'layer2':layer2,'final_grounding':final_receipt}
