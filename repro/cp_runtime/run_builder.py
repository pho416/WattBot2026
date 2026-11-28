"""Run Stage 17 retrieval and CP assembly offline on explicitly supplied rows.

This is an integration harness, not an authorized evaluation or a live runner.
No competition question file or historical question-keyed cache is loaded.
"""
import argparse
import asyncio
import json
from pathlib import Path
from repro.stage17.submit_pipeline import SubmissionPipelineConfig, run_unified_pipeline


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,required=True,help='JSON with rows, p0_queries_by_q and visual_receipts_by_q')
    p.add_argument('--out',type=Path,required=True,help='new empty output directory')
    p.add_argument('--rafr',action='store_true',help='exercise local RAFR path; dependencies must already be available')
    args=p.parse_args()
    inputs=json.loads(args.input.read_text(encoding='utf-8'))
    cfg=SubmissionPipelineConfig(enable_rafr_visual=args.rafr, enable_vl_reranker=args.rafr)
    result=asyncio.run(run_unified_pipeline(mode='validate',out_dir=args.out,cfg=cfg,dry_run=True,cp_offline_inputs=inputs))
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
