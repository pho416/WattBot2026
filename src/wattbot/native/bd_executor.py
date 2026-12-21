"""Paid execution companion for the frozen Stage 9 B/BD/BF experiment."""
from __future__ import annotations
import argparse, asyncio, csv, hashlib, importlib.util, json, os, shutil, socket, sqlite3, sys, time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'repro/stage8d')); sys.path.insert(0,str(ROOT/'repro/stage8f'))
from wattbot.common import file_hash,digest
from wattbot.contracts import ContractError,Question
from wattbot.storage import save
from wattbot.generation.api_budget import SharedBudget, money, validate_replay_response
import wattbot.native.bd_requests as prep

def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write_once(p,value):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if read(p)!=value: raise ContractError(f'Immutable artifact conflict: {p.name}')
        return
    save(p,value)

class BudgetAdapter:
    def __init__(self,budget,protocol,limit):
        self.budget,self.protocol,self.limit=budget,protocol,limit
        self.qid=None; self.tag=None; self.calls=[]
    def begin(self,qid,tag):
        if qid not in self.protocol['question_ids'] or tag not in self.protocol['permitted_candidates']:
            raise ContractError('Request outside frozen question/tag set')
        self.qid,self.tag=qid,tag
    def call(self,candidate,qid,limits,kwargs,*,pricing_verified=False):
        if (qid!=self.qid or candidate!=self.tag or not pricing_verified or
                limits.__dict__!=self.protocol['limits']):
            raise ContractError('Frozen run request identity changed')
        entries=[e for e in self.budget._read()['entries'] if e['candidate']==candidate and e['question_id']==qid]
        if len(entries)>1: raise ContractError('Duplicate physical request; stop')
        max_tokens=prep.PLANNER_OUTPUT if candidate.endswith('_planner') else prep.MAX_OUTPUT
        pinned=dict(kwargs,temperature=0,reasoning={'enabled':False},max_tokens=max_tokens,
            provider={'max_price':{'request':'0'}})
        body,_=limits.request(pinned)
        if entries:
            entry=entries[0]
            if entry['status']!='completed': raise ContractError('Prior request uncertain; no retry')
            request=read(self.budget.directory/f"request-{entry['number']:04d}.json")
            response=read(self.budget.directory/f"response-{entry['number']:04d}.json")
            if request!=body or digest(request)!=entry['request_hash']:
                raise ContractError('Archived request differs from exact frozen body')
            validate_replay_response(entry,response)
            replayed=True
        else:
            response=self.budget.call(candidate,qid,limits,pinned,pricing_verified=True)
            entry=self.budget._read()['entries'][-1]; replayed=False
        self.calls.append({'number':entry['number'],'tag':candidate,'question_id':qid,
            'request_hash':entry['request_hash'],'response_id':response.get('id'),
            'actual_cost':entry.get('actual_cost'),'usage':entry.get('usage'),
            'latency_seconds':entry.get('seconds'),'replayed':replayed})
        return response

