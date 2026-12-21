"""Default-off Level 1 experimental, segment-local evidence ordering.

Pointwise scores are independent of movement eligibility. Not wired into CP;
source-tag boundaries do not prove semantic independence or source support.
"""
from __future__ import annotations
import copy,hashlib,math,re
from typing import Any,Mapping
from repro.post_oracle.evidence_prioritization_segmented import _segments,_TAG
from wattbot.evidence.post_packer.prioritization import _salience_score

_COMPLEX=re.compile(r'(?i)(?:\[/ref_id=|(?:\b(?:table|figure|visual|raster|chart|diagram|plot|row|column|cell|stitch(?:ed|ing)?|child.descent|selective recovery)\b|\bfig\.)|\|\s*[^\n]*\||<[^>\n]+>)')

def inventory(request:Mapping[str,Any])->list[dict[str,Any]]:
 s=request['messages'][1]['content'];a,b,c=_segments(s);out=[]
 for left,right,segment in ((a,b,'main_context'),(b,c,'post_instruction_pre_answer')):
  z=s[left:right];matches=list(_TAG.finditer(z))
  for i,m in enumerate(matches):
   start=left+m.start();end=left+(matches[i+1].start() if i+1<len(matches) else len(z));text=s[start:end];tag=m.group(0)
   numeric_rows=sum(len(re.findall(r'(?<![\w.])[-+]?\d+(?:[.,]\d+)?', line))>=3 for line in text.splitlines())
   reason='complex_or_attributed_structure' if ';' in tag or _COMPLEX.search(text) or '\t' in text or numeric_rows>=2 else None
   if not text[len(tag):].strip():reason='empty_text'
   out.append({'index':len(out),'segment':segment,'ref_id':m.group(1),'start':start,'end':end,'sha256':hashlib.sha256(text.encode()).hexdigest(),'text':text,'protected_reason':reason})
 if len(out)!=s.count('[ref_id='):raise ValueError('unrecognized or out-of-segment source tag')
 # Keep immediate neighbors of marked structures fixed as a conservative buffer.
 for i,item in enumerate(out):
  if item['protected_reason'] not in ('complex_or_attributed_structure',):continue
  for j in (i-1,i+1):
   if 0<=j<len(out) and out[j]['segment']==item['segment'] and out[j]['protected_reason'] is None:out[j]['protected_reason']='neighbor_of_protected_structure'
 return out

def atomic_group_scoring_text(items: list[dict[str,Any]]) -> str:
    """Exact concatenation for an already-authenticated contiguous atomic group.

    This function does not infer grouping from sources or text; caller must
    supply an existing authenticated group in original emission order.
    """
    if not items or any(items[i]['segment'] != items[i+1]['segment'] or items[i]['end'] != items[i+1]['start'] for i in range(len(items)-1)):
        raise ValueError('atomic group is empty, noncontiguous, or crosses segments')
    return ''.join(x['text'] for x in items)

def salience_scores(question:str,answer_unit:str,items:list[dict])->dict[int,float]:
 out={}
 for x in items:
  try:
   value=float(_salience_score(x['text'],question,answer_unit))
   if math.isfinite(value):out[x['index']]=value
  except (TypeError,ValueError,OverflowError):pass
 return out

def apply_order(request:Mapping[str,Any], *, scores:Mapping[int,float]|None=None,enabled:bool=False)->tuple[dict,dict]:
 out=copy.deepcopy(dict(request));rep={'changed':False,'scorable':0,'eligible':0,'reordered_occurrences':0,'protected':0,'regions_reordered':0,'regions_unscored':0,'movements':[]}
 if not enabled:return out,rep
 s=out['messages'][1]['content'];items=inventory(request);scores=scores or {};rep['eligible']=sum(x['protected_reason'] is None for x in items);rep['protected']=len(items)-rep['eligible'];rep['scorable']=sum(i in scores and isinstance(scores[i],(float,int)) and not isinstance(scores[i],bool) and math.isfinite(scores[i]) for i in range(len(items)))
 groups=[];cur=[]
 for x in items:
  if x['protected_reason'] is None and (not cur or (cur[-1]['segment']==x['segment'] and cur[-1]['end']==x['start'])):cur.append(x)
  else:
   if len(cur)>1:groups.append(cur)
   cur=[x] if x['protected_reason'] is None else []
 if len(cur)>1:groups.append(cur)
 replacements=[];new_index={x['index']:x['index'] for x in items}
 for g in groups:
  if any(x['index'] not in scores or isinstance(scores[x['index']],bool) or not isinstance(scores[x['index']],(int,float)) or not math.isfinite(scores[x['index']]) for x in g):rep['regions_unscored']+=1;continue
  sorted_g=sorted(g,key=lambda x:(-scores[x['index']],x['index']))
  if [x['index'] for x in g]!=[x['index'] for x in sorted_g]:
   rep['regions_reordered']+=1
   for dest,src in zip(g,sorted_g):new_index[src['index']]=dest['index']
  replacements.append((g[0]['start'],g[-1]['end'],''.join(x['text'] for x in sorted_g)))
 for start,end,text in reversed(replacements):s=s[:start]+text+s[end:]
 out['messages'][1]['content']=s;rep['changed']=s!=request['messages'][1]['content'];rep['reordered_occurrences']=sum(k!=v for k,v in new_index.items());rep['movements']=[{'from':x['index'],'to':new_index[x['index']],'segment':x['segment'],'ref_id':x['ref_id'],'sha256':x['sha256'],'reason':x['protected_reason']} for x in items]
 return out,rep
