import copy,json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from experiments.candidate_v2_chunked_extraction.core import validate_map,chunk,assemble

BLOCK={'block_id':'a'*64,'source_id':'source','text':'[ref_id=source] The energy was 1,000.00 units for the measured system.'}
CHUNK={'blocks':[BLOCK]}
CARD={'block_ids':[BLOCK['block_id']],'source_id':'source','value_or_claim':'1000 units','verbatim_excerpt':'The energy was 1,000.00 units','target_entity':'paraphrased system','metric_and_role':'energy','qualifiers_and_boundaries':None,'timeframe':None}

def test_card_isolation():
 bad=copy.deepcopy(CARD);bad['block_ids']=['unknown'];r=validate_map(json.dumps([bad,CARD]),CHUNK)
 assert r['map_status']=='OK' and len(r['cards'])==1 and r['dropped']==[{'index':0,'reason':'unknown block_id'}]

def test_fenced_numeric_and_null():
 c=copy.deepcopy(CARD);c['value_or_claim']=1000;c['target_entity']=None;c['metric_and_role']=4
 r=validate_map('```json\n'+json.dumps([c])+'\n```',CHUNK)
 assert r['map_status']=='OK' and r['cards'][0]['value_or_claim']=='1000' and r['cards'][0]['target_entity']=='unstated' and r['cards'][0]['metric_and_role']=='4'

def test_hallucinated_number_rejected():
 c=copy.deepcopy(CARD);c['value_or_claim']='1001 units';r=validate_map(json.dumps([c]),CHUNK)
 assert r['map_status']=='PARSE_ERROR' and r['reason']=='numeric value not present in cited blocks'

def test_assemble_revalidation_idempotent():
 ledger=json.loads(Path('outputs/research/candidate_v2_chunked_extraction_step2_20261130/EXECUTION_LEDGER.json').read_text())
 req=next(e['request'] for e in ledger['entries'] if e['question_id']=='q025' and e['phase']=='ORIGINAL_CP_FALLBACK');p=chunk(req)
 saved=ledger['questions']['q025']['map_results'];maps=[validate_map(z['raw_content'],c) for z,c in zip(saved,p['chunks'])]
 for r,c in zip(maps,p['chunks']):
  v=validate_map(json.dumps(r['cards'],ensure_ascii=False),c);assert v['map_status']=='OK' and v['cards']==r['cards']
 result=assemble(req,p,maps);assert result['status']=='READY_FOR_REDUCE' and result['cards']==[card for r in maps for card in r['cards']]
