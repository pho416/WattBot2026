"""Frozen, balanced paired confirmation using existing native candidates/indexes."""
import asyncio
from dataclasses import replace
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import shutil
import sys
import time
import zipfile

ROOT=Path('E:/WattBot2026')
sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget, execution_environment, safe_json
from wattbot.backbone_live import (BaselineClient, authorize, paperqa_settings,
    paperqa_finish, verified_limits)
from wattbot.backbone_protocol import SCORER_SHA
from wattbot.benchmark import eligible
from wattbot.common import digest, file_hash, write_csv
from wattbot.contracts import ContractError, Question, SubmissionAnswer
from wattbot.paperqa_agent import NativeTrace, agent_query, budgeted_model_transport
from wattbot.storage import save

OUT=ROOT/'outputs/research/backbone_duel_20261114'
RUN=OUT/'confirmation'


def declaration():
    protocol=json.loads((RUN/'protocol.json').read_text())
    receipt=json.loads((RUN/'input_receipt.json').read_text())
    rows=json.loads((RUN/'inputs.json').read_text())
    allowed,_,_=eligible(ROOT)
    assert receipt['protocol_sha256']==file_hash(RUN/'protocol.json')
    assert receipt['inputs_sha256']==file_hash(RUN/'inputs.json') and receipt['inputs_digest']==digest(rows)
    assert [r['id'] for r in rows]==protocol['question_ids'] and len(rows)==18
    assert set(protocol['question_ids'])<=allowed
    assert not set(protocol['question_ids'])&set(protocol['documented_exposure_ids'])
    assert protocol['split_sha256']==file_hash(ROOT/'data/splits/retrieval_seed2026.json')
    assert protocol['lock_sha256']==file_hash(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    assert file_hash(ROOT/'Score.py')==protocol['scorer_sha256']==SCORER_SHA
    assert protocol['mechanism_analysis_sha256']==file_hash(OUT/'step6_mechanism_analysis.json')
    assert protocol['resources']['kohaku_manifest_sha256']==file_hash(OUT/'kohaku_index/manifest.json')
    assert json.loads((OUT/'step6_mechanism_analysis.json').read_text())['classification_complete']
    frozen=json.loads((OUT/'prediction_freeze.json').read_text())
    for hashes in frozen['predictions'].values():
        assert all(file_hash(OUT/path)==sha for path,sha in hashes.items())
    return protocol,[Question.from_dict(r) for r in rows]


def environment():
    os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP='True',
        HF_HOME=str(ROOT/'data/phase2/models/hf_native'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')


def prepare():
    protocol,questions=declaration()
    environment()
    key=execution_environment()
    save(RUN/'environment.json',key)
    if not key['key_available'] or not key['http_worker']['key_available']:
        raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
    budget=SharedBudget.for_workspace(ROOT)
    before=budget.receipt()
    catalog=RUN/'pricing_catalog.json'
    if not catalog.exists():
        shutil.copyfile(OUT/'pricing_catalog.json',catalog)
    assert file_hash(catalog)==file_hash(OUT/'pricing_catalog.json')
    if budget.max_calls<protocol['budget']['aggregate_call_bound_needed']:
        budget.amend_call_bound(protocol['budget']['aggregate_call_bound_needed'],
            'User Step 6: predeclared 18x3 balanced native confirmation; expected PaperQA summary volume; global $2/$1.80 dollar ceilings unchanged')
    # Independent evidence gates are observed above and in the frozen receipts.
    budget,limits=authorize(ROOT,RUN,protocol['candidates'],{
        'historical_24_mechanisms_classified':True,'label_blind_balanced_selection':True,
        'protected_partitions_intact':True,'full_native_indexes_verified_and_reused':True,
        'neutral_unit_and_list_task_contract':True,'uniform_paperqa_stopping':True,
        'source_and_trajectory_observability':True,'global_dollar_cap_and_reserve':True})
    authorization=json.loads((RUN/'live_authorization.json').read_text())
    authorization['source_hashes'][str(Path(__file__).resolve())]=file_hash(Path(__file__))
    authorization['confirmation_protocol']=str(RUN/'protocol.json')
    authorization['mechanism_analysis_sha256']=protocol['mechanism_analysis_sha256']
    save(RUN/'live_authorization.json',authorization)
    configuration={'protocol_sha256':file_hash(RUN/'protocol.json'),
        'runner_sha256':file_hash(Path(__file__)),
        'source_hashes':authorization['source_hashes'],
        'task_contract':protocol['fairness']['native_task_contract'],
        'historical_native_checkpoints':json.loads((OUT/'kohaku_index/integrity_after_resume.json').read_text())['checkpoint_sha256'],
        'before':before,'paid_calls_at_preflight':0}
    configuration['configuration_digest']=digest(configuration)
    path=RUN/'run_configuration.json'
    if path.exists():
        prior=json.loads(path.read_text())
        assert prior['protocol_sha256']==configuration['protocol_sha256']
        assert prior['runner_sha256']==configuration['runner_sha256']
    else:
        save(path,configuration)
        with zipfile.ZipFile(RUN/'execution_source_snapshot.zip','x',zipfile.ZIP_DEFLATED) as archive:
            for p in (ROOT/'wattbot').glob('*.py'):
                archive.write(p,p.relative_to(ROOT))
            archive.write(Path(__file__),'step6_confirmation.py')
    save(RUN/'readiness.json',{'ready':True,'protocol_sha256':file_hash(RUN/'protocol.json'),
        'configuration_digest':json.loads(path.read_text())['configuration_digest'],
        'new_paid_calls':0,'global_budget':budget.receipt(),
        'estimated_full_cost':protocol['budget']['empirical_full_three_candidate_estimate'],
        'estimate_limitation':'Measured estimate, not guaranteed maximum completion cost; global pre-dispatch dollar guard bounds every attempt.'})
    print('CONFIRMATION_READY',len(questions),'questions',budget.receipt()['remaining_working_dollars'],flush=True)


async def paperqa_question(question,settings,budget,limits,contract,progress):
    actions=[];states=[];holder={};truncation=[]
    def snapshot():
        state=holder['state']
        return {'documents':sorted(str(k) for k in state.docs.docs),
            'source_ids':sorted(t.name for t in state.docs.texts),
            'contexts':[{'id':c.id,'source_name':c.text.name,'score':c.score} for c in state.session.contexts],
            'tool_history':list(state.session.tool_history)}
    async def reset(state):
        holder['state']=state
        states.append(snapshot())
    async def action(message,state):
        actions.append(message.model_dump(mode='json'))
        progress['native_agent_actions']=len(actions)
        save(RUN/'progress.json',progress)
    async def step(observation,reward,done,truncated):
        states.append(snapshot()|{'observations':[m.model_dump(mode='json') for m in observation],
            'done':done,'truncated':truncated})
    class TruncationRecorder(logging.Handler):
        def emit(self,record):
            message=record.getMessage()
            if 'Agent timeout after' in message:
                truncation.append('wall_clock_timeout')
            elif "Agent didn't finish within" in message:
                truncation.append('step_limit')
    logger=logging.getLogger('paperqa.agents.main');handler=TruncationRecorder();logger.addHandler(handler)
    try:
        query=question.question+'\nRequired answer_unit: '+question.answer_unit+'\nTask serialization contract: '+contract
        response=await agent_query(query,settings,budgeted_model_transport(budget,limits,question.id,pricing_verified=True),
            on_env_reset_callback=reset,on_agent_action_callback=action,on_env_step_callback=step)
        result=await paperqa_finish(question,response,budget,limits,actions)
        result.update(native_state_history=states,native_truncation_reason=truncation,
            native_truncated=str(response.status)=='truncated',
            native_timeout_fallback='wall_clock_timeout' in truncation)
        return result
    finally:
        logger.removeHandler(handler)


def run():
    protocol,questions=declaration();environment()
    configuration=json.loads((RUN/'run_configuration.json').read_text())
    assert configuration['runner_sha256']==file_hash(Path(__file__))
    key=execution_environment()
    save(RUN/'execution_environment.json',key)
    if not key['key_available'] or not key['http_worker']['key_available']:
        raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
    budget=SharedBudget.for_workspace(ROOT)
    budget.authorize_fidelity(RUN/'live_authorization.json',RUN/'protocol.json')
    limits,_=verified_limits(OUT)
    import torch
    torch.set_num_threads(4)
    from wattbot.pipeline import WattBot
    from wattbot.corpus import Corpus
    from wattbot.retrieval import HybridSearch,load_budget
    from wattbot.kohaku_live import pipeline,answer
    client=BaselineClient(budget,limits)
    baseline=WattBot(Corpus.load(ROOT),HybridSearch(ROOT,'hybrid-rerank'),load_budget(ROOT,10000),
        client,page_recovery=True,media_output=RUN/'live/repaired_wattbot/media')
    paperqa_out=RUN/'live/paperqa_source_native';paperqa_out.mkdir(parents=True,exist_ok=True)
    settings=paperqa_settings(ROOT,paperqa_out,Path('E:/ref_repos/paper-qa'))
    assert settings.agent.timeout==500 and settings.agent.max_timesteps is None
    k_limits=replace(limits,max_request_bytes=512000)
    module,kohaku=pipeline(ROOT,Path('E:/ref_repos/KohakuRAG'),OUT/'kohaku_index',budget,k_limits,'')
    original_symbol=NativeTrace.symbol
    def fast_symbol(frame):
        if not any(n in frame.f_code.co_filename for n in ('paperqa','aviary','lmi','kohakurag')):
            return None
        return original_symbol(frame)
    NativeTrace.symbol=staticmethod(fast_symbol)
    for i,question in enumerate(questions):
        candidates=protocol['candidates'][i%3:]+protocol['candidates'][:i%3]
        for candidate in candidates:
            path=RUN/'live'/candidate/'questions'/(question.id+'.json')
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists():
                previous=json.loads(path.read_text())
                assert previous['configuration_digest']==configuration['configuration_digest']
                if previous['status'] in {'answer','abstain'}:
                    continue
                raise ContractError('Preserved confirmation execution error requires analysis; no automatic retry')
            progress={'question_id':question.id,'question_index':i+1,'total_questions':18,
                'candidate':candidate,'state':'running','native_agent_actions':0,
                'started_at':datetime.now(timezone.utc).isoformat()}
            save(RUN/'progress.json',progress)
            trace=NativeTrace();before=time.perf_counter();old=sys.getprofile()
            try:
                sys.setprofile(trace.profile)
                if candidate=='repaired_wattbot':
                    client.current_id=question.id;client.schema_feedback=None
                    try:
                        record=baseline.answer(question)
                    except ContractError as exc:
                        if client.counts.get(question.id,0)>=2:
                            raise
                        client.schema_feedback=str(exc)
                        record=baseline.answer(question)
                        record['bounded_output_schema_recovery']=str(exc)
                elif candidate=='paperqa_source_native':
                    record=asyncio.run(paperqa_question(question,settings,budget,limits,
                        protocol['fairness']['native_task_contract'],progress))
                else:
                    from openai.types.chat import ChatCompletion
                    async def create(**kwargs):
                        raw=await asyncio.to_thread(budget.call,candidate,question.id,k_limits,kwargs,pricing_verified=True)
                        return ChatCompletion.model_validate(raw)
                    kohaku._chat._client.chat.completions.create=create
                    kohaku._planner._chat._client.chat.completions.create=create
                    record=asyncio.run(answer(module,kohaku,question,task_contract=protocol['fairness']['native_task_contract']))
                SubmissionAnswer(**record['submission'])
                record.update(candidate=candidate,mock_inference=False,
                    elapsed_seconds=time.perf_counter()-before,upstream_trace=trace.receipt(),
                    configuration_digest=configuration['configuration_digest'])
                save(path,safe_json(record))
                print(f'[{i+1}/18] {candidate} {question.id}: {record["status"]}',flush=True)
            except BaseException as exc:
                save(path,safe_json({'id':question.id,'candidate':candidate,'status':'execution_error',
                    'error_type':type(exc).__name__,'error':str(exc),'mock_inference':False,
                    'configuration_digest':configuration['configuration_digest'],
                    'elapsed_seconds':time.perf_counter()-before,'upstream_trace':trace.receipt()}))
                progress.update(state='execution_error',error_type=type(exc).__name__,error=str(exc))
                save(RUN/'progress.json',safe_json(progress))
                raise
            finally:
                sys.setprofile(old)
    frozen={}
    for candidate in protocol['candidates']:
        directory=RUN/'live'/candidate
        paths=[directory/'questions'/(q.id+'.json') for q in questions]
        rows=[json.loads(p.read_text())['submission'] for p in paths]
        write_csv(directory/'submission.csv',rows)
        frozen[candidate]={p.relative_to(RUN).as_posix():file_hash(p) for p in paths}
    save(RUN/'prediction_freeze.json',{'created_at':datetime.now(timezone.utc).isoformat(),
        'predictions':frozen,'configuration_digest':configuration['configuration_digest'],
        'protocol_sha256':file_hash(RUN/'protocol.json')})
    save(RUN/'completion.json',{'three_way_complete':True,'questions':18,'predictions':54,
        'mock_inference':False,'budget_after':budget.receipt()})
    save(RUN/'progress.json',{'state':'complete','predictions':54,'paid_evaluation_scored':False})
    print('CONFIRMATION_PREDICTIONS_COMPLETE',budget.receipt(),flush=True)


if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    elif sys.argv[1]=='run':run()
