"""Narrow q015 instrumentation of existing functions; no algorithm changes."""
import asyncio,functools,inspect,json,sys,time,threading,faulthandler
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT));OUT=ROOT/'outputs/research/cp_local_execution_diagnosis_20261201'; t0=time.monotonic(); log=(OUT/'NARROW_EVENTS_CAPTURE.jsonl').open('w',buffering=1)
def emit(name,event,**extra):
 log.write(json.dumps({'elapsed_s':round(time.monotonic()-t0,3),'stage':name,'event':event,**extra},default=str)+'\n');log.flush()
def capture(label,v):
 def node(x):
  n=getattr(x,'node',x); return {'node_id':getattr(n,'node_id',None),'score':getattr(x,'score',None),'source_id':(getattr(n,'metadata',None) or {}).get('document_id')}
 record=None
 if label in ('vector_search','sqlite_bm25_raw') and isinstance(v,(list,tuple)):record={'stage':label,'ranked':[node(x) for x in v]}
 elif label=='dense_retrieval' and hasattr(v,'matches'):record={'stage':label,'matches':[node(x) for x in v.matches],'snippet_node_ids':[getattr(x,'node_id',None) for x in v.snippets]}
 elif label=='bm25l_search' and isinstance(v,tuple):record={'stage':label,'ranked_node_ids':list(v[0])}
 elif label=='fusion' and isinstance(v,tuple):record={'stage':label,'selected_node_ids':list(v[0]),'scores':v[1]}
 if record:
  with (OUT/'Q015_RANKED_RETRIEVAL_AND_FUSION.jsonl').open('a') as f:f.write(json.dumps(record,default=str)+'\n');f.flush()
def wrap(obj,name,label):
 original=getattr(obj,name)
 if inspect.iscoroutinefunction(original):
  @functools.wraps(original)
  async def traced(*a,**kw):
   t=time.monotonic();emit(label,'start')
   try:
    v=await original(*a,**kw);capture(label,v);emit(label,'complete',duration_s=round(time.monotonic()-t,3),output_count=len(v) if isinstance(v,(list,tuple,dict)) else None);return v
   except BaseException as e:emit(label,'error',duration_s=round(time.monotonic()-t,3),error=repr(e));raise
 else:
  @functools.wraps(original)
  def traced(*a,**kw):
   t=time.monotonic();emit(label,'start')
   try:
    v=original(*a,**kw);capture(label,v);emit(label,'complete',duration_s=round(time.monotonic()-t,3),output_count=len(v) if isinstance(v,(list,tuple,dict)) else None);return v
   except BaseException as e:emit(label,'error',duration_s=round(time.monotonic()-t,3),error=repr(e));raise
 setattr(obj,name,traced)
inputs=json.loads(Path('/tmp/cp_q015_fixture.json').read_text());assert len(inputs['rows'])==1 and inputs['rows'][0]['id']=='q015'
faulthandler.enable();faulthandler.dump_traceback_later(30,repeat=True)
from repro.stage17 import submit_pipeline as s17
from repro.stage13 import lexical_ranking as lr,lexical_e2e as le
from repro.stage18c.c2_unit_recovery import BASELINE_UNIT_RE,PUE_WUE_UNIT_RE
from repro.stage18f.protected_expansion import apply_protected_post_pack_expansion
from wattbot import stage10a_evidence_recovery as s10a
import re,sqlite3
le.FUSION_LIST_DEPTH=192
original_fusion_factory=le.make_fusion_search
def traced_fusion_factory(index,sqlite_search,*args,**kwargs):
 def traced_sqlite(*a,**kw):
  start=time.monotonic();emit('sqlite_bm25_raw','start');v=sqlite_search(*a,**kw);capture('sqlite_bm25_raw',v);emit('sqlite_bm25_raw','complete',duration_s=round(time.monotonic()-start,3),output_count=len(v));return v
 return original_fusion_factory(index,traced_sqlite,*args,**kwargs)
le.make_fusion_search=traced_fusion_factory
s10a.UNIT_RE=re.compile(f"(?:{BASELINE_UNIT_RE.pattern.removeprefix(chr(40)+chr(63)+chr(105)+chr(41))})|(?:{PUE_WUE_UNIT_RE.pattern.removeprefix(chr(40)+chr(63)+chr(105)+chr(41))})",re.I)
emit("historical_b5_config","enabled",fusion_depth=192,r1c=True,protected_expansion_budget=4000,rafr="not_executed")
with sqlite3.connect(f"file:{lr.FTS.as_posix()}?mode=ro",uri=True) as db:
 node_lookup={nid:{"node_id":nid,"document_id":doc,"page":pg,"kind":kind,"text":txt} for nid,doc,pg,kind,txt in db.execute("SELECT node_id,document_id,page,kind,text FROM node_fts")}
