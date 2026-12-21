"""Default-off, fail-closed experimental ordering of directly attested atomic units.

This is not wired into CP. The caller must supply emission-site structural
attestations; source tags and post-hoc text similarity are never proof.
"""
from __future__ import annotations
import copy,hashlib,math,re
from typing import Any,Callable,Mapping
from wattbot.common import digest
from wattbot.evidence.post_packer.prioritization import _salience_score
from repro.post_oracle.evidence_prioritization_segmented import _segments

_TAG=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]')

def order_constrained(request:Mapping[str,Any], *, question:str, answer_unit:str,
                      mode:str='off', emission_receipt:Mapping[str,Any]|None=None,
                      jina_scorer:Callable[[str,list[str]],list[float]]|None=None):
    """Stable pointwise ordering in contiguous certified regions only.

    Attestation is accepted only from a trusted emission-site producer under
    the documented receipt contract. The frozen observer currently does not
    issue these attestations, so saved-wire-only requests remain protected.
    """
    if mode not in ('off','salience','jina'):raise ValueError('unknown mode')
    out=copy.deepcopy(dict(request));report={'mode':mode,'changed':False,'total_occurrences':0,'movable':0,'protected':0,'scored':0,'regions_moved':0,'reason_counts':{},'occurrences':[]}
    if mode=='off':return out,report
    s=out['messages'][1]['content'];a,b,c=_segments(s);ranges=[(a,b,'main_context'),(b,c,'post_instruction_pre_answer')];items=[]
    for left,right,seg in ranges:
        m=list(_TAG.finditer(s[left:right]))
        for i,x in enumerate(m):
            start=left+x.start();end=left+(m[i+1].start() if i+1<len(m) else right-left);txt=s[start:end]
            items.append({'index':len(items),'start':start,'end':end,'segment':seg,'ref_id':x.group(1),'sha256':hashlib.sha256(txt.encode()).hexdigest(),'text':txt})
    if len(items)!=s.count('[ref_id='):raise ValueError('unrecognized source tag')
    # Individual proof records represent complete atomic groups. They are
    # scoped to this exact request and exact occurrence; unknown => protected.
    trusted=emission_receipt if isinstance(emission_receipt,Mapping) else {};valid_receipt=(trusted.get('schema')=='cp-direct-emission-atomic-v1' and trusted.get('request_sha256')==digest(request) and trusted.get('producer_authenticated') is True)
    proofs=trusted.get('units') if valid_receipt else [];proofs=proofs if isinstance(proofs,list) else []
    by={};duplicates=set()
    for p in proofs:
        if not isinstance(p,Mapping) or not isinstance(p.get('occurrence'),int):continue
        k=p['occurrence']
        if k in by:duplicates.add(k)
        by[k]=p
    report['total_occurrences']=len(items);eligible=[]
    for it in items:
        p=by.get(it['index'],{});reason=None
        if not valid_receipt:reason='missing_trusted_emission_receipt'
        elif it['index'] in duplicates:reason='duplicate_attestation'
        elif not p:reason='missing_occurrence_attestation'
        elif p.get('block_sha256')!=it['sha256'] or p.get('segment')!=it['segment'] or p.get('ref_id')!=it['ref_id']:reason='attestation_identity_mismatch'
        elif p.get('atomic_group_complete') is not True or p.get('dependency_closure_complete') is not True or p.get('no_external_dependencies') is not True:reason='unresolved_atomicity_or_dependencies'
        elif not isinstance(p.get('source_node_ids'),list) or not p['source_node_ids'] or any(not isinstance(n,str) or not n for n in p['source_node_ids']) or not re.fullmatch(r'[0-9a-f]{64}',str(p.get('source_sha256') or '')):reason='missing_authenticated_source_identity'
        elif not isinstance(p.get('dependency_node_ids'),list) or any(not isinstance(n,str) or not n for n in p['dependency_node_ids']):reason='invalid_dependency_metadata'
        else:
            # Complex table/visual structures need explicit producer certification.
            if re.search(r'Pinned-PDF table grid|source_type=raster_figure|V1 Comparative Visual|Selective recovery',it['text']) and p.get('complex_structure_complete') is not True:reason='protected_complex_structure'
        it['eligible']=reason is None;it['reason']=reason
        it['group_id']=p.get('atomic_group_id', f"occurrence:{it['index']}")
        it['members_declared']=p.get('group_member_occurrences', [it['index']])
    # A producer-attested atomic group may cover multiple contiguous occurrences.
    # Any unknown member, external dependency or inconsistent declaration protects it.
    grouped={}
    for x in items: grouped.setdefault(str(x['group_id']),[]).append(x)
    for group in grouped.values():
        ids=[x['index'] for x in group];declared=group[0]['members_declared'];problem=None
        if not isinstance(declared,list) or declared!=ids or any(x['members_declared']!=ids for x in group):problem='incomplete_or_inconsistent_atomic_group'
        elif any(not x['eligible'] for x in group):problem='atomic_group_contains_protected_member'
        elif any(group[i]['end']!=group[i+1]['start'] or group[i]['segment']!=group[i+1]['segment'] for i in range(len(group)-1)):problem='noncontiguous_atomic_group'
        else:
            nodes=set().union(*(set(by[x['index']]['source_node_ids']) for x in group))
            dependencies=set().union(*(set(by[x['index']]['dependency_node_ids']) for x in group))
            if not dependencies.issubset(nodes):problem='dependency_outside_atomic_unit'
        if problem:
            for x in group:
                if x['eligible']:x['eligible']=False;x['reason']=problem
    report['reason_counts']={}
    for x in items:
        if x['reason']:report['reason_counts'][x['reason']]=report['reason_counts'].get(x['reason'],0)+1
    report['movable']=sum(x['eligible'] for x in items);report['protected']=len(items)-report['movable']
    # Collapse complete groups before scoring; internal order and bytes are atomic.
    units=[];i=0
    while i<len(items):
        x=items[i]
        if not x['eligible']:
            units.append({'eligible':False,'start':x['start'],'end':x['end'],'segment':x['segment']});i+=1;continue
        members=grouped[str(x['group_id'])];units.append({'eligible':True,'start':members[0]['start'],'end':members[-1]['end'],'segment':x['segment'],'index':x['index'],'text':''.join(z['text'] for z in members),'member_indices':[z['index'] for z in members]});i+=len(members)
    regions=[];cur=[]
    for x in units:
        if x['eligible'] and (not cur or (cur[-1]['end']==x['start'] and cur[-1]['segment']==x['segment'])):cur.append(x)
        else:
            if len(cur)>1:regions.append(cur)
            cur=[x] if x['eligible'] else []
    if len(cur)>1:regions.append(cur)
    replacements=[]
    for region in regions:
        try:
            if mode=='salience':scores=[_salience_score(x['text'],question,answer_unit) for x in region]
            else:
                if jina_scorer is None:raise ValueError('jina unavailable')
                scores=list(jina_scorer(question,[x['text'] for x in region]))
            if len(scores)!=len(region) or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in scores):raise ValueError('invalid score')
        except Exception:
            report['reason_counts']['region_scoring_unavailable_or_invalid']=report['reason_counts'].get('region_scoring_unavailable_or_invalid',0)+len(region);continue
        report['scored']+=sum(len(x['member_indices']) for x in region)
        sorted_ix=sorted(range(len(region)),key=lambda i:(-scores[i],region[i]['index']));reordered=[region[i] for i in sorted_ix];original=[x['index'] for x in region];ordered=[x['index'] for x in reordered]
        if original!=ordered:report['regions_moved']+=1
        replacements.append((region[0]['start'],region[-1]['end'],''.join(x['text'] for x in reordered)))
        for unit,score in zip(region,scores):
            for idx in unit['member_indices']:items[idx]['score']=float(score)
    for start,end,text in reversed(replacements):s=s[:start]+text+s[end:]
    out['messages'][1]['content']=s;report['changed']=s!=request['messages'][1]['content']
    report['occurrences']=[{k:v for k,v in x.items() if k!='text'} for x in items]
    return out,report

