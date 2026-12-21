import gzip,json,re,hashlib
import pytest
from pathlib import Path
from repro.m1_scn.m1_constructor_adapter import adapt_constructor,assemble_resolver
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT
from wattbot.common import digest
P=Path('outputs/research/cp_full60_stability_prep_20261128');O=Path('outputs/research/llm_option_constructor_diagnostic_20261128')
def fixture():
 row=next(json.loads(l) for l in gzip.open(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz','rt') if '"q029"' in l)
 text=row['request']['messages'][1]['content'];paths=json.loads(text.split('Candidate paths (neutral IDs):\n',1)[1].split('\n\nReturn the requested constructor JSON:',1)[0]);alias=json.loads((O/'PRIVATE_CANDIDATE_ALIAS_MAPPING.json').read_text())['cases']['q029']; opts=json.loads((P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').read_text())['cases']['q029']['options'];cp=next(x['request'] for x in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if x['question_id']=='q029');user=cp['messages'][1]['content'];q=re.search(r'\nQuestion: (.*?)\n\nContext:',user,re.S).group(1);ids=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]',user))
 result={'disagreements':[{'rank':1,'question_phrases':[q[:20]],'description':'scope'}],'options':[{'option_id':f'opt_{i}','description':'scope','candidate_ids':[p['path_id']],'supporting_refs':[]} for i,p in enumerate(paths)]}
 return row,paths,alias,opts,cp,q,ids,result

def test_partition_and_assembly():
 row,paths,alias,orig,cp,q,ids,r=fixture();options=adapt_constructor(r,q,paths,alias,orig,ids);assert len(options)==len(paths)
 for order in ('forward','reverse'):
  body=assemble_resolver(q,'multiplier',cp['messages'][1]['content'],r,options,paths,cp['model'],order)
  assert body['messages'][0]['content']==PHASE_D_SYSTEM_PROMPT and cp['messages'][1]['content'] in body['messages'][1]['content'] and body['provider']['only']==['wafer/us']
  assert body['max_tokens']==16384 and len(json.dumps(body,ensure_ascii=False).encode())<=256000
 assert row['canonical_sha256']==digest(row['request']) and row['wire_sha256']==hashlib.sha256(json.dumps(row['request'],ensure_ascii=False).encode()).hexdigest()

def test_invalid_partitions_and_grounding():
 _,paths,alias,orig,cp,q,ids,r=fixture()
 for mutate in ('duplicate','empty','new','phrase','ref'):
  b=json.loads(json.dumps(r))
  if mutate=='duplicate':b['options'][1]['candidate_ids']=b['options'][0]['candidate_ids']
  if mutate=='empty':b['options'][0]['candidate_ids']=[]
  if mutate=='new':b['options'][0]['candidate_ids']=['unknown']
  if mutate=='phrase':b['disagreements'][0]['question_phrases']=['not a question phrase']
  if mutate=='ref':b['options'][0]['supporting_refs']=['invented']
  with pytest.raises(ValueError):adapt_constructor(b,q,paths,alias,orig,ids)

def test_e5_group_cannot_replace():
 _,paths,alias,orig,cp,q,ids,r=fixture();native=next(a['neutral_candidate_id'] for a in alias if a['private_original_candidate_id']=='E5');other=next(p['path_id'] for p in paths if p['path_id']!=native)
 r['options']=[{'option_id':'opt_group','description':'group','candidate_ids':[native,other],'supporting_refs':[]}]+[{'option_id':f'opt_{i}','description':'other','candidate_ids':[p['path_id']],'supporting_refs':[]} for i,p in enumerate(paths) if p['path_id'] not in (native,other)]
 group=adapt_constructor(r,q,paths,alias,orig,ids)[0];assert group['mapping']['candidate_id']=='E5' and group['mapping']['replacement_eligible'] is False

def test_all_frozen_constructors_preserve_context_and_neutral_partition():
 rows=list(map(json.loads,gzip.open(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz','rt')));assert [r['question_id'] for r in rows]==['q009','q029','q004','q086']
 bases={r['question_id']:r for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in {'q009','q029','q004','q086'}}
 aliases=json.loads((O/'PRIVATE_CANDIDATE_ALIAS_MAPPING.json').read_text())['cases']
 for row in rows:
  q=row['question_id'];body=row['request'];w=json.dumps(body,ensure_ascii=False).encode();assert digest(body)==row['canonical_sha256'] and hashlib.sha256(w).hexdigest()==row['wire_sha256'] and len(w)<=256000
  cp=bases[q]['request']['messages'][1]['content'];context=cp[cp.index('Additional info (JSON):'):cp.rindex('\n\nReturn STRICT JSON')];msg=body['messages'][1]['content'];assert context in msg
  paths=json.loads(msg.split('Candidate paths (neutral IDs):\n',1)[1].split('\n\nReturn the requested constructor JSON:',1)[0]);assert {x['path_id'] for x in paths}=={a['neutral_candidate_id'] for a in aliases[q]};assert all(set(x)=={'path_id','reasoning','evidence','assumptions','calculation_structure'} for x in paths)
  assert all('private_origin' not in json.dumps(x) and 'private_original_candidate_id' not in json.dumps(x) for x in paths)