def _auth_and_live_preflight(run):
    from wattbot.native.production_run import configure_native_environment
    from wattbot.generation.openrouter_resume import load_openrouter
    from wattbot.native.submission_run import canonical_credit_route, current_worker_check
    from wattbot.generation.run_budget import RunBudget
    configure_native_environment(ROOT); load_openrouter(ROOT); current_worker_check()
    protocol=read(run/'protocol.json'); base=read(run/'authorization.json')
    owner_path=run/'ownership_receipt.json'
    owner=read(owner_path)
    if owner.get('confirmation_source')!='explicit_user_confirmation' or owner.get('hostname')!=socket.gethostname():
        raise ContractError('Run-scoped sole-writer confirmation missing or host mismatch')
    allocation=ROOT/'outputs/research/backbone_api_budget/allocations'/('canonical_'+protocol['run_id'])/'global_budget.json'
    auth_path=run/'authorization.receipt.json'
    approval=dict(base,ownership_receipt=str(owner_path.resolve()),ownership_receipt_sha256=file_hash(owner_path))
    approval['_authorization_path']=str(auth_path.resolve())
    if auth_path.exists():
        if read(auth_path)!= {k:v for k,v in approval.items() if k!='_authorization_path'}:
            raise ContractError('Run authorization receipt changed')
    else: save(auth_path,{k:v for k,v in approval.items() if k!='_authorization_path'})
    # Existing authenticated OpenRouter metadata GETs only; no inference POST.
    route=canonical_credit_route(ROOT,protocol,approval,allocation)
    shared=SharedBudget.for_workspace(ROOT).receipt()
    if money(route['available_after_holds'])<money(prep.NEW_RUN_CAP):
        raise ContractError('Current OpenRouter credit after all outstanding holds cannot cover $0.55 run hard allocation')
    if money(shared['remaining_working_dollars'])<money(prep.NEW_RUN_WORKING):
        raise ContractError('SharedBudget headroom cannot cover $0.50 working allocation')
    if route['endpoint'].get('provider_name')!='Wafer':
        raise ContractError('Live route is not the authorized Wafer provider')
    live=dict(route,protocol_sha256=file_hash(run/'protocol.json'),authorization_sha256=file_hash(auth_path),
        remaining_allocation_required=str(prep.NEW_RUN_CAP),shared_budget_receipt=shared,
        inference_requests=0,labels_accessed=False)
    base_live=run/'live_preflight.json'
    if base_live.exists():
        revisions=sorted(run.glob('LIVE_PREFLIGHT_REVISION_*.json'))
        active=revisions[-1] if revisions else base_live
        prior=read(active)
        stable=('protocol_sha256','authorization_sha256','remaining_allocation_required','historical_ledger_hashes')
        if any(prior.get(k)!=live.get(k) for k in stable):
            raise ContractError('Refreshed live preflight changed authorization, protocol, allocation, or historical ledgers')
        number=len(revisions)+1
        live.update(revision=number,previous_receipt_sha256=file_hash(active))
        save(run/f'LIVE_PREFLIGHT_REVISION_{number:03d}.json',live)
    else:
        save(base_live,live)
    # Bind the added executor source to an append-only fidelity receipt revision.
    fidelity=read(run/'FIDELITY_RECEIPT.json')
    sources=dict(fidelity['source_hashes']); sources[str(Path(__file__).resolve())]=file_hash(Path(__file__))
    revisions=sorted(run.glob('FIDELITY_RECEIPT_REVISION_*.json'))
    number=len(revisions)+1
    active=revisions[-1] if revisions else run/'FIDELITY_RECEIPT.json'
    revision={**fidelity,'revision':number,'supersedes_receipt_sha256':file_hash(active),
        'source_hashes':sources,'protocol_sha256':file_hash(run/'protocol.json')}
    revision_path=run/f'FIDELITY_RECEIPT_REVISION_{number:03d}.json'
    write_once(revision_path,revision)
    budget=RunBudget(ROOT,run,auth_path)
    budget.authorize_fidelity(revision_path,run/'protocol.json')
    return protocol,budget,live

def _remaining_worst(protocol,entries,completed_slots):
    # Full no-dedup envelope for all still-missing logical slots.
    per_planner=(Decimal(prep.BYTE_LIMIT+8192)*Decimal(prep.INPUT_PRICE)+Decimal(prep.PLANNER_OUTPUT)*Decimal(prep.OUTPUT_PRICE))/Decimal(1000000)
    per_answer=(Decimal(prep.BYTE_LIMIT+8192)*Decimal(prep.INPUT_PRICE)+Decimal(prep.MAX_OUTPUT)*Decimal(prep.OUTPUT_PRICE))/Decimal(1000000)
    total=Decimal(0)
    for qid in protocol['question_ids']:
        for tag in (protocol['run_id']+'_planner',*(protocol['run_id']+'_'+a for a in prep.ARMS)):
            if (qid,tag) in completed_slots: continue
            total += per_planner if tag.endswith('_planner') else per_answer
    return total