def jina_text_matching_scores(model:Any, question:str, texts:list[str])->list[float]:
    """Use the existing Jina v3 text-matching adapter, with no silent truncation."""
    import numpy as np
    core=getattr(model,'_model',model);backend=getattr(core,'roberta',core);tokenizer=getattr(backend,'tokenizer',None)
    limit=getattr(core,'max_seq_length',None) or (getattr(tokenizer,'init_kwargs',{}) or {}).get('model_max_length')
    if tokenizer is None or not isinstance(limit,int) or limit<=0:raise ValueError('verified tokenizer limit unavailable')
    prefix=(getattr(core,'_task_instructions',{}) or {}).get('text-matching','')
    for value in [question,*texts]:
        if len(tokenizer.encode(prefix+value,add_special_tokens=True,truncation=False))>limit:raise ValueError('input exceeds Jina limit; no truncation')
    vectors=np.asarray(core.encode([question,*texts],task='text-matching',show_progress_bar=False,convert_to_numpy=True),dtype=float)
    if vectors.ndim!=2 or vectors.shape[0]!=len(texts)+1 or not np.isfinite(vectors).all():raise ValueError('invalid Jina vectors')
    norms=np.linalg.norm(vectors,axis=1)
    if np.any(norms<=0):raise ValueError('invalid Jina vector norms')
    vectors=vectors/norms[:,None]
    return [float(v) for v in vectors[1:]@vectors[0]]
