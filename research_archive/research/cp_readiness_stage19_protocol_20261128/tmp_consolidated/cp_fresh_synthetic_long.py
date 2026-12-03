import asyncio,json
from pathlib import Path
from repro.stage17.submit_pipeline import run_unified_pipeline,SubmissionPipelineConfig
inp={'rows':[{'id':'synthetic_cp_fixture','question':'What is the energy consumption reported for training a machine learning model?','answer_unit':'kWh'}], 'p0_queries_by_q':{'synthetic_cp_fixture':['machine learning model training energy consumption']}, 'visual_receipts_by_q':{'synthetic_cp_fixture':{}}}
async def main():
 try:
  result=await run_unified_pipeline(mode='validate',out_dir=Path('/tmp/cp_fresh_integration_cpu_long_20261128'),cfg=SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inp)
  print(json.dumps(result))
 except Exception as e:
  import traceback; traceback.print_exc(); raise
asyncio.run(main())
