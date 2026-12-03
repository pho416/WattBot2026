import asyncio,sys,traceback
from pathlib import Path
from repro.stage17.submit_pipeline import run_unified_pipeline,SubmissionPipelineConfig
inputs={'rows':[{'id':'synthetic_probe','question':'What is the energy consumption of training?','answer_unit':'kWh'}], 'p0_queries_by_q':{'synthetic_probe':['energy consumption training']}, 'visual_receipts_by_q':{'synthetic_probe':{}}}
async def report():
 for i in range(1,5):
  await asyncio.sleep(20)
  print('ASYNC SNAPSHOT',i,flush=True)
  for t in asyncio.all_tasks():
   print('TASK',repr(t),flush=True)
   for f in t.get_stack(): traceback.print_stack(f,limit=8,file=sys.stdout)
async def main():
 watcher=asyncio.create_task(report())
 await run_unified_pipeline(mode='validate',out_dir=Path('/tmp/cp_async_probe_20261128'),cfg=SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inputs)
 watcher.cancel()
asyncio.run(main())
