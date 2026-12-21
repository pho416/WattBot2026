"""Real cached Kohaku retrieval plus canonical prompt-only A/B propagation.

Model-backed planning, native synthesis, semantic relation assessment and proof
generation are deliberately not faked. Native retrieval uses frozen planner
query replay; the native answer boundary and proof-completion boundary are
captured/blocked explicitly so this script cannot emit a model answer.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
from canonical_offline import zero_dispatch
from hf_cache_adapter import resolve_cache_entry
from wattbot.native import kohaku_live, submission_run
from wattbot.common import file_hash
from wattbot.contracts import ContractError, Question
from wattbot.native.kohaku_recovery import TargetedQueryPlanner
from wattbot.generation.openrouter_resume import WaferLimit
from wattbot.native.submission_run import SubmissionKohakuWattBot, close_native_store
from wattbot.storage import save


ROOT_RECEIPT = ROOT / 'outputs/research/semantic_e2e_validation_20261118'
RUNS = {'A_OFF': ROOT/'outputs/runs/semantic_cache_fix_A',
        'B_ON': ROOT/'outputs/runs/semantic_cache_fix_B'}
MODEL_RUN = ROOT/'outputs/research/semantic_evidence_program/step6/run_20261118T062602Z/runtime3'
SNAPSHOT = MODEL_RUN/'local_model_snapshot'
DYNAMIC_HUB = MODEL_RUN/'model_runtime_cache/hub'
DYNAMIC_MODULES = MODEL_RUN/'model_runtime_cache/modules'
TRACE = ROOT/'outputs/research/semantic_evidence_program/step6/diagnosis_20261118/INDEX_RETRIEVAL_PATH.json'
JINA_SOURCE = ROOT/'data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/ab036b023d30b4d1138c4c3bfa9f0c445ab455d6'
JINA_CACHE_ROOT = JINA_SOURCE.parent.parent
DYNAMIC_SOURCE = ROOT/'data/phase2/models/hf_native/hub/models--jinaai--xlm-roberta-flash-implementation'
DYNAMIC_CACHE_ROOT = DYNAMIC_SOURCE.parent.parent


class OfflineBudget:
    def __init__(self):
        self.calls = []

    def begin(self, question_id):
        self.question_id = question_id

    def call(self, *args, **kwargs):
        self.calls.append({'status':'blocked_before_dispatch','question_id':self.question_id})
        raise ContractError('OFFLINE_E2E_FORBIDS_PROVIDER_DISPATCH')


class PromptCaptured(RuntimeError):
    pass


class CapturePrompt:
    def __init__(self): self.prompt = None; self.system = None
    def __call__(self, system, prompt):
        self.system, self.prompt = system, prompt
        raise PromptCaptured('PROMPT_CAPTURE_STOP_BEFORE_GENERATION')


def cache_environment(root):
    env = {'HF_HOME':str(MODEL_RUN/'model_runtime_cache'),
        'HF_HUB_CACHE':str(DYNAMIC_HUB), 'HF_MODULES_CACHE':str(DYNAMIC_MODULES),
        'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_TELEMETRY':'1',
        'CUDA_VISIBLE_DEVICES':'','OMP_NUM_THREADS':'4','MKL_NUM_THREADS':'4',
        'TOKENIZERS_PARALLELISM':'false','OPENROUTER_API_KEY':'offline-no-dispatch'}
    os.environ.update(env)
    return env


def frozen_queries():
    trace=json.loads(TRACE.read_text(encoding='utf-8'))
    result={}
    for item in trace['stages']:
        result.setdefault(item['id'],{})[item['phase']]=item['queries']
    return result


def original_cache_manifest():
    rows=[]
    for label,source,cache_root in [('jina',JINA_SOURCE,JINA_CACHE_ROOT),
                                    ('dynamic_code',DYNAMIC_SOURCE,DYNAMIC_CACHE_ROOT)]:
        for path in sorted(source.rglob('*')):
            if not path.is_file(): continue
            actual,identity=resolve_cache_entry(path,cache_root)
            rows.append({'tree':label,'relative_path':str(path.relative_to(source)),
                'pointer_sha256':identity['pointer_sha256'],'pointer_kind':identity['pointer_kind'],
                'blob_path':str(actual),'blob_sha256':identity['resolved_sha256'],'bytes':identity['bytes']})
    digest=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {'rows':rows,'manifest_sha256':digest}


def make_native_record(retrieval, question, corpus):
    evidence=[]
    for snippet in retrieval.snippets:
        metadata=dict(snippet.metadata)
        doc_id=metadata.get('document_id')
        if doc_id not in corpus.documents:
            raise ContractError('Native retrieval returned unknown source id')
        source_hash=corpus.documents[doc_id]['source_sha256']
        if metadata.get('source_sha256') not in (None,source_hash):
            raise ContractError('Native retrieved packet source hash differs from corpus manifest')
        evidence.append({'doc_id':doc_id,'node_id':snippet.node_id,'text':snippet.text,
            'page':metadata.get('page'),'metadata':metadata})
    return {'id':question.id,'status':'abstain','submission':{'id':question.id,
        'answer_value':'is_blank','answer_unit':question.answer_unit,'ref_id':'is_blank',
        'explanation':'OFFLINE PROMPT-ONLY: no native answer was generated'},'evidence':evidence,
        'native_generation':'NOT_EXECUTED'}


async def arm_run(arm, run, query_map, out):
    protocol=submission_run.canonical_load(ROOT,run)
    profile_name=protocol['profile']
    config=submission_run.canonical_profile(ROOT,profile_name)[1]
    settings={'profile':profile_name,'flags':{k:config.get(k,False) for k in (
        'question_requirement_planning','semantic_evidence_chains_enabled',
        'evidence_gap_recovery_enabled','semantic_proof_integration_enabled')},
        'protocol_sha256':file_hash(run/'protocol.json'),'index_sha256':file_hash(Path(protocol['index'])/'native.db'),
        'input_sha256':file_hash(run/'inputs.json'),'native_planner':'FROZEN_PLANNER_REPLAY',
        'native_synthesis':'UNMEASURED_OFFLINE'}
    from wattbot.corpus.store import Corpus
    corpus=Corpus.load(ROOT)
    from tempfile import TemporaryDirectory
    results=[]
    with TemporaryDirectory(prefix='semantic-offline-index-') as tmp:
        working=Path(tmp)
        source_index=Path(protocol['index'])/'native.db'
        shutil.copyfile(source_index,working/'native.db')
        if file_hash(working/'native.db') != file_hash(source_index):
            raise ContractError('Offline working index hash mismatch')
        for raw in json.loads((run/'inputs.json').read_text(encoding='utf-8')):
            q=Question(raw['id'],raw['question'],raw['answer_unit'])
            budget=OfflineBudget(); budget.begin(q.id)
            module,pipeline=kohaku_live.pipeline(ROOT,Path(protocol['reference']),working,budget,
                WaferLimit(**protocol['limits']),q.id)
            plans=query_map.get(q.id,{'initial':[q.question]})
            initial_queries=plans.get('initial',[q.question])
            pipeline._planner=TargetedQueryPlanner(list(initial_queries))
            capture=CapturePrompt()
            bot=SubmissionKohakuWattBot(ROOT,Path(protocol['reference']),working,budget,
                WaferLimit(**protocol['limits']),Path(protocol['policy']),
                native_tag=protocol['native_tag'],scientific_tag=protocol['scientific_tag'])
            bot.pipeline=pipeline; bot.module=module
            requirements=None; planner=None; assessor=None
            if arm=='B_ON':
                from wattbot.evidence.semantic_runtime import build_semantic_adapters
                planner,assessor=build_semantic_adapters(budget,WaferLimit(**protocol['limits']),protocol)
                bot.requirement_planner=planner; bot.semantic_relation_assessor=assessor
                planner.complete.begin_question(q.id); assessor.begin_question(q.id)
                # Exact canonical stage order: requirements are attempted before retrieval.
                requirements=await bot.plan_question_requirements(q)
                from wattbot.evidence.chains import EvidenceChainAssembler
                from wattbot.evidence.gap_recovery import EvidenceGapRecoveryController
                bot.evidence_gap_recovery_controller=EvidenceGapRecoveryController(
                    assembler=EvidenceChainAssembler(semantic_assessor=assessor))
            from time import perf_counter
            start=perf_counter()
            retrieval=await pipeline.retrieve(q.question)
            elapsed=perf_counter()-start
            native=make_native_record(retrieval,q,corpus)
            step_receipt={'step01':{'status':'inactive' if not config.get('question_requirement_planning') else 'UNMEASURED_OFFLINE',
                'executed':False,'output':None,'downstream':'not available to coverage/recovery/navigation'},
                'step02':{'status':'inactive' if not config.get('semantic_evidence_chains_enabled') else 'UNMEASURED_OFFLINE',
                    'executed':False,'output':None,'downstream':'not available to recovery/navigation'},
                'step03':{'status':'inactive' if not config.get('evidence_gap_recovery_enabled') else 'UNMEASURED_OFFLINE',
                    'executed':False,'typed_report_sha256':None,'recovered_ids':[]},
                'step04':{'status':'inactive' if not config.get('semantic_proof_integration_enabled') else 'UNMEASURED_OFFLINE',
                    'executed':False,'consumed_report_identity':None,'prompt_effect':'not executed'}}
            if arm=='B_ON':
                coverage=await bot.assess_semantic_evidence(q,native,requirements)
                report=await bot.recover_evidence_gaps(q,requirements,native,coverage)
                from dataclasses import asdict
                step_receipt['step01']={'status':requirements.runtime_status,'executed':True,
                    'output_sha256':hashlib.sha256(json.dumps(requirements.as_dict(),sort_keys=True).encode()).hexdigest(),
                    'passed_to':['step02','step03','step04'],'planner_calls':planner.complete.calls}
                step_receipt['step02']={'status':coverage.processing_outcome.value,'executed':True,
                    'assessment_count':len(coverage.requirements),'output_sha256':hashlib.sha256(
                        json.dumps(asdict(coverage),default=str,sort_keys=True).encode()).hexdigest(),
                    'semantic_assessor_calls':assessor.calls,'downstream':'typed coverage passed to STEP03 and STEP04'}
                typed_hash=hashlib.sha256(json.dumps(report.as_dict(),sort_keys=True).encode()).hexdigest()
                step_receipt['step03']={'status':report.execution_status.value,'executed':True,
                    'typed_report_class':type(report).__name__,'typed_report_sha256':typed_hash,
                    'stop_reason':report.stop_reason,'recovered_ids':list(report.recovered_evidence_ids),
                    'rejected':list(report.nodes_rejected)}
                bot.last_question_requirements=requirements
                bot.last_semantic_evidence_coverage=coverage
                bot.last_evidence_gap_recovery_report=report
                consumed=bot.last_evidence_gap_recovery_report
                step_receipt['step04']['status']='READY_FOR_PROMPT_BOUNDARY'
                step_receipt['step04']['executed']=True
                step_receipt['step04']['consumed_report_identity']=hashlib.sha256(
                    json.dumps(consumed.as_dict(),sort_keys=True).encode()).hexdigest()
                step_receipt['step04']['same_object_as_step03']=(consumed is report)
            try:
                await bot.refine_native(q,native,complete=capture)
            except PromptCaptured:
                pass
            if capture.prompt is None:
                raise ContractError('Canonical prompt serializer was not reached')
            prompt=json.loads(capture.prompt)
            packet_ids=[p['id'] for p in prompt.get('original_sources',[])]
            text=capture.prompt
            target_doc={'q222':'gao2025','q243':'dodge2022'}.get(q.id)
            found=[e for e in native['evidence'] if e['doc_id']==target_doc]
            step_receipt['step04']['prompt_sha256']=hashlib.sha256(capture.prompt.encode()).hexdigest()
            step_receipt['step04']['prompt_packet_ids']=packet_ids
            step_receipt['step04']['target_source_packet_ids']=[
                'kohaku:'+e['node_id'] for e in found if 'kohaku:'+e['node_id'] in packet_ids]
            step_receipt['step04']['target_source_in_prompt']=bool(found and any(
                e['text'] in text for e in found))
            if arm=='B_ON':
                step_receipt['step04']['integration_receipt']=bot.last_semantic_proof_receipt
                step_receipt['step04']['status']=bot.last_semantic_proof_receipt.get('status','unreported')
                step_receipt['step04']['prompt_effect']=bot.last_semantic_proof_receipt.get('reason','')
            prompt_path=out/arm/q.id/'initial_proof_prompt.json'
            prompt_path.parent.mkdir(parents=True,exist_ok=True)
            prompt_path.write_text(capture.prompt,encoding='utf-8')
            recovery_queries=plans.get('recovery',[])
            recovery_observation=None
            if recovery_queries:
                pipeline._planner=TargetedQueryPlanner(list(recovery_queries))
                recovery_result=await pipeline.retrieve(q.question)
                recovery_native=make_native_record(recovery_result,q,corpus)
                recovery_packets=[e for e in recovery_native['evidence']
                    if e['node_id'] not in {n['node_id'] for n in native['evidence']}]
                recovery_observation={'query_mode':'FROZEN_NATIVE_RECOVERY_QUERY_REPLAY',
                    'queries':recovery_queries,'new_packet_count':len(recovery_packets),
                    'new_packet_ids':[e['node_id'] for e in recovery_packets],
                    'target_doc_packet_ids':[e['node_id'] for e in recovery_packets if e['doc_id']==target_doc]}
                if arm=='A_OFF' and recovery_packets:
                    after_native=dict(native,evidence=native['evidence']+recovery_packets)
                    after_capture=CapturePrompt()
                    try:
                        await bot.refine_native(q,after_native,complete=after_capture)
                    except PromptCaptured:
                        pass
                    after_path=out/arm/q.id/'after_frozen_recovery_replay_proof_prompt.json'
                    after_path.write_text(after_capture.prompt,encoding='utf-8')
                    after_packet_ids=[p['id'] for p in json.loads(after_capture.prompt).get('original_sources',[])]
                    recovery_observation['after_prompt_path']=str(after_path)
                    recovery_observation['after_prompt_sha256']=hashlib.sha256(after_capture.prompt.encode()).hexdigest()
                    recovery_observation['new_packet_ids_in_after_prompt']=[e['node_id'] for e in recovery_packets
                        if 'kohaku:'+e['node_id'] in after_packet_ids]
            results.append({'question_id':q.id,'question':q.question,'frozen_queries':initial_queries,
                'frozen_recovery_queries':recovery_queries,'recovery_replay':recovery_observation,
                'retrieval_elapsed_seconds':elapsed,'retrieved_count':len(native['evidence']),
                'retrieved_ids':[e['node_id'] for e in native['evidence']],
                'retrieved_doc_pages':sorted({(e['doc_id'],e['page']) for e in native['evidence']}),
                'target_source':target_doc,'target_source_retrieved':bool(found),
                'target_source_page_ids':[{'id':e['node_id'],'page':e['page'],'source_sha256':e['metadata'].get('source_sha256')}
                    for e in found], 'final_prompt_sha256':step_receipt['step04']['prompt_sha256'],
                'final_prompt_path':str(prompt_path),
                'final_prompt_packet_ids':packet_ids,'target_source_in_final_prompt':step_receipt['step04']['target_source_in_prompt'],
                'native_generation':'NOT_EXECUTED','proof_generation':'NOT_EXECUTED',
                'provider_calls':0,'semantic_steps':step_receipt})
            close_native_store(pipeline)
    return {'configuration':settings,'questions':results}


async def main(out):
    cache_before=original_cache_manifest()
    cache_environment(ROOT)
    asset=json.loads((ROOT/'outputs/research/backbone_duel_20261114/jina_snapshot.json').read_text())
    original_resolver=kohaku_live.workspace_path
    def model_path(root,value):
        return SNAPSHOT if str(value)==asset['snapshot'] else original_resolver(root,value)
    canonical_preflight={}
    with patch.object(kohaku_live,'workspace_path',model_path), \
         patch.object(submission_run,'configure_native_environment',cache_environment), zero_dispatch():
        queries=frozen_queries()
        for name,run in RUNS.items():
            check=await submission_run.canonical_dry_run(ROOT,run,native_retrieval=True)
            canonical_preflight[name]={'passed':check['passed'],'protocol_sha256':check['protocol_sha256'],
                'new_api_calls':check['new_api_calls'],'native_retrieval':check['native_retrieval'],
                'actual_end_to_end_model_inference':check['actual_end_to_end_model_inference']}
        runs={name:await arm_run(name,path,queries,out/name) for name,path in RUNS.items()}
    cache_after=original_cache_manifest()
    if cache_before['manifest_sha256']!=cache_after['manifest_sha256']:
        raise ContractError('Original Hugging Face cache identity changed during offline run')
    result={'schema_version':1,'status':'REAL_OFFLINE_RETRIEVAL_AND_PROMPT_CAPTURE',
        'planner_mode':'FROZEN_PLANNER_REPLAY for q222/q243; deterministic question text query for q133',
        'provider_calls':0,'paid_spend_usd':'0','native_synthesis':'NOT_EXECUTED',
        'canonical_dry_run':canonical_preflight,
        'original_cache_integrity':{'before_sha256':cache_before['manifest_sha256'],
            'after_sha256':cache_after['manifest_sha256'],'unchanged':True,
            'file_count':len(cache_before['rows']),'verified_entries':cache_before['rows']},
        'proof_completion':'NOT_EXECUTED; stopped at the exact canonical proof completion boundary after prompt capture',
        'arms':runs}
    out.mkdir(parents=True,exist_ok=True)
    save(out/'offline_evidence_propagation.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args(); asyncio.run(main(args.output.resolve()))
