"""Execute or verify the zero-provider Option C local retrieval preflight."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
BASE = ROOT / 'outputs/research/full_development_evaluation'
FROZEN = BASE / 'FRESH_COHORT_MANIFEST.json'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def verify(run: Path) -> dict:
    local = read(run/'LOCAL_NATIVE_PREFLIGHT.json')
    offline = read(run/'offline_validation.json')
    if local.get('provider_calls') != 0 or local.get('paid_inference') != 0 or local.get('labels_read') is not False:
        raise SystemExit('Offline preflight receipt is not zero-provider/label-blind')
    if not local.get('passed') or not offline.get('passed') or offline.get('provider_calls') != 0:
        raise SystemExit('Offline preflight did not pass')
    if sha((run/'LOCAL_NATIVE_PREFLIGHT.json').read_bytes()) != offline.get('local_preflight_sha256'):
        raise SystemExit('Local preflight receipt hash mismatch')
    rows = local['questions']
    return {'status':'VERIFIED','run_dir':run.relative_to(ROOT).as_posix(),
        'questions':local['question_count'],'logical_contexts':len(rows),
        'unique_requests':local['unique_requests'],'max_request_bytes':local['max_serialized_request_bytes'],
        'jina_dimension':local['jina_dimension'],'baseline_preserved':local['all_baseline_nodes_preserved'],
        'real_local_retrieval':local['real_local_dense_retrieval'] and local['real_local_bm25_and_completion'],
        'mock_planner_queries':local['mock_planner_queries'],'provider_calls':0,'labels_read':False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-id', default='offline_preflight_v1')
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    run = BASE / args.run_id
    if not run.resolve().is_relative_to(BASE.resolve()):
        raise SystemExit('Run path must remain under the full-development-evaluation directory')
    if args.verify:
        print(json.dumps(verify(run), indent=2)); return 0
    if run.exists():
        raise SystemExit(f'Refusing to overwrite existing preflight run: {run}')
    frozen = read(FROZEN)
    compat = {'schema':'full-development-offline-preflight-cohort-v1',
        'question_ids':frozen['selection']['selected_question_ids'],
        'selected_questions':[{k:r[k] for k in ('id','question','answer_unit')} for r in frozen['questions']],
        'question_set_sha256':frozen['question_set_sha256'],'labels_accessed':False,
        'planner_queries_source':'MOCK_ORIGINAL_QUESTION_OFFLINE_ONLY'}
    run.mkdir(parents=True)
    (run/'FRESH_COHORT_MANIFEST.json').write_text(json.dumps(compat,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    import repro.stage9_b_bd_bf_native as prep
    index=ROOT/'outputs/research/backbone_duel_20261114/kohaku_index'
    protocol={'run_id':args.run_id,'question_ids':compat['question_ids'],
        'cohort_manifest_sha256':sha((run/'FRESH_COHORT_MANIFEST.json').read_bytes()),
        'source_hashes':{'candidate_sha256':sha((ROOT/'configs/inference/candidate.json').read_bytes()),
            'stage9_manifest_sha256':sha((ROOT/'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json').read_bytes()),
            'scorer_sha256':sha((ROOT/'Score.py').read_bytes())},
        'candidate_sha256':sha((ROOT/'configs/inference/candidate.json').read_bytes()),
        'index_sha256':{'native_db':sha((index/'native.db').read_bytes()),
            'manifest':sha((index/'manifest.json').read_bytes())},
        'limits':{'model':prep.MODEL,'input_per_million':prep.INPUT_PRICE,'output_per_million':prep.OUTPUT_PRICE,
            'context_tokens':1048576,'max_output_tokens':prep.MAX_OUTPUT,'max_request_bytes':prep.BYTE_LIMIT,
            'deadline_seconds':120},
        'model_route':{'model':prep.MODEL,'provider':prep.PROVIDER,'provider_only':['wafer']},
        'permitted_candidates':['B','BD','BF'],
        'execution_mode':'offline-only; no planner call; original-question query for retrieval diagnostics'}
    (run/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n',encoding='utf-8')
    receipt=asyncio.run(prep.build_local_preflight(run))
    if receipt.get('provider_calls') != 0 or receipt.get('labels_read') is not False:
        raise SystemExit('Preflight violated offline/label-blind contract')
    print(json.dumps(verify(run), indent=2)); return 0


if __name__ == '__main__':
    raise SystemExit(main())
