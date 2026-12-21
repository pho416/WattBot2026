"""Experimental, opt-in segment-preserving version of held S ordering.

Reuses existing salience and top-k rule. Not wired into frozen CP or any runner.
"""
from __future__ import annotations
import copy,re
from typing import Any,Mapping
from wattbot.evidence.post_packer.prioritization import _salience_score
_TAG=re.compile(r'\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\]')

def _segments(message:str):
    cue='JSON Answer:'; marker='\n\nReturn STRICT JSON'; context='\n\nContext:'
    if message.count(cue)!=1 or message.count(marker)!=1 or message.count(context)!=1:
        raise ValueError('ambiguous prompt boundary')
    a=message.index(context)+len(context);b=message.index(marker);c=message.index(cue)
    if not a<b<c or message[c+len(cue):].strip():raise ValueError('unexpected context, instructions or answer cue')
    return a,b,c

def reorder_segmented(request:Mapping[str,Any],*,question:str,answer_unit:str,top_k_reorder:int=4)->tuple[dict,dict]:
    if top_k_reorder<0:raise ValueError('negative top_k')
    out=copy.deepcopy(dict(request));msg=out['messages'][1]['content'];a,b,c=_segments(msg)
    ranges=[(a,b),(b,c)];allblocks=[];segments=[]
    for start,end in ranges:
        region=msg[start:end];matches=list(_TAG.finditer(region));blocks=[]
        prefix=region[:matches[0].start()] if matches else region
        for i,m in enumerate(matches):
            block=region[m.start():matches[i+1].start() if i+1<len(matches) else len(region)]
            z={'text':block,'global_index':len(allblocks),'segment':len(segments)};allblocks.append(z);blocks.append(z)
        segments.append((prefix,blocks))
    # Fail closed if source tags occur elsewhere in the serialized user message.
    if len(_TAG.findall(msg))!=len(allblocks) or msg.count('[ref_id=')!=len(allblocks):raise ValueError('unrecognized source tag or source tag outside evidence region')
    scored=[(_salience_score(x['text'],question,answer_unit),x['global_index']) for x in allblocks]
    selected={idx for _,idx in sorted(scored,key=lambda x:(-x[0],x[1]))[:top_k_reorder]}
    scores={idx:score for score,idx in scored}; rebuilt=[]
    for prefix,blocks in segments:
        promoted=sorted((x for x in blocks if x['global_index'] in selected),key=lambda x:(-scores[x['global_index']],x['global_index']))
        rest=[x for x in blocks if x['global_index'] not in selected]
        rebuilt.append(prefix+''.join(x['text'] for x in promoted+rest))
    out['messages'][1]['content']=msg[:a]+rebuilt[0]+rebuilt[1]+msg[c:]
    return out,{'experimental':True,'top_k_reorder':top_k_reorder,'block_count':len(allblocks),'promoted_indices':sorted(selected),'segment_counts':[len(x[1]) for x in segments],'changed':out['messages'][1]['content']!=msg,'score_model':'existing held S salience unchanged'}
