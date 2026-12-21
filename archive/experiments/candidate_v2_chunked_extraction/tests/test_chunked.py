import copy,gzip,json,sys
from pathlib import Path
R=Path(__file__).resolve().parents[4];sys.path.insert(0,str(R))
from experiments.candidate_v2_chunked_extraction.core import chunk,validate_map,assemble,make_map_request
from wattbot.generation.native_answer import parse_native_answer
from experiments.m1_scope_and_citation_v1.citation_lock import build_packet

D=R/'outputs/research/cp_full60_stability_prep_20261128';qs={r['question_id'] for r in json.load(open(D/'STABILITY_59_F1_RESULTS.json'))['questions']};requests={r['question_id']:r['request'] for r in map(json.loads,gzip.open(D/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in qs}
def test_full_59_lossless_and_source_isolation():
 assert len(requests)==59
 for q,req in requests.items():
  p=chunk(req);assert p['status'] in ('READY_OFFLINE','BYPASS_ORIGINAL_CP'),(q,p)
  if p['status']=='READY_OFFLINE':
   got=[b for c in p['chunks'] for b in c['blocks']];assert len(got)==len(p['blocks']) and {b['block_id'] for b in got}=={b['block_id'] for b in p['blocks']}
   assert all(len(c['block_ids'])==len(set(c['block_ids'])) for c in p['chunks'])
   for source in {b['source_id'] for b in p['blocks']}:
    for region in ('main','supplemental'):
     group=[b for b in p['blocks'] if b['source_id']==source and b['region']==region]
     if any(b['table_marked'] for b in group):assert sum(any(b['block_id'] in c['block_ids'] for b in group) for c in p['chunks'])==1
 assert chunk(requests['q150'])['status']=='READY_OFFLINE'

def test_validation_and_safe_fallback():
 req=requests['q025'];plan=chunk(req);ch=plan['chunks'][0];b=ch['blocks'][0];excerpt=b['text'][-20:].strip(); assert excerpt
 card={'block_ids':[b['block_id']],'source_id':b['source_id'],'value_or_claim':excerpt,'target_entity':'unstated','metric_and_role':'unstated','qualifiers_and_boundaries':'unstated','timeframe':'unstated','verbatim_excerpt':excerpt}
 ok=validate_map(json.dumps([card]),ch);assert ok['map_status']=='OK'
 bad=copy.deepcopy(card);bad['block_ids']=['invented'];assert validate_map(json.dumps([bad]),ch)['map_status']=='PARSE_ERROR'
 bad=copy.deepcopy(card);bad['source_id']='invented';assert validate_map(json.dumps([bad]),ch)['map_status']=='PARSE_ERROR'
 bad=copy.deepcopy(card);bad['verbatim_excerpt']='invented';assert validate_map(json.dumps([bad]),ch)['map_status']=='PARSE_ERROR'
 empty=[{'map_status':'OK','cards':[]} for _ in plan['chunks']];assert assemble(req,plan,empty)['request'] is req
 badresults=copy.deepcopy(empty);badresults[0]={'map_status':'PARSE_ERROR','cards':[]};assert assemble(req,plan,badresults)['request'] is req
 maps=copy.deepcopy(empty);maps[0]={'map_status':'OK','cards':[card,card]};result=assemble(req,plan,maps);assert result['status']=='READY_FOR_REDUCE',result;assert len(result['cards'])==1;assert b['text'] in result['request']['messages'][1]['content'];assert result['request']['messages'][1]['content'].endswith(req['messages'][1]['content'][plan['source_context']['segments'][1]:])
 assert make_map_request(req,ch)['model']==req['model']
 raw=json.dumps({'explanation':'A valid explanation.','answer':'A value.','answer_value':'1','ref_id':[b['source_id']]});question=req['messages'][1]['content'].split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(req['messages'][1]['content'].split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit'];assert parse_native_answer(raw,question,unit,deterministic_v2=True)['answer_value']=='1';assert build_packet(result['request'],raw,question,unit)['occurrences']

def test_multimodal_unknown_ownership_fail_closed():
 req=copy.deepcopy(requests['q025']);req['messages'][1]['content']=[{'type':'text','text':'x'},{'type':'image_url','image_url':{'url':'data:image/png;base64,AA=='}}];p=chunk(req);assert p['status']=='FALLBACK_ORIGINAL_CP' and p['request'] is req

def test_recognized_table_group_retained_in_reduce():
 req=requests['q052'];plan=chunk(req)
 ch=next(c for c in plan['chunks'] if c['region']=='main' and len(c['blocks'])>1 and any(b['table_marked'] for b in c['blocks']))
 b=ch['blocks'][0];excerpt=b['text'][-20:].strip()
 card={'block_ids':[b['block_id']],'source_id':b['source_id'],'value_or_claim':excerpt,'target_entity':'unstated','metric_and_role':'unstated','qualifiers_and_boundaries':'unstated','timeframe':'unstated','verbatim_excerpt':excerpt}
 maps=[{'map_status':'OK','cards':[]} for _ in plan['chunks']];maps[plan['chunks'].index(ch)]['cards']=[card]
 result=assemble(req,plan,maps);assert result['status']=='READY_FOR_REDUCE',result
 assert b['block_id'] in result['included_block_ids']


def test_failed_chunk_retained():
 req=requests['q025'];plan=chunk(req);ch=plan['chunks'][0];b=ch['blocks'][0];excerpt=b['text'][-20:].strip()
 card={'block_ids':[b['block_id']],'source_id':b['source_id'],'value_or_claim':excerpt,'target_entity':'unstated','metric_and_role':'unstated','qualifiers_and_boundaries':'unstated','timeframe':'unstated','verbatim_excerpt':excerpt}
 maps=[{'map_status':'OK','cards':[]} for _ in plan['chunks']];maps[0]['cards']=[card];maps[1]={'map_status':'PARSE_ERROR','cards':[]}
 result=assemble(req,plan,maps);assert result['status']=='READY_FOR_REDUCE',result
 assert set(plan['chunks'][1]['block_ids']) <= set(result['included_block_ids'])
 assert result['failed_chunk_ids']==[plan['chunks'][1]['chunk_id']]


def test_prose_selection_does_not_expand_unrelated_table():
 from experiments.candidate_v2_chunked_extraction.core import TABLE_NEIGHBOR
 for req in requests.values():
  plan=chunk(req)
  if plan['status']!='READY_OFFLINE':continue
  blocks=plan['blocks']
  for idx,b in enumerate(blocks):
   if b['region']!='main' or b['table_marked']:continue
   identity=(b['region'],b['source_id'])
   if any(0<=j<len(blocks) and blocks[j]['table_marked'] and (blocks[j]['region'],blocks[j]['source_id'])==identity for j in (idx-1,idx+1)):continue
   distant=[x for x in blocks if x['table_marked'] and (x['region'],x['source_id'])==identity]
   if not distant:continue
   ch=next(c for c in plan['chunks'] if b['block_id'] in c['block_ids']);excerpt=b['text'][-20:].strip()
   card={'block_ids':[b['block_id']],'source_id':b['source_id'],'value_or_claim':excerpt,'target_entity':'unstated','metric_and_role':'unstated','qualifiers_and_boundaries':'unstated','timeframe':'unstated','verbatim_excerpt':excerpt}
   maps=[{'map_status':'OK','cards':[]} for _ in plan['chunks']];maps[plan['chunks'].index(ch)]['cards']=[card]
   result=assemble(req,plan,maps);assert result['status']=='READY_FOR_REDUCE',result
   assert not any(x['block_id'] in result['included_block_ids'] for x in distant)
   return
 assert False, 'no suitable test occurrence'

def test_partial_semantic_extraction_augmentation_preserves_original():
 from experiments.candidate_v2_chunked_extraction.core import assemble_augmented
 req=requests['q029'];plan=chunk(req);ch=plan['chunks'][0];b=ch['blocks'][0];excerpt=b['text'][-20:].strip()
 card={'block_ids':[b['block_id']],'source_id':b['source_id'],'value_or_claim':excerpt,'target_entity':'unstated','metric_and_role':'unstated','qualifiers_and_boundaries':'unstated','timeframe':'unstated','verbatim_excerpt':excerpt}
 maps=[{'map_status':'OK','cards':[]} for _ in plan['chunks']];maps[0]['cards']=[card]
 f=assemble(req,plan,maps);a=assemble_augmented(req,plan,maps)
 assert f['status']=='READY_FOR_REDUCE' and a['status']=='READY_FOR_REDUCE_AUGMENTED'
 omitted=next(x for x in plan['blocks'] if x['region']=='main' and x['block_id'] not in f['included_block_ids'])
 assert omitted['text'] not in f['request']['messages'][1]['content'] and omitted['text'] in a['request']['messages'][1]['content']
 maps[1]={'map_status':'PARSE_ERROR','cards':[]};partial=assemble(req,plan,maps)
 assert partial['status']=='READY_FOR_REDUCE' and omitted['block_id'] not in partial['included_block_ids'] or partial['status']=='READY_FOR_REDUCE' and omitted['block_id'] in plan['chunks'][1]['block_ids']
 assert assemble_augmented(req,plan,maps,max_wire_bytes=1)['request'] is req