def _finalize_checkpointed_answers(run,protocol,budget):
    """Freeze and score already checkpointed, authenticated responses without retrieval or calls."""
    if (run/'PREDICTION_FREEZE.json').exists():
        raise ContractError('Prediction freeze already exists; refusing to rescore or rewrite')
    prompt_artifact=read(run/'PROMPT_AND_EVIDENCE_LIVE.jsonl')
    prompt_rows=prompt_artifact.get('records',[])
    prompt={(x['question_id'],x['arm']):x for x in prompt_rows}
    expected={(q,a) for q in protocol['question_ids'] for a in prep.ARMS}
    if set(prompt)!=expected or len(prompt_rows)!=len(expected):
        raise ContractError('Frozen exact A/B/D/F request audit is incomplete or duplicated')
    entries=budget._read()['entries']; by_tag_q={(e['candidate'],e['question_id']):e for e in entries}
    records=[]
    for qid in protocol['question_ids']:
        checkpoint=run/'questions'/f'{qid}.json'
        if not checkpoint.is_file(): raise ContractError(f'Missing completed question checkpoint: {qid}')
        data=read(checkpoint)
        arms=data.get('arms',[])
        if data.get('question_id')!=qid or {r.get('arm') for r in arms}!=set(prep.ARMS) or len(arms)!=3:
            raise ContractError(f'Incomplete/duplicate frozen arm predictions: {qid}')
        for item in arms:
            arm=item['arm']; req=prompt[(qid,arm)]
            if item.get('request_sha256')!=req.get('request_sha256'):
                raise ContractError(f'Prediction/request hash mismatch: {qid}/{arm}')
            if item.get('physical_request'):
                entry=by_tag_q.get((protocol['run_id']+'_'+arm,qid))
                if not entry or entry.get('status')!='completed' or entry.get('request_hash')!=req['request_sha256']:
                    raise ContractError(f'Completed physical answer receipt missing/mismatched: {qid}/{arm}')
                response_path=budget.directory/f"response-{entry['number']:04d}.json"
                response=read(response_path); validate_replay_response(entry,response)
                raw=response['choices'][0]['message']['content']
                if item.get('response_id')!=response.get('id') or item.get('raw_response_sha256')!=sha(raw.encode()):
                    raise ContractError(f'Archived response identity differs from checkpoint: {qid}/{arm}')
            else:
                if not item.get('reused_response'):
                    raise ContractError(f'Unmarked nonphysical response slot: {qid}/{arm}')
                source=next((r for r in arms if r is not item and r.get('physical_request') and
                    r.get('request_sha256')==item.get('request_sha256')),None)
                if not source or source.get('response_id')!=item.get('response_id') or source.get('raw_response_sha256')!=item.get('raw_response_sha256'):
                    raise ContractError(f'Reused response lacks exact same-question request/response identity: {qid}/{arm}')
            records.append(item)
    if len(records)!=len(expected): raise ContractError('Prediction count does not equal frozen 3-arm cohort')
    raw=run/'RAW_PREDICTIONS.jsonl'
    expected_payload=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n' for x in records)
    if not raw.is_file() or raw.read_text(encoding='utf-8')!=expected_payload:
        raise ContractError('Append-only raw prediction archive differs from per-question checkpoints')
    freeze={'run_id':protocol['run_id'],'question_ids':protocol['question_ids'],'prediction_count':len(records),
        'arm_counts':{a:len(protocol['question_ids']) for a in prep.ARMS},
        'raw_predictions_sha256':file_hash(raw),'prompts_sha256':file_hash(run/'PROMPT_AND_EVIDENCE_LIVE.jsonl'),
        'labels_accessed':False,'frozen_at':datetime.now(timezone.utc).isoformat(),
        'archived_responses_reauthenticated':True}
    write_once(run/'PREDICTION_FREEZE.json',freeze)
    _score(run,protocol,records,freeze)
    _write_ledger(run,budget,read(run/'live_preflight.json'))
    physical=len(budget._read()['entries'])
    receipt={'status':'COMPLETED_AND_SCORED','run_id':protocol['run_id'],
        'protocol_sha256':file_hash(run/'protocol.json'),'cohort_sha256':file_hash(run/'FRESH_COHORT_MANIFEST.json'),
        'prediction_freeze_sha256':file_hash(run/'PREDICTION_FREEZE.json'),
        'raw_predictions_sha256':file_hash(raw),'physical_requests':physical,
        'new_confirmed_charges_usd':str(sum((money(e.get('actual_cost',0)) for e in entries if e['status']=='completed'),Decimal(0))),
        'proof_calls':0,'labels_accessed_after_freeze':True,'candidate_unchanged':file_hash(ROOT/'configs/inference/candidate.json')==protocol['candidate_sha256'],
        'scores':read(run/'OFFICIAL_SCORES.json')['scores']}
    write_once(run/'RUN_RECEIPT.json',receipt)
    return {'status':'COMPLETED_AND_SCORED','run_id':protocol['run_id'],'physical_requests':physical,
        'scores':receipt['scores'],'resumed_from_authenticated_checkpoints':True}

