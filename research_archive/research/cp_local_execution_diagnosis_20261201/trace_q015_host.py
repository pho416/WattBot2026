"""Narrow q015 instrumentation of existing functions; no algorithm changes."""
import asyncio,functools,inspect,json,sys,time,threading,faulthandler
from pathlib import Path
ROOT=Path.cwd();sys.path.insert(0,str(ROOT));OUT=ROOT/'outputs/research/cp_local_execution_diagnosis_20261201'; t0=time.monotonic(); log=(OUT/'NARROW_EVENTS_5.jsonl').open('w',buffering=1)
def emit(name,event,**extra):
 log.write(json.dumps({'elapsed_s':round(time.monotonic()-t0,3),'stage':name,'event':event,**extra},default=str)+'\n');log.flush()
def wrap(obj,name,label):
 original=getattr(obj,name)
 if inspect.iscoroutinefunction(original):
  @functools.wraps(original)
  async def traced(*a,**kw):
   t=time.monotonic();emit(label,'start')
   try:
    v=await original(*a,**kw);emit(label,'complete',duration_s=round(time.monotonic()-t,3),output_count=len(v) if isinstance(v,(list,tuple,dict)) else None);return v
   except BaseException as e:emit(label,'error',duration_s=round(time.monotonic()-t,3),error=repr(e));raise
 else:
  @functools.wraps(original)
  def traced(*a,**kw):
   t=time.monotonic();emit(label,'start')
   try:
    v=original(*a,**kw);emit(label,'complete',duration_s=round(time.monotonic()-t,3),output_count=len(v) if isinstance(v,(list,tuple,dict)) else None);return v
   except BaseException as e:emit(label,'error',duration_s=round(time.monotonic()-t,3),error=repr(e));raise
 setattr(obj,name,traced)
inputs=json.loads(Path('/tmp/cp_q015_fixture.json').read_text());assert len(inputs['rows'])==1 and inputs['rows'][0]['id']=='q015'
faulthandler.enable();faulthandler.dump_traceback_later(30,repeat=True)
from repro.stage17 import submit_pipeline as s17
from repro.stage13 import lexical_ranking as lr,lexical_e2e as le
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
wrap(s17,'fusion_preserving_select_and_pack_v2','packer_v2');wrap(assembly,'assemble_cp','cp_assembly');wrap(rv,'_apply_rv2_over_base','selective_recovery')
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
 try:return await s17.run_unified_pipeline(mode='validate',out_dir=OUT/'q015_run_5',cfg=s17.SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inputs,observe_final_evidence=True)
 finally:w.cancel()
try:
 result=asyncio.run(main());(OUT/'RUN_RESULT_5.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
finally:faulthandler.cancel_dump_traceback_later();log.close()
