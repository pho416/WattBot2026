"""Build literal-query native requests offline; no reference labels or provider calls."""
import asyncio,hashlib,json,pathlib,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from repro.native_a_vs_bd_c2.eval import Builder,offline_guard
from repro.stage12 import figure_ties
from wattbot.contracts import Question
from repro.stage14_gave.native_integration import source_candidates
P=ROOT/'outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2'
def authenticate_existing_snapshot(root):
    # Local read-only equivalent: verify HF revision files against their blob
    # identifiers and dynamic modules against the prior authenticated receipt.
    import os
    snap=root/'data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6'
    cache=root/'data/phase2/models/hf_native'
    module=cache/'modules/transformers_modules/jinaai/xlm_hyphen_roberta_hyphen_flash_hyphen_implementation/bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3'
    prov=json.loads((root/'outputs/research/strong_native_kohaku/run_20261120T100507Z_a96987b5de/deliverables/DYNAMIC_MODULE_PROVENANCE.json').read_text(encoding='utf-8-sig'))
    checks=[]
    for f in snap.rglob('*'):
        if not f.is_file(): continue
        if not f.is_symlink(): raise ValueError('Unpinned snapshot file '+str(f))
        blob=f.resolve(); ident=blob.name
        h=hashlib.sha256() if len(ident)==64 else hashlib.sha1()
        if len(ident)==40:h.update(('blob '+str(blob.stat().st_size)+'\0').encode())
        with blob.open('rb') as stream:
            for chunk in iter(lambda:stream.read(4*1024*1024),b''): h.update(chunk)
        if h.hexdigest()!=ident:raise ValueError('Snapshot blob authentication failed '+str(f))
        checks.append(str(f.relative_to(snap)))
    if len(checks)!=10:raise ValueError('Unexpected snapshot file count '+str(len(checks)))
    for record in prov['dynamic_modules']:
        f=module/record['name']
        if hashlib.sha256(f.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Dynamic module mismatch '+str(f))
    # The exported hub snapshot contains text pointers, not symlinks. Build a
    # small run-local cache of links to already verified module files.
    local=P/'runtime_cache'; local_modules=local/'modules'; local_modules.mkdir(parents=True,exist_ok=True)
    target=local/'hub/models--jinaai--xlm-roberta-flash-implementation/snapshots/bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3'; target.mkdir(parents=True,exist_ok=True)
    refs=target.parent.parent/'refs'; refs.mkdir(exist_ok=True); (refs/'main').write_text('bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3')
    for record in prov['dynamic_modules']:
        link=target/record['name']
        if not link.exists(): link.symlink_to((module/record['name']).resolve())
    (P/'LOCAL_SNAPSHOT_AUTHENTICATION.json').write_text(json.dumps({'revision':snap.name,'snapshot_files':checks,'snapshot_blob_ids_verified':True,'dynamic_modules_verified':len(prov['dynamic_modules']),'verification':'Git blob SHA-1 / LFS SHA-256 and historical dynamic module receipt; historical materialization manifest unavailable','downloads':0},indent=2)+'\n')
    return snap,local

async def main():
 data=json.loads((P/'COHORT_INPUTS_FROZEN.json').read_text()); out=P/'native';out.mkdir(exist_ok=True)
 import repro.stage8f.native_ab_runner as runner
 runner.verified_jina_materialization=authenticate_existing_snapshot
 with offline_guard() as guard:
  b=await Builder().open(ROOT/'outputs/research/stage13_table_raster_research/stage13_20261124/builder_protocol')
  try:
   from repro.stage13.extraction_cache import ExtractionCache
   xcache=ExtractionCache(ROOT.parent/'wattbot_external/stage13_extraction_cache')
   xcache.install(b.s8f)
   # Preserve the exact native vector-search implementation while avoiding a
   # local cross-thread Rust/SQLite stall. Replay q565 before use and require
   # the historical serialized BD_C2 hash to match.
   import types,csv
   async def local_search(store, vector, *, k=5, kinds=None, paragraph_search_mode=None):
    return store._sync_search(vector,k,kinds,paragraph_search_mode)
   async def local_get_node(store, node_id):
    return store._sync_get_node(node_id)
   async def local_get_context(store, node_id, *, parent_depth=1, child_depth=0):
    return store._sync_get_context(node_id,parent_depth,child_depth)
   b.store.search=types.MethodType(local_search,b.store)
   b.store.get_node=types.MethodType(local_get_node,b.store)
   b.store.get_context=types.MethodType(local_get_context,b.store)
   with open(ROOT/'data/raw/train_QA.csv',encoding='utf-8-sig') as f:
    historic=next(r for r in csv.DictReader(f) if r['id']=='q565')
   manifest=json.loads((ROOT/'outputs/research/stage13_table_raster_research/stage13_20261124/EVAL_MANIFEST.json').read_text())
   h=next(r for r in manifest['questions'] if r['question_id']=='q565')
   q=Question('q565',historic['question'],historic['answer_unit'])
   print('q565 historical replay starting',flush=True)
   replay=await asyncio.wait_for(b.build(q,h['planner']['queries'],out/'contexts'/'q565_replay'),timeout=120)
   from wattbot.common import digest
   expected=next(json.loads(line)['request_sha256'] for line in open(ROOT/'outputs/research/stage13_table_raster_research/stage13_20261124/R_RESULTS.jsonl') if (r:=json.loads(line))['question_id']=='q565' and r['config']=='R0' and r['depth']==16)
   actual=digest(replay['bodies']['BD_C2'])
   (P/'Q565_REPLAY_CHECK.json').write_text(json.dumps({'expected':expected,'actual':actual,'match':actual==expected,'executor':'same native synchronous search and context methods on event-loop thread','cache_stats':xcache.stats,'provider_calls':0},indent=2)+'\n')
   if actual!=expected:raise RuntimeError('Historical exact native replay failed')
   print('q565 exact native replay passed',flush=True)
   for item in data['questions']:
    q=Question(item['id'],item['question'],item['answer_unit']); start=time.monotonic()
    print(q.id,'starting retrieval',flush=True)
    built=await asyncio.wait_for(b.build(q,item['queries'],out/'contexts'/q.id),timeout=120)
    nodes=[s.node_id for s in built['contexts']['D_P'].snippets]
    body,rec=figure_ties.apply(built['bodies']['BD_C2'],q.question,q.answer_unit,nodes,root=ROOT,parsed=b.parsed,sources=b.sources,task_contract=b.contract)
    try: candidates=source_candidates(body,nodes,ROOT)
    except Exception as e: candidates=[]; rec['selection_error']=str(e)
    result={'question_id':q.id,'arm_A_body':body,'nodes':nodes,'figure_ties':rec,'automatic_candidates':candidates,'build_seconds':time.monotonic()-start,'planner':'literal question, no provider','provider_calls':0}
    (out/(q.id+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(q.id,'nodes',len(nodes),'candidates',len(candidates),'seconds',round(result['build_seconds'],1),flush=True)
  finally:b.close()
 if guard.attempts:raise RuntimeError('Network attempted: '+str(guard.attempts))
asyncio.run(main())
