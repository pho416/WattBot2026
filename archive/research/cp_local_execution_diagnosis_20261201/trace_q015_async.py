"""q015-only diagnostic instrumentation around the existing Stage 17 builder."""
import asyncio,faulthandler,json,os,sys,threading,time,traceback
from pathlib import Path
from collections import defaultdict
ROOT=Path.cwd();sys.path.insert(0,str(ROOT))
OUT=ROOT/'outputs/research/cp_local_execution_diagnosis_20261201'
log=(OUT/'STAGE_EVENTS_2.jsonl').open('w',buffering=1)
start=time.monotonic();active={};local=threading.local();seq=defaultdict(int)
NAMES={'run_unified_pipeline','install_live_builder_restoration','verify_persistent_jina_assets','_materialize_flash_impl_hub','open','_embedder','_ensure_model','from_pretrained','_build_contexts','build','native_body','prepare_native_arm_request','retrieve','search','_sync_search','get_context','matches_to_snippets','embed_query','embed','_sync_encode','encode','_tracked_search','sqlite_rank','score','fuse','aggregate_query_rankings','fusion_preserving_select_and_pack_v2','apply_protected_post_pack_expansion','assemble_cp','_apply_rv2_over_base','run_selective_evidence_recovery','relocate_post_cue_evidence','_packer'}
PATHS=('stage17/submit_pipeline','stage16/builder_restore','native_a_vs_bd_c2/eval','native_multiarm_runner','native_ab_runner','stage13/lexical','stage8d_hybrid','stage10a_evidence','fusion_packer_v2','protected_expansion','cp_runtime/assembly','post_oracle/','kohakurag/','sentence_transformers/','transformers/modeling_utils')
def event(frame,ev,arg):
 if getattr(local,'busy',False):return
 code=frame.f_code;name=code.co_name;path=code.co_filename
 if name not in NAMES or not any(part in path for part in PATHS):return
 if ev not in ('call','return','exception'):return
 local.busy=True
 try:
  key=(threading.get_ident(),id(frame));now=time.monotonic();record={'elapsed_s':round(now-start,3),'thread':threading.current_thread().name,'event':ev,'function':name,'file':path,'line':frame.f_lineno}
  if ev=='call':
   active[key]=now
   for k,v in frame.f_locals.items():
    if k in ('queries','dense_snippets','candidates','visible_node_ids','selected_snippets','matches','rankings') and isinstance(v,(list,tuple,dict,set)):record[k+'_count']=len(v)
  elif ev=='return':
   begun=active.pop(key,None)
   if begun is not None:record['duration_s']=round(now-begun,3)
   if isinstance(arg,(list,tuple,dict,set)):record['returned_count']=len(arg)
   record['return_type']=type(arg).__name__
  else:record['exception']=getattr(arg[0],'__name__','Exception')
  log.write(json.dumps(record)+'\n');log.flush()
 finally:local.busy=False

faulthandler.enable(file=sys.stderr);faulthandler.dump_traceback_later(30,repeat=True,file=sys.stderr)
inputs=json.loads(Path('/tmp/cp_q015_fixture.json').read_text());assert len(inputs['rows'])==1 and inputs['rows'][0]['id']=='q015'
from repro.stage17.submit_pipeline import run_unified_pipeline,SubmissionPipelineConfig
sys.setprofile(event);threading.setprofile(event)
async def watchdog():
 while True:
  await asyncio.sleep(15)
  for task in asyncio.all_tasks():
   coro=task.get_coro(); chain=[]; seen=set()
   while coro is not None and id(coro) not in seen:
    seen.add(id(coro));frame=getattr(coro,'cr_frame',None) or getattr(coro,'gi_frame',None)
    if frame: chain.append({'name':frame.f_code.co_name,'file':frame.f_code.co_filename,'line':frame.f_lineno})
    coro=getattr(coro,'cr_await',None) or getattr(coro,'gi_yieldfrom',None)
   log.write(json.dumps({'elapsed_s':round(time.monotonic()-start,3),'event':'async_snapshot','task':task.get_name(),'chain':chain})+'\n');log.flush()
async def main():
 watch=asyncio.create_task(watchdog())
 try:return await run_unified_pipeline(mode='validate',out_dir=OUT/'q015_run_2',cfg=SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inputs,observe_final_evidence=True)
 finally:watch.cancel()
try:
 result=asyncio.run(main())
 (OUT/'RUN_RESULT_2.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
finally:
 sys.setprofile(None);threading.setprofile(None);faulthandler.cancel_dump_traceback_later();log.close()
