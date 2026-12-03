"""Small offline adapter for frozen constructor output; no inference or source verification."""
import json,re
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT
from repro.m1_scn.auto_p3_remediation import PROVIDER

def adapt_constructor(result,question,paths,private_alias,original_options,source_ids):
    """Validate partition and map each neutral option to the unchanged candidate gate."""
    if not isinstance(result,dict) or not isinstance(result.get('options'),list) or not isinstance(result.get('disagreements'),list):raise ValueError('malformed constructor JSON')
    for d in result['disagreements']:
        if not isinstance(d,dict) or not isinstance(d.get('question_phrases'),list) or any(not isinstance(s,str) or not s or s not in question for s in d['question_phrases']):raise ValueError('invalid question phrase')
    ids={p['path_id'] for p in paths};alias={a['neutral_candidate_id']:a['private_original_candidate_id'] for a in private_alias};original={o['mapping']['candidate_id']:o for o in original_options};seen=[];out=[];labels=set()
    if set(alias)!=ids or not result['options']:raise ValueError('candidate inventory mismatch')
    for option in result['options']:
        if not isinstance(option,dict):raise ValueError('invalid option')
        label=option.get('option_id');members=option.get('candidate_ids');refs=option.get('supporting_refs');description=option.get('description')
        if not isinstance(label,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',label) or label in labels:raise ValueError('invalid option ID')
        if not isinstance(description,str) or not description.strip() or not isinstance(members,list) or not members or any(not isinstance(i,str) or i not in ids for i in members):raise ValueError('invalid candidate partition')
        if not isinstance(refs,list) or any(not isinstance(x,str) or x not in source_ids for x in refs):raise ValueError('invalid source reference')
        labels.add(label);seen.extend(members);os=[original[alias[x]] for x in members];maps=[x['mapping'] for x in os]
        if any(x['candidate_id']=='E5' for x in maps):
            mapping=next(x for x in maps if x['candidate_id']=='E5').copy();mapping['replacement_eligible']=False
        else:
            unique={(json.dumps(x['answer_value'],sort_keys=True),json.dumps(x['refs'],sort_keys=True)) for x in maps}
            mapping=min(maps,key=lambda x:str(x['candidate_id'])).copy();mapping['replacement_eligible']=len(unique)==1 and all(x.get('replacement_eligible') for x in maps)
        out.append({'option_id':label,'operands':[op for x in os for op in x['operands']],'arithmetic_state':'contradicted' if any(x.get('arithmetic_state')=='contradicted' for x in os) else 'unknown','unit_compatibility':'contradicted' if any(x.get('unit_compatibility')=='contradicted' for x in os) else 'unknown','explicit_contradiction':any(x.get('explicit_contradiction') for x in os),'mapping':mapping,'description':description,'candidate_ids':members,'supporting_refs':refs})
    if len(seen)!=len(ids) or set(seen)!=ids:raise ValueError('each candidate must occur exactly once')
    return out

def assemble_resolver(question,unit,cp_user,constructor_result,options,paths,model,ordering):
    """Keep the frozen resolver system and complete CP message, adding constructed options."""
    if ordering not in ('forward','reverse'):raise ValueError('invalid ordering')
    order=options if ordering=='forward' else list(reversed(options));byid={p['path_id']:p for p in paths}
    shown=[{'option_id':o['option_id'],'description':o['description'],'supporting_refs':o['supporting_refs'],'paths':[byid[i] for i in o['candidate_ids']]} for o in order]
    msg='Question: '+question+'\nAnswer_unit: '+str(unit)+'\n\nCompeting methodological paths (do not calculate a final answer):\n'+json.dumps(shown,ensure_ascii=False,indent=2)+'\n\n'+cp_user+'\n\nResolution JSON:'
    body={'model':model,'messages':[{'role':'system','content':PHASE_D_SYSTEM_PROMPT},{'role':'user','content':msg}],'temperature':0.0,'max_tokens':16384,'reasoning':{'effort':'medium'},'provider':PROVIDER}
    if len(json.dumps(body,ensure_ascii=False).encode())>256000:raise ValueError('wire guard; preserve E5')
    return body