async def execute(run):
    run=Path(run).resolve(); protocol,budget,live=_auth_and_live_preflight(run)
    if file_hash(run/'FRESH_COHORT_MANIFEST.json')!=protocol['cohort_manifest_sha256']:
        raise ContractError('Frozen cohort hash changed')
    if len(list((run/'questions').glob('*.json'))) == len(protocol['question_ids']):
        return _finalize_checkpointed_answers(run,protocol,budget)
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from wattbot.native.ab_runner import configure_authenticated_jina_cache, authenticated_native_embedder
    configure_authenticated_jina_cache(ROOT)
    from wattbot.generation.openrouter_resume import WaferLimit
    from wattbot.native.kohaku_live import upstream, budgeted_chat_model, answer, NATIVE_ANSWER_CONTRACT_CLARITY_V1
    from wattbot.corpus.store import Corpus
    sys.path.insert(0,str(prep.REFERENCE/'src'))
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    import wattbot.native.multiarm as s8f
    import wattbot.native.offline_replay as s8d
    model_module=upstream(prep.REFERENCE); base_system=model_module.ANSWER_SYSTEM_PROMPT
    embedder=authenticated_native_embedder(ROOT)
    if embedder.dimension!=1024: raise ContractError('Jina/KVault dimension mismatch')
    tmp=run/'runtime_index_copy'
    tmp.mkdir(exist_ok=True); db=tmp/'native.db'
    if not db.exists(): shutil.copyfile(prep.INDEX/'native.db',db)
    if file_hash(db)!=protocol['index_sha256']['native_db']: raise ContractError('Runtime index copy hash mismatch')
    store=KVaultNodeStore(db,dimensions=1024)
    limits=WaferLimit(**protocol['limits'])
    current_q=['']; current_tag=[protocol['run_id']+'_planner']
    adapter=BudgetAdapter(budget,protocol,limits)
    planner_chat=budgeted_chat_model(adapter,limits,lambda:current_q[0],lambda:current_tag[0],
        max_retries=0,system_prompt=model_module.PLANNER_SYSTEM_PROMPT)
    answer_chat=budgeted_chat_model(adapter,limits,lambda:current_q[0],lambda:current_tag[0],
        max_retries=0,system_prompt=base_system)
    planner=model_module.LLMQueryPlanner(planner_chat,max_queries=3)
    pipe=RAGPipeline(store=store,embedder=embedder,chat_model=answer_chat,planner=planner,
        top_k=16,deduplicate_retrieval=True,rerank_strategy='frequency',parent_depth=1,
        child_depth=0,snippet_dedup='none',bm25_top_k=0)
    corpus=Corpus.load(ROOT); auth=s8d.SourceAuthenticator(corpus,ROOT)
    questions=[Question(q['id'],q['question'],q['answer_unit']) for q in read(run/'FRESH_COHORT_MANIFEST.json')['selected_questions']]
    plans=[]
    run_entries=budget._read()['entries']
    completed={(e['question_id'],e['candidate']) for e in run_entries if e['status']=='completed'}
    if budget.charged(budget._read())+_remaining_worst(protocol,run_entries,completed)>money(protocol['forecast']['required_working_cap']):
        raise ContractError('Full remaining worst-case schedule does not fit RunBudget before planner dispatch')
    for q in questions:
        path=run/'planner'/f'{q.id}.json'; path.parent.mkdir(exist_ok=True)
        current_q[0]=q.id; current_tag[0]=protocol['run_id']+'_planner'
        if path.exists():
            plan=read(path)
        else:
            adapter.begin(q.id,current_tag[0])
            raw_queries=await planner.plan(q.question)
            entry=adapter.calls[-1]
            response=read(budget.directory/f"response-{entry['number']:04d}.json")
            raw=response['choices'][0]['message']['content']
            queries=s8f.native_queries(raw,q.question)
            plan={'question_id':q.id,'question_sha256':sha(q.question.encode()),'queries':queries,
                'raw_response_sha256':sha(raw.encode()),'response_id':response.get('id'),
                'request_sha256':entry['request_hash'],'ledger_entry':entry['number'],'labels_read':False}
            save(path,plan)
        if plan.get('question_sha256')!=sha(q.question.encode()) or not plan.get('queries') or plan['queries'][0].strip()!=q.question.strip():
            raise ContractError(f'Planner output identity/question-preservation failure: {q.id}')
        plans.append(plan)
    freeze={'run_id':protocol['run_id'],'question_ids':protocol['question_ids'],
        'plans':plans,'plans_sha256':sha(json.dumps(plans,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()),
        'labels_read':False}
    write_once(run/'PLANNER_FREEZE.json',freeze)
    # Real planner queries are now fixed; rebuild all contexts with the same
    # Stage 8F D_P/F_P mechanisms and Stage 9 system contract.
    model_module.ANSWER_SYSTEM_PROMPT=base_system+'\n\nTask serialization contract: '+NATIVE_ANSWER_CONTRACT_CLARITY_V1
    fts=sqlite3.connect(f"file:{(prep.V13/'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro",uri=True)
    started=time.perf_counter()
    try:
        actual_context_dir=run/'actual_context_assembly'
        actual_context_dir.mkdir(exist_ok=True)
        contexts,stage8_records,traces=await s8f._build_contexts(actual_context_dir,protocol,questions,plans,ROOT,
            model_module,pipe,store,fts,corpus,auth,limits)
    finally: fts.close()
    retrieval_seconds=time.perf_counter()-started
    model_module.ANSWER_SYSTEM_PROMPT=base_system
    prompt_records=[]; request_reservations={}; exact_bodies={}
    for q in questions:
        by={r['arm']:r for r in stage8_records if r['question_id']==q.id}
        for arm,source_arm in (('B','A_native'),('BD','D_P'),('BF','F_P')):
            rec=by[source_arm]; retrieval=contexts[q.id][source_arm]
            system,prompt,context=__import__('wattbot.native.kohaku_live',fromlist=['render_native_prompt']).render_native_prompt(
                model_module,q,retrieval,task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1)
            body,reservation=limits.request({'model':prep.MODEL,'messages':[{'role':'system','content':system},
                {'role':'user','content':prompt}],'temperature':0,'reasoning':{'enabled':False},
                'max_tokens':prep.MAX_OUTPUT,'provider':{'max_price':{'request':'0'}}})
            nbytes=len(json.dumps(body).encode('utf-8'))
            if nbytes>prep.BYTE_LIMIT: raise ContractError(f'Exact serialized request over frozen byte limit: {q.id}/{arm}')
            if system!=base_system+'\n\nTask serialization contract: '+NATIVE_ANSWER_CONTRACT_CLARITY_V1:
                raise ContractError('Stage 9 system prompt differs across arms')
            reqhash=digest(body); exact_bodies[(q.id,arm)]=body
            request_reservations[(q.id,arm)]=reservation
            prompt_records.append({'question_id':q.id,'arm':arm,'system_sha256':sha(system.encode()),
                'user_sha256':sha(prompt.encode()),'context_sha256':sha(context.encode()),
                'evidence_sha256':s8f._context_hash(retrieval.snippets),'request_sha256':reqhash,
                'request_bytes':nbytes,'reserved_usd':str(reservation),'source_arm':source_arm,
                'table_relations_visible':[s.node_id for s in retrieval.snippets if
                    (s.metadata or {}).get('attachment_type') in ('verified_table_row_relation','verified_table_visual_subrow')],
                'node_ids':[s.node_id for s in retrieval.snippets]})
    unique={(r['question_id'],r['request_sha256']):r for r in prompt_records}
    answer_reserve=sum((money(r['reserved_usd']) for r in unique.values()),Decimal(0))
    entries=budget._read()['entries']; charged=budget.charged(budget._read())
    shared_budget=SharedBudget.for_workspace(ROOT)
    shared_now=money(shared_budget.receipt()['remaining_working_dollars'])
    from wattbot.native.campaign_phasewise import answer_phase_shared_capacity
    phase_capacity,_phase_capacity_detail=answer_phase_shared_capacity(
        run,answer_reserve,prompt_records,shared=shared_budget)
    if (charged+answer_reserve>money(protocol['forecast']['required_working_cap']) or
            charged+answer_reserve>money(protocol['forecast']['required_total_allocation']) or
            answer_reserve>phase_capacity):
        raise ContractError('Exact all-arm answer reservations exceed current run/shared budget')
    req_path=run/'REQUEST_SIZE_AUDIT_LIVE.csv'
    if not req_path.exists():
        with req_path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['question_id','arm','system_sha256','user_sha256','context_sha256','evidence_sha256','request_sha256','request_bytes','reserved_usd','source_arm','table_relations_visible']);w.writeheader()
            for r in prompt_records:w.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],list) else r[k] for k in w.fieldnames})
    from wattbot.native.campaign_phasewise import persist_rebuilt_prompt_schedule
    persist_rebuilt_prompt_schedule(run,{'records':prompt_records,'all_planners_frozen':True,
        'planner_queries_sha256':freeze['plans_sha256'],'exact_unique_answer_requests':len(unique),
        'answer_reservation_usd':str(answer_reserve),'retrieval_seconds':retrieval_seconds})
    write_once(run/'ANSWER_SCHEDULE_PREFLIGHT.json',{'question_count':len(questions),'logical_arm_slots':len(prompt_records),
        'unique_physical_answer_bodies':len(unique),'answer_reservation_usd':str(answer_reserve),
        'charged_planners_usd':str(charged),'projected_run_exposure_usd':str(charged+answer_reserve),
        'run_working_cap_usd':protocol['forecast']['required_working_cap'],
        'shared_headroom_usd':str(phase_capacity),
        'all_requests_under_byte_limit':True,
        'prompt_contract_identical':True,'labels_read':False})
    # q-major B, BD, BF schedule. Exact same-body requests reuse the first
    # authenticated response rather than creating a duplicate physical call.
    response_cache={}; prediction_records=[]
    for q in questions:
        checkpoint=run/'questions'/f'{q.id}.json'; checkpoint.parent.mkdir(exist_ok=True)
        if checkpoint.exists():
            saved=read(checkpoint)
            if saved.get('question_id')!=q.id: raise ContractError('Resume checkpoint question mismatch')
            prediction_records.extend(saved['arms']); continue
        arms=[]
        for arm,source_arm in (('B','A_native'),('BD','D_P'),('BF','F_P')):
            rec=next(r for r in prompt_records if r['question_id']==q.id and r['arm']==arm)
            key=(q.id,rec['request_sha256']); retrieval=contexts[q.id][source_arm]
            tag=protocol['run_id']+'_'+arm; current_q[0]=q.id; current_tag[0]=tag
            reused=key in response_cache
            if reused:
                response=response_cache[key]
                result=await answer(model_module,pipe,q,task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1,
                    retrieval_override=retrieval,raw_response_override=response['choices'][0]['message']['content'])
                call={'number':None,'tag':tag,'question_id':q.id,'request_hash':rec['request_sha256'],
                    'response_id':response.get('id'),'actual_cost':'0','usage':response.get('usage'),
                    'latency_seconds':0,'replayed':True}
            else:
                adapter.begin(q.id,tag)
                result=await answer(model_module,pipe,q,task_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1,
                    retrieval_override=retrieval)
                call=adapter.calls[-1]
                if call['request_hash']!=rec['request_sha256']:
                    raise ContractError(f'Actual wire request differed from frozen hash: {q.id}/{arm}')
                entry=next(e for e in budget._read()['entries'] if e['number']==call['number'])
                response=read(budget.directory/f"response-{entry['number']:04d}.json")
                response_cache[key]=response
            prediction=__import__('wattbot.native.answer_contract_runner',fromlist=['serialize_prediction']).serialize_prediction(q,result,'B')
            item={'question_id':q.id,'arm':arm,'prediction':prediction,'raw_response_sha256':sha(
                str(result.get('raw_response','')).encode()),'request_sha256':rec['request_sha256'],
                'evidence_sha256':rec['evidence_sha256'],'response_id':call['response_id'],
                'provider':prep.PROVIDER,'model':prep.MODEL,'physical_request':not reused,'reused_response':reused,
                'reused_from_request_sha256':rec['request_sha256'] if reused else None,
                'actual_cost_usd':call['actual_cost'],'usage':call['usage'],'latency_seconds':call['latency_seconds']}
            arms.append(item)
        save(checkpoint,{'question_id':q.id,'question':q.question,'answer_unit':q.answer_unit,
            'planner_queries':next(p['queries'] for p in plans if p['question_id']==q.id),
            'arms':arms,'labels_read':False})
        prediction_records.extend(arms)
        tmpfile=run/'RAW_PREDICTIONS.jsonl.tmp'
        tmpfile.write_text(''.join(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n' for x in prediction_records),encoding='utf-8')
        tmpfile.replace(run/'RAW_PREDICTIONS.jsonl')
    if len(prediction_records)!=len(questions)*3: raise ContractError('Native prediction set incomplete')
    raw=run/'RAW_PREDICTIONS.jsonl'
    freeze={'run_id':protocol['run_id'],'question_ids':protocol['question_ids'],'prediction_count':len(prediction_records),
        'arm_counts':{a:len(questions) for a in prep.ARMS},'raw_predictions_sha256':file_hash(raw),
        'prompts_sha256':file_hash(run/'PROMPT_AND_EVIDENCE_LIVE.jsonl'),'labels_accessed':False,
        'frozen_at':datetime.now(timezone.utc).isoformat()}
    write_once(run/'PREDICTION_FREEZE.json',freeze)
    _score(run,protocol,prediction_records,freeze)
    _write_ledger(run,budget,live)
    return {'status':'COMPLETED_AND_SCORED','run_id':protocol['run_id'],
        'physical_requests':len(budget._read()['entries']),'scores':read(run/'OFFICIAL_SCORES.json')['scores']}

def _score(run,protocol,predictions,freeze):
    if file_hash(ROOT/'Score.py')!=protocol['scorer_sha256']: raise ContractError('Official scorer hash changed')
    spec=importlib.util.spec_from_file_location('stage9_bdbf_official_score',ROOT/'Score.py')
    scorer=importlib.util.module_from_spec(spec); spec.loader.exec_module(scorer)
    import pandas as pd
    labels=pd.read_csv(ROOT/'data/raw/train_QA.csv',dtype=str)
    labels=labels[labels.id.isin(protocol['question_ids'])].copy()
    if len(labels)!=len(protocol['question_ids']): raise ContractError('Development scoring subset incomplete')
    # This is the first access to labels in this run, after full prediction freeze.
    scores={}; frames={}
    for arm in prep.ARMS:
        rows=[]
        for p in predictions:
            if p['arm']!=arm: continue
            sub=p['prediction']['submission']; blank=str(sub.get('answer_value','')).strip().casefold()=='is_blank'
            rows.append({'id':p['question_id'],'answer_value':sub.get('answer_value'),'answer_unit':sub.get('answer_unit'),
                'ref_id':sub.get('ref_id'),'explanation':sub.get('explanation') or 'Native Kohaku answer',
                'ref_url':'is_blank' if blank else '', 'supporting_materials':'is_blank' if blank else ''})
        frame=pd.DataFrame(rows); frames[arm]=frame
        official=scorer.score(labels.copy(),frame.copy(),'id',verbose=False)
        y=labels.set_index('id'); p=frame.set_index('id'); bits=[]; prf=[]
        for qid in protocol['question_ids']:
            bits.append(scorer.row_bits(y.loc[qid],p.loc[qid])); prf.append(scorer.ref_prf(y.loc[qid]['ref_id'],p.loc[qid]['ref_id']))
        scores[arm]={'official_score':official,'correct':sum(bool(b['val']) for b in bits),
            'accuracy':sum(bool(b['val']) for b in bits)/len(bits),
            'citation_precision':sum(x[0] for x in prf)/len(prf),'citation_recall':sum(x[1] for x in prf)/len(prf),
            'citation_f1':sum(x[2] for x in prf)/len(prf),
            'false_abstentions':sum(scorer.is_blank(p.loc[q]['answer_value']) and not scorer.is_blank(y.loc[q]['answer_value']) for q in protocol['question_ids']),
            'incorrect_nonblank':sum(not scorer.is_blank(p.loc[q]['answer_value']) and not bool(scorer.row_bits(y.loc[q],p.loc[q])['val']) for q in protocol['question_ids'])}
    pairs=[]; y=labels.set_index('id')
    for qid in protocol['question_ids']:
        rows={'question_id':qid}
        vals={}
        for arm in prep.ARMS:
            frame=frames[arm].set_index('id'); row=frame.loc[qid]; bits=scorer.row_bits(y.loc[qid],row); prf=scorer.ref_prf(y.loc[qid]['ref_id'],row['ref_id'])
            vals[arm]=(.75*float(bits['val'])+.20*float(bits['ref'])+.05*float(bits['na']))
            rows.update({f'{arm}_answer':row['answer_value'],f'{arm}_citations':row['ref_id'],
                f'{arm}_correct':bool(bits['val']),f'{arm}_citation_f1':prf[2],f'{arm}_official_row_score':vals[arm]})
        rows['ground_truth']=y.loc[qid]['answer_value']
        for left,right in (('B','BD'),('BD','BF'),('B','BF')):
            rows[f'{left}_vs_{right}']='LEFT_WIN' if vals[left]>vals[right] else ('RIGHT_WIN' if vals[right]>vals[left] else 'TIE')
        pairs.append(rows)
    pd.DataFrame(pairs).to_csv(run/'PAIRED_COMPARISON.csv',index=False,encoding='utf-8-sig')
    for arm,frame in frames.items(): frame.to_csv(run/f'PREDICTIONS_{arm}.csv',index=False,encoding='utf-8-sig')
    write_once(run/'OFFICIAL_SCORES.json',{'scorer_sha256':file_hash(ROOT/'Score.py'),
        'prediction_freeze_sha256':file_hash(run/'PREDICTION_FREEZE.json'),
        'question_ids':protocol['question_ids'],'labels_read_after_prediction_freeze':True,
        'scores':scores,'paired':pairs})

def _write_ledger(run,budget,live):
    rows=[e for e in budget._read()['entries'] if e['candidate'].startswith(read(run/'protocol.json')['run_id']+'_')]
    receipt={'run_budget':budget.receipt(),'live_preflight_sha256':file_hash(run/'live_preflight.json'),
        'physical_attempts':rows,'actual_confirmed_charges_usd':str(sum((money(e.get('actual_cost',0)) for e in rows if e['status']=='completed'),Decimal(0))),
        'unresolved_exposure_usd':str(sum((max(money(e['reservation_dollars']),money(e.get('actual_cost',0))) for e in rows if e['status']!='completed'),Decimal(0))),
        'old_timeout_reservations_preserved':True}
    write_once(run/'BUDGET_LEDGER.json',receipt)

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['execute']);p.add_argument('--run-dir',required=True,type=Path);a=p.parse_args()
    print(json.dumps(asyncio.run(execute(a.run_dir)),indent=2))
if __name__=='__main__':
    try: main()
    except Exception as e: print(f'{type(e).__name__}: {e}',file=sys.stderr);raise SystemExit(2)