emit("protected_node_lookup","loaded",count=len(node_lookup))
from repro.native_a_vs_bd_c2 import eval as bd
from repro.stage16 import builder_restore as br
from repro.cp_runtime import assembly
from repro.post_oracle import run_rv2_s_offline_gates as rv
sys.path.insert(0,str(ROOT/'outputs/research/linux_migration_20261115/upstream/kohaku/src'))
wrap(br,'install_live_builder_restoration','model_cache_restoration')
s17.install_live_builder_restoration=br.install_live_builder_restoration
wrap(lr.Index,'__init__','bm25l_index_load');wrap(lr.Index,'score','bm25l_search');wrap(lr,'sqlite_rank','sqlite_bm25');wrap(le,'fuse','fusion')
original_open=bd.Builder.open
async def open_with_hooks(self,*args,**kwargs):
 start=time.monotonic();emit('builder_open','start')
 try:
  result=await original_open(self,*args,**kwargs)
  emit('builder_open','complete',duration_s=round(time.monotonic()-start,3))
  from kohakurag import pipeline,embeddings,datastore
  wrap(pipeline.RAGPipeline,'retrieve','dense_retrieval');wrap(embeddings.JinaEmbeddingModel,'embed','query_embedding');wrap(embeddings.JinaEmbeddingModel,'_sync_encode','query_embedding_sync');wrap(datastore.KVaultNodeStore,'search','vector_search');wrap(datastore,'matches_to_snippets','matches_to_snippets');wrap(self.c2,'prepare_native_arm_request','bd_c2_render')
  return result
 except BaseException as e:emit('builder_open','error',error=repr(e));raise
bd.Builder.open=open_with_hooks
wrap(bd.Builder,'build','builder_build');wrap(bd.Builder,'native_body','native_prompt_render')
original_packer=s17.fusion_preserving_select_and_pack_v2
def protected_packer(dense,candidates,queries,**kwargs):
 start=time.monotonic();emit('packer_v2','start',dense_count=len(dense),candidate_count=len(candidates))
 selected,receipt=original_packer(dense,candidates,queries,**kwargs)
 emit('packer_v2','complete',duration_s=round(time.monotonic()-start,3),selected_count=len(selected))
 start=time.monotonic();emit('protected_expansion','start')
 expanded,expansion=apply_protected_post_pack_expansion(selected,dense_count=len(dense),node_lookup=node_lookup,expansion_byte_budget=4000)
 emit('protected_expansion','complete',duration_s=round(time.monotonic()-start,3),expanded_count=expansion['expanded_count'])
 (OUT/'CAPTURE_PACKER_RECEIPT.json').write_text(json.dumps({'packer':receipt,'expansion':expansion,'selected_node_ids':[getattr(x,'node_id',None) for x in expanded]},indent=2,default=str)+'\n')
 return expanded,receipt
s17.fusion_preserving_select_and_pack_v2=protected_packer
wrap(assembly,'assemble_cp','cp_assembly');wrap(rv,'_apply_rv2_over_base','selective_recovery')
async def watchdog():
 while True:
  await asyncio.sleep(15)
  for task in asyncio.all_tasks():
   coro=task.get_coro();chain=[];seen=set()
   while coro is not None and id(coro) not in seen:
    seen.add(id(coro));fr=getattr(coro,'cr_frame',None) or getattr(coro,'gi_frame',None)
    if fr:chain.append({'function':fr.f_code.co_name,'file':fr.f_code.co_filename,'line':fr.f_lineno})
    coro=getattr(coro,'cr_await',None) or getattr(coro,'gi_yieldfrom',None)
   emit('async','snapshot',task=task.get_name(),chain=chain)
async def main():
 w=asyncio.create_task(watchdog())
 try:return await s17.run_unified_pipeline(mode='validate',out_dir=OUT/'q015_run_capture',cfg=s17.SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inputs,observe_final_evidence=True)
 finally:w.cancel()
try:
 result=asyncio.run(main());(OUT/'RUN_RESULT_CAPTURE.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
finally:faulthandler.cancel_dump_traceback_later();log.close()
