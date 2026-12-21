"""Answer stage: five M1 samples with the scope prompt, tolerance-aware vote, optional verifiers, Layer 2 citation lock.

No provider or profile setup: the caller injects ``dispatch`` (which enforces the budget) and the parsing/grounding functions.
"""
import re
from wattbot.generation.scope_prompt import make_scope_v2_request, make_answer_term_request
from wattbot.grounding.tolerance_vote import select_e5_vote, should_run_layer2_citation_lock
from wattbot.grounding.answer_locked_citation import run_layer2_citation_lock


def run_cp_answer_stage(request, question, unit, *, metadata_index,
                        dispatch, parse_native_answer, validate_and_ground_citations,
                        serialize, verifier=None, answer_term=False, slot_verifier=None):
    """Sequentially select intact responses; optionally run the citation lock once.

    ``dispatch`` must enforce the caller's actual budget. This function is not
    an official entrypoint and does not provide retrieval or visual stages.
    ``verifier`` (default None = disabled): callable(effective_request, selected_raw) -> (raw, receipt) applied after
    E5 selection and before Layer 2; Layer 2 then runs on the (possibly corrected) response.
    """
    effective=make_scope_v2_request(request,enabled=True)
    if answer_term:      # opt-in challenger, default off: non-numeric non-Boolean questions only
        effective=make_answer_term_request(effective,question,unit,enabled=True)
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
        decision=select_e5_vote(samples)
        selected=decision['selected_index']
        if selected is not None:
            break
    chosen=samples[selected]
    final_raw=chosen['raw']; layer2=None; vreceipt=None
    l2_parsed,l2_grounding=chosen['parsed'],chosen['grounding']
    if verifier is not None:
        final_raw,vreceipt=verifier(effective,final_raw)
        if final_raw!=chosen['raw']:
            l2_parsed,l2_grounding=validate_and_ground_citations(parse_native_answer(final_raw,question,unit,deterministic_v2=True),visible_refs=visible,metadata_index=metadata_index)
    if should_run_layer2_citation_lock(l2_parsed,l2_grounding):
        final_raw,layer2=run_layer2_citation_lock(effective,final_raw,question,unit,
            metadata_index=metadata_index,transport=dispatch,parse_native_answer=parse_native_answer,
            validate_and_ground_citations=validate_and_ground_citations)
    sreceipt=None
    if slot_verifier is not None:      # opt-in answer-slot boundary check (after Layer 2: citations are already final)
        final_raw,sreceipt=slot_verifier(effective,final_raw)
    final_parsed=parse_native_answer(final_raw,question,unit,deterministic_v2=True)
    final_grounded,final_receipt=validate_and_ground_citations(final_parsed,visible_refs=visible,metadata_index=metadata_index)
    return {'output':serialize(final_grounded), 'samples':samples,'selected_index':selected,
            'selection':decision,'layer2':layer2,'final_grounding':final_receipt,'verifier':vreceipt,'slot_verifier':sreceipt}
