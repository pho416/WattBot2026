import faulthandler, runpy, sys
faulthandler.enable(); faulthandler.dump_traceback_later(25, repeat=True, file=sys.stderr)
sys.argv[0]='/tmp/cp_fresh_synthetic.py'
#runpy.run_path('/tmp/cp_fresh_synthetic.py',run_name='__main__')
from pathlib import Path
import asyncio
from repro.stage17.submit_pipeline import run_unified_pipeline,SubmissionPipelineConfig
inputs={'rows':[{'id':'synthetic_probe','question':'What is the energy consumption of training?','answer_unit':'kWh'}], 'p0_queries_by_q':{'synthetic_probe':['energy consumption training']}, 'visual_receipts_by_q':{'synthetic_probe':{}}}
asyncio.run(run_unified_pipeline(mode='validate',out_dir=Path('/tmp/cp_jina_stall_probe_20261128'),cfg=SubmissionPipelineConfig(),dry_run=True,cp_offline_inputs=inputs))
