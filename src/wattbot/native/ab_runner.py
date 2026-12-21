"""Bounded A_native vs D_P holdout runner; no retries or proof calls."""
from __future__ import annotations

import asyncio, csv, hashlib, json, os, shutil, sqlite3, sys, tempfile, time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'repro/stage8d'))

from wattbot.generation.api_budget import SharedBudget, money
from wattbot.common import file_hash
from wattbot.contracts import ContractError, Question
from wattbot.storage import save
from wattbot.generation.api_budget import validate_replay_response

JINA_REFERENCE_RUN = 'outputs/research/strong_native_kohaku/run_20261120T100507Z_a96987b5de'
JINA_MODULE_REVISION = 'bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3'
JINA_REVISION = 'ab036b023d30b4d1138c4c3bfa9f0c445ab455d6'


def _relocated(recorded, run):
    """Map a receipt path recorded on another host (e.g. ``E:\\...\\<run>\\x``) into this workspace's ``run``.

    Portability only: an existing recorded path is used unchanged (original Windows behaviour); otherwise the
    suffix after the reference run directory name is resolved under ``run``. Callers still hash-verify the file.
    """
    path = Path(recorded)
    if (os.name == 'nt' or '\\' not in str(recorded)) and path.is_file():
        return path
    parts = str(recorded).replace('\\', '/').split('/')
    if run.name in parts:
        return run.joinpath(*parts[parts.index(run.name) + 1:])
    return path


def verified_jina_materialization(root):
    """Resolve the previously hash-verified, offline Jina materialization.

    The exported Windows HF snapshot contains regular files whose contents are
    relative blob pointers. Transformers must receive the authenticated
    materialized snapshot/cache from the prior verified local run instead.
    This only reads and hashes existing files; it never downloads or rewrites.
    """
    root = Path(root).resolve()
    run = root / JINA_REFERENCE_RUN
    material_path = run / 'runtime3_cache/MATERIALIZATION.json'
    provenance_path = run / 'deliverables/DYNAMIC_MODULE_PROVENANCE.json'
    material = json.loads(material_path.read_text(encoding='utf-8-sig'))
    provenance = json.loads(provenance_path.read_text(encoding='utf-8-sig'))
    if (file_hash(material_path) != provenance.get('materialization_manifest_sha256') or
            provenance.get('dynamic_module_hash_mismatches') != 0 or
            provenance.get('dynamic_module_hash_matches') != 10 or
            provenance.get('dynamic_module_file_count') != 10):
        raise ContractError('Pinned Jina materialization receipt failed authentication')
    if JINA_MODULE_REVISION not in provenance.get('dynamic_module_cache_path', ''):
        raise ContractError('Pinned Jina dependency revision differs from authenticated module cache')
    if (material.get('snapshot_file_count') != 10 or
            provenance.get('source_copy_mismatches') != 0 or
            provenance.get('verified_source_and_copy_files') != 35):
        raise ContractError('Pinned Jina snapshot materialization is incomplete')
    for item in material.get('records', []):
        copied = _relocated(item['copy_path'], run)
        if not copied.is_file() or file_hash(copied) != item.get('copy_sha256'):
            raise ContractError('Pinned local Jina materialized file hash mismatch: ' + copied.name)
    for item in provenance.get('dynamic_modules', []):
        path = _relocated(item['module_cache_path'], run)
        if not path.is_file() or file_hash(path) != item.get('sha256') or item.get('matches_verified_copy') is not True:
            raise ContractError('Pinned Jina dynamic source hash mismatch: ' + path.name)
    snapshot = run / 'runtime3_cache/local_model_snapshot'
    runtime_cache = run / 'runtime3_cache/model_runtime_cache'
    config = json.loads((snapshot / 'config.json').read_text(encoding='utf-8'))
    if config.get('hidden_size') != 1024:
        raise ContractError('Pinned local Jina snapshot dimension mismatch')
    return snapshot, runtime_cache


def authenticated_native_embedder(root):
    from functools import partial
    from kohakurag.embeddings import JinaEmbeddingModel
    import torch
    snapshot, runtime_cache = verified_jina_materialization(root)
    # Use the hash-verified local snapshot and module cache from the prior
    # authenticated run. Keep all Hub/Transformers operations offline.
    os.environ.update({'HF_HOME': str(runtime_cache), 'HF_HUB_CACHE': str(runtime_cache / 'hub'),
        'HF_MODULES_CACHE': str(runtime_cache / 'modules'), 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'HF_DATASETS_OFFLINE': '1'})
    torch.set_num_threads(4)
    model = JinaEmbeddingModel(model_name=str(snapshot), device='cpu')
    model._ensure_model()
    model._model.encode = partial(model._model.encode, batch_size=8)
    if model.dimension != 1024:
        raise ContractError('Pinned Jina output dimension differs from KVault')
    return model


def configure_authenticated_jina_cache(root):
    """Set the previously verified local cache before Transformers imports."""
    snapshot, runtime_cache = verified_jina_materialization(root)
    os.environ.update({'HF_HOME': str(runtime_cache), 'HF_HUB_CACHE': str(runtime_cache / 'hub'),
        'HF_MODULES_CACHE': str(runtime_cache / 'modules'), 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'HF_DATASETS_OFFLINE': '1'})
    return snapshot, runtime_cache

class NativeADBudget(SharedBudget):
    """Canonical global ledger plus this run's $1 / 27-request ceiling."""
    def __init__(self, root, protocol_path, ack_path, fidelity_path, writer_path):
        root = Path(root).resolve()
        base = SharedBudget.for_workspace(root)
        super().__init__(base.directory, cap=base.cap, max_calls=base.max_calls,
                         workspace_root=root)
        self.run_id = json.loads(Path(protocol_path).read_text())['run_id']
        self.allowed = {self.run_id + suffix for suffix in ('_planner','_A_native','_D_P')}
        self.task_cap = money('1.00')
        self.task_calls = 27
        self.authorize_unverified_timeout_acknowledgment(ack_path)
        self.authorize_single_writer(writer_path)
        self.authorize_fidelity(fidelity_path, protocol_path)
        writer = json.loads(Path(writer_path).read_text(encoding='utf-8'))
        if writer.get('run_id') != self.run_id:
            raise ContractError('Single-writer receipt is not bound to this immutable run')

    def _validate_reservation(self, data, candidate, question_id, reserve):
        rows = [e for e in data['entries'] if e.get('candidate','').startswith(self.run_id+'_')]
        if candidate not in self.allowed or len(rows) >= self.task_calls:
            raise ContractError('A/D run candidate or physical request ceiling rejected')
        if any(e.get('candidate') == candidate and e.get('question_id') == question_id for e in rows):
            raise ContractError('A/D request already exists; retries are not authorized')
        exposure = sum((money(e.get('actual_cost',0)) if e.get('status') == 'completed'
                        else max(money(e['reservation_dollars']),money(e.get('actual_cost',0)))
                        for e in rows), Decimal(0))
        if exposure + reserve > self.task_cap:
            raise ContractError('A/D incremental $1.00 hard cap would be exceeded')


def write_jsonl(path, rows):
    temp = path.with_suffix(path.suffix+'.tmp')
    temp.write_text(''.join(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n' for x in rows),encoding='utf-8')
    temp.replace(path)

def question_rows(root, protocol):
    source = root/'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19/PROPOSED_NATIVE_AB_COHORT.json'
    selected = root/'outputs/research/native_ab_a_vs_d/run_20261121T191458Z_65a5586f/SELECTED_COHORT.json'
    rows = json.loads(source.read_text(encoding='utf-8'))['questions']
    by_id = {r['id']:r for r in rows}
    ids = json.loads(selected.read_text(encoding='utf-8'))['question_ids']
    if ids != protocol['question_ids']:
        raise ContractError('Frozen nine-question identity changed')
    out=[]
    for qid in ids:
        r=by_id.get(qid)
        if not r or set(r) != {'id','question','answer_unit'}:
            raise ContractError('Question-only holdout record missing or contains unexpected fields')
        out.append(Question(r['id'],r['question'],r['answer_unit']))
    return out

def completed_response(budget, candidate, qid):
    rows=[e for e in budget._read()['entries'] if e.get('candidate')==candidate and e.get('question_id')==qid]
    if len(rows)>1: raise ContractError('Duplicate physical request journal rows; stop')
    if not rows: return None
    entry=rows[0]
    if entry.get('status')!='completed': raise ContractError('Prior request is failed/uncertain; no retry')
    response_path=budget.directory/f"response-{entry['number']:04d}.json"
    if not response_path.is_file(): raise ContractError('Completed request response archive missing; no retry')
    response=json.loads(response_path.read_text(encoding='utf-8'))
    validate_replay_response(entry,response)
    return response

def queries_from_response(raw, question, max_queries=3):
    import re
    base=[question.strip()]
    try:
        data=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
        extra=[str(x).strip() for x in data.get('queries',[]) or [] if str(x).strip()]
    except Exception: extra=[]
    seen={x.lower() for x in base if x}
    for item in extra:
        if item.lower() not in seen:
            base.append(item);seen.add(item.lower())
            if len(base)>=max_queries:break
    if len(base)==1:
        reformulation=question.strip().split('?',1)[0].strip()
        if reformulation and reformulation.lower() not in seen:base.append(reformulation)
    return base

async def execute(run_dir: Path):
    from wattbot.native.production_run import configure_native_environment
    root=ROOT
    env=configure_native_environment(root)
    jina_snapshot,jina_cache=configure_authenticated_jina_cache(root)
    # Import provider/retrieval modules only after the authenticated offline
    # Hub and dynamic-module caches are fixed for this process.
    from wattbot.generation.openrouter_resume import load_openrouter, WaferLimit
    from wattbot.native.submission_run import free_get, current_worker_check
    from wattbot.corpus.store import Corpus
    from wattbot.native.kohaku_live import upstream, budgeted_chat_model, answer, render_native_prompt
    from wattbot.retrieval import dense_preserving as hybrid
    import wattbot.native.offline_replay as s8d
    protocol_path=run_dir/'EXPERIMENT_PROTOCOL.json'
    protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
    load_openrouter(root); current_worker_check()
    # Mandatory live GETs; no activity query and no provider POST in this block.
    account=free_get('https://openrouter.ai/api/v1/key',True)['data']
    credits=free_get('https://openrouter.ai/api/v1/credits',True)['data']
    model=protocol['model_route']['model']
    if model != 'deepseek/deepseek-v4.1-flash-1017' or protocol['model_route'].get('provider') != 'Wafer':
        raise ContractError('Frozen A/D model/provider route changed')
    endpoints=free_get('https://openrouter.ai/api/v1/models/'+model+'/endpoints')['data']['endpoints']
    limit=WaferLimit(**protocol['model_route']['answer_limits'])
    planner_limit=WaferLimit(**protocol['model_route']['planner_limits'])
    eligible=[e for e in endpoints if e.get('provider_name')=='Wafer' and e.get('status')==0
        and e.get('context_length',0)>=limit.context_tokens
        and e.get('max_completion_tokens',0)>=limit.max_output_tokens
        and Decimal(e['pricing']['prompt'])*1000000<=money(limit.input_per_million)
        and Decimal(e['pricing']['completion'])*1000000<=money(limit.output_per_million)
        and Decimal(e['pricing'].get('request','0'))==0]
    if not eligible: raise ContractError('Current model/Wafer pricing or context violates frozen limits')
    available=Decimal(str(credits['total_credits']))-Decimal(str(credits['total_usage']))
    budget=NativeADBudget(root,protocol_path,run_dir/'TIMEOUT_EXCEPTION_ACK.json',
        run_dir/'FIDELITY_RECEIPT.json',run_dir/'SINGLE_WRITER_RECEIPT.json')
    global_before=budget.receipt()
    if available < Decimal(protocol['budget']['worst_case_usd']):
        raise ContractError('OpenRouter account credit is below frozen worst-case exposure')
    from wattbot.storage import save
    selected_route=eligible[0]
    save(run_dir/'LIVE_PREFLIGHT.json',{'run_id':protocol['run_id'],'checked_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'model':model,'provider':'Wafer','endpoint':'https://openrouter.ai/api/v1','eligible_endpoint':{
            k:selected_route.get(k) for k in ('provider_name','name','status','context_length','max_completion_tokens','pricing')},
        'eligible_wafer_endpoint_count':len(eligible),'pricing_ceilings_usd_per_million':{
            'input':limit.input_per_million,'output':limit.output_per_million},
        'account_key_limit_remaining_usd':account.get('limit_remaining'),'account_usage_usd':account.get('usage'),
        'account_credits_total_usd':credits.get('total_credits'),'account_credits_used_usd':credits.get('total_usage'),
        'account_credits_available_usd':str(available),'shared_budget_before':global_before,
        'experiment_worst_case_usd':protocol['budget']['worst_case_usd'],
        'physical_request_ceiling':protocol['budget']['physical_request_limit'],
        'timeout_acknowledgment_sha256':file_hash(run_dir/'TIMEOUT_EXCEPTION_ACK.json'),
        'single_writer_hostname':os.environ.get('COMPUTERNAME'),'labels_accessed':False})
    questions=question_rows(root,protocol)
    reference=Path(protocol['reference']); index=Path(protocol['index'])
    if file_hash(index/'native.db') != protocol['native_db_sha256'] or file_hash(index/'manifest.json') != protocol['native_manifest_sha256']:
        raise ContractError('Canonical index identity changed')
    sidecar_dir=Path(protocol['bm25_sidecar_dir'])
    if file_hash(sidecar_dir/'authenticated_kohaku_nodes_fts5.sqlite') != protocol['bm25_sidecar_sha256']:
        raise ContractError('Authenticated BM25 sidecar file hash changed')
    sidecar_manifest=json.loads((sidecar_dir/'BM25_SIDECAR_MANIFEST.json').read_text())
    if sidecar_manifest['native_db_sha256'] != protocol['native_db_sha256'] or sidecar_manifest['native_manifest_sha256'] != protocol['native_manifest_sha256']:
        raise ContractError('Authenticated BM25 sidecar/index identity mismatch')
    corpus=Corpus.load(root)
    auth=s8d.SourceAuthenticator(corpus,root)
    # Verify source files before first paid planner call.
    for doc_id,record in corpus.documents.items():
        pdf=root/'data/papers'/f'{doc_id}.pdf'
        if file_hash(pdf) != record.get('source_sha256'):
            raise ContractError('Pinned corpus PDF hash mismatch: '+doc_id)
    module=upstream(reference)
    embedder=authenticated_native_embedder(root)
    if embedder.dimension != 1024: raise ContractError('Jina output dimension differs from pinned KVault')
    # Put the disposable safety copy on the workspace volume: the system temp
    # volume may be nearly full while this pinned index fits on the data drive.
    tmp=Path(tempfile.mkdtemp(prefix='wattbot-native-ad-',dir=run_dir))
    shutil.copyfile(index/'native.db',tmp/'native.db')
    if file_hash(tmp/'native.db') != protocol['native_db_sha256']:
        raise ContractError('Temporary read-only KVault copy hash mismatch')
    from kohakurag.datastore import KVaultNodeStore, matches_to_snippets
    from kohakurag.pipeline import RAGPipeline
    store=KVaultNodeStore(tmp/'native.db',dimensions=embedder.dimension)
    planner_chat=budgeted_chat_model(budget,planner_limit,lambda: current_q[0],
        protocol['run_id']+'_planner',max_retries=0,system_prompt=module.PLANNER_SYSTEM_PROMPT)
    answer_chat=budgeted_chat_model(budget,limit,lambda: current_q[0],
        lambda: current_arm[0],max_retries=0,system_prompt=module.ANSWER_SYSTEM_PROMPT)
    current_q=[''];current_arm=[protocol['run_id']+'_A_native']
    planner=module.LLMQueryPlanner(planner_chat,max_queries=3)
    pipe=RAGPipeline(store=store,embedder=embedder,chat_model=answer_chat,planner=planner,
        top_k=16,deduplicate_retrieval=True,rerank_strategy='frequency',parent_depth=1,
        child_depth=0,snippet_dedup='none',bm25_top_k=0)
    fts=sqlite3.connect(f"file:{(sidecar_dir/'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro",uri=True)
    # One planner request per question; persist before retrieval and reuse on resume.
    plans=[]
    for q in questions:
        current_q[0]=q.id
        path=run_dir/'planner'/f'{q.id}.json'
        if path.exists():
            plan=json.loads(path.read_text());
            if plan.get('question_sha256') != hashlib.sha256(q.question.encode()).hexdigest(): raise ContractError('Frozen planner checkpoint input changed')
        else:
            old_response=completed_response(budget,protocol['run_id']+'_planner',q.id)
            if old_response is not None:
                raw=old_response['choices'][0]['message']['content']
                queries=queries_from_response(raw,q.question)
            else:
                queries=list(await planner.plan(q.question))
                old_response=completed_response(budget,protocol['run_id']+'_planner',q.id)
                if old_response is None: raise ContractError('Planner response completed without durable ledger record')
                raw=old_response['choices'][0]['message']['content']
            plan={'question_id':q.id,'question_sha256':hashlib.sha256(q.question.encode()).hexdigest(),'queries':queries,
                  'raw_response_sha256':hashlib.sha256(raw.encode()).hexdigest(),'response_id':old_response.get('id')}
            path.parent.mkdir(parents=True,exist_ok=True);save(path,plan)
        if not plan['queries'] or plan['queries'][0].strip()!=q.question.strip(): raise ContractError('Planner output lost original question')
        plans.append(plan)
    # Retrieval and prompt assembly uses only frozen query lists; both arms share them.
    from kohakurag.types import RetrievalMatch
    prompt_records=[]; contexts={}
    for q,plan in zip(questions,plans):
        current_q[0]=q.id
        class FrozenPlanner:
            async def plan(self,_): return list(plan['queries'])
        pipe._planner=FrozenPlanner()
        dense=await pipe.retrieve(q.question)
        for m in dense.matches: auth.match(m)
        lexical_by_query=[]
        for query in plan['queries']:
            hits=s8d.search_sidecar(fts,store,query,limit=16)
            for hit in hits: auth.match(hit)
            lexical_by_query.append(hits)
        lexical=hybrid.aggregate_query_rankings(lexical_by_query)
        union,additions=hybrid.dense_preserving_union(dense.matches,lexical,candidate_budget=128)
        completion=await s8d.completion_matches(dense.matches,store,auth,cap=8)
        dense_snips=list(dense.snippets)
        add_snips=await matches_to_snippets(additions,store,parent_depth=1,child_depth=0,dedup='none') if additions else []
        comp_snips=await matches_to_snippets(completion,store,parent_depth=1,child_depth=0,dedup='none') if completion else []
        seen={s.node_id for s in dense_snips}
        d_proposed=dense_snips+[s for s in add_snips if s.node_id not in seen and not seen.add(s.node_id)]
        seen={s.node_id for s in d_proposed}
        d_proposed += [s for s in comp_snips if s.node_id not in seen and not seen.add(s.node_id)]
        a_system,a_prompt,_=render_native_prompt(module,q,SimpleNamespace(question=q.question,snippets=dense_snips,matches=dense.matches))
        d_pack,omitted,d_system,d_prompt,_=s8d.fit_snippets(module,q,d_proposed,limit,must_preserve=dense_snips)
        if a_system != d_system: raise ContractError('Native A/D system prompt mismatch')
        contexts[q.id]={'A':SimpleNamespace(question=q.question,snippets=dense_snips,matches=dense.matches),
                        'D':SimpleNamespace(question=q.question,snippets=d_pack,matches=union+completion)}
        for arm,prompt,snips in [('A_native',a_prompt,dense_snips),('D_P',d_prompt,d_pack)]:
            body,reserve=limit.request({'model':limit.model,'messages':[{'role':'system','content':a_system},{'role':'user','content':prompt}],
                'max_tokens':limit.max_output_tokens,'temperature':0,'reasoning':{'enabled':False},'provider':{'only':['wafer'],'max_price':{'request':'0'}}})
            if len(json.dumps(body,ensure_ascii=False).encode())>limit.max_request_bytes: raise ContractError('Serialized A/D request exceeds byte limit')
            prompt_records.append({'question_id':q.id,'arm':arm,'queries':plan['queries'],
                'prompt':prompt,'system':a_system,'prompt_sha256':hashlib.sha256((a_system+prompt).encode()).hexdigest(),
                'context_sha256':hashlib.sha256(json.dumps([{'node_id':s.node_id,'text':s.text,'metadata':s.metadata} for s in snips],ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
                'node_ids':[s.node_id for s in snips],'request_bytes':len(json.dumps(body,ensure_ascii=False).encode()),
                'reserved_usd':str(reserve),'omitted_supplemental_ids':omitted if arm=='D_P' else []})
    write_jsonl(run_dir/'PROMPT_AND_EVIDENCE.jsonl',prompt_records)
    # Reserve-check the complete answer schedule before the first answer POST.
    answer_reserve=sum((Decimal(r['reserved_usd']) for r in prompt_records),Decimal(0))
    shared=budget.receipt()
    task_rows=[e for e in budget._read()['entries'] if e.get('candidate','').startswith(protocol['run_id']+'_')]
    planner_actual=sum((money(e.get('actual_cost',0)) if e.get('status')=='completed'
                        else max(money(e['reservation_dollars']),money(e.get('actual_cost',0)))
                        for e in task_rows),Decimal(0))
    if Decimal(shared['charged_dollars'])+answer_reserve > money(shared['working_cap']): raise ContractError('Global remaining budget insufficient for complete A/D answers')
    if planner_actual+answer_reserve > Decimal('1.00'): raise ContractError('Run-specific $1 cap insufficient for complete answer schedule')
    # Same generation contract; completed checkpoints are immutable and reused on resume.
    from wattbot.native.kohaku_live import answer as native_answer
    raw_rows=[]
    for q in questions:
        for arm,key in (('A_native','A'),('D_P','D')):
            current_q[0]=q.id;current_arm[0]=protocol['run_id']+'_'+arm
            outpath=run_dir/'predictions'/f'{q.id}_{arm}.json'
            if outpath.exists():
                record=json.loads(outpath.read_text())
                if record.get('prompt_sha256') != next(r['prompt_sha256'] for r in prompt_records if r['question_id']==q.id and r['arm']==arm):
                    raise ContractError('Frozen answer checkpoint prompt differs; no reuse')
                raw_rows.append(record);continue
            prior=completed_response(budget,protocol['run_id']+'_'+arm,q.id)
            if prior is None:
                result=await native_answer(module,pipe,q,retrieval_override=contexts[q.id][key])
            else:
                raw=prior['choices'][0]['message']['content']
                result=await native_answer(module,pipe,q,retrieval_override=contexts[q.id][key],raw_response_override=raw)
            record={'question_id':q.id,'arm':arm,'prediction':result,'prompt_sha256':next(r['prompt_sha256'] for r in prompt_records if r['question_id']==q.id and r['arm']==arm),'frozen_utc':time.time()}
            outpath.parent.mkdir(parents=True,exist_ok=True);save(outpath,record);raw_rows.append(record)
    write_jsonl(run_dir/'RAW_PREDICTIONS.jsonl',raw_rows)
    freeze={'question_ids':[q.id for q in questions],'prediction_count':len(raw_rows),'sha256':file_hash(run_dir/'RAW_PREDICTIONS.jsonl'),
        'prompt_sha256':file_hash(run_dir/'PROMPT_AND_EVIDENCE.jsonl'),'labels_accessed':False}
    save(run_dir/'PREDICTION_FREEZE.json',freeze)
    # Labels are first opened after immutable prediction freeze.
    import pandas as pd, importlib.util
    score_path=root/'Score.py'; spec=importlib.util.spec_from_file_location('wattbot_official_score',score_path)
    scorer=importlib.util.module_from_spec(spec);spec.loader.exec_module(scorer)
    solutions=pd.read_csv(root/'data/raw/train_QA.csv',dtype=str)
    solutions=solutions[solutions['id'].isin(protocol['question_ids'])].copy()
    if set(solutions['id'])!=set(protocol['question_ids']) or len(solutions)!=len(protocol['question_ids']):
        raise ContractError('Authorized development label subset is incomplete or duplicated')
    arm_submissions={}
    for arm in ('A_native','D_P'):
        rows=[]
        for item in raw_rows:
            if item['arm']!=arm:continue
            sub=item['prediction']['submission']
            value=sub['answer_value']; refs=sub['ref_id']
            abstain=str(value).strip().lower()=='is_blank'
            rows.append({'id':item['question_id'],'answer_value':value,'answer_unit':sub['answer_unit'],
                'ref_id':refs,'explanation':sub.get('explanation') or 'Native Kohaku answer',
                'ref_url':'is_blank' if abstain else '', 'supporting_materials':'is_blank' if abstain else ''})
        frame=pd.DataFrame(rows)
        arm_submissions[arm]=frame
        frame.to_csv(run_dir/f'NATIVE_PREDICTIONS_{arm}.csv',index=False,encoding='utf-8-sig')
    reports={}; paired=[]
    sols=solutions.set_index('id')
    for arm,frame in arm_submissions.items():
        official=scorer.score(solutions.copy(),frame.copy(),'id',verbose=False)
        subidx=frame.set_index('id'); bits=[]; prs=[]
        for qid in protocol['question_ids']:
            b=scorer.row_bits(sols.loc[qid],subidx.loc[qid]); p,r,f=scorer.ref_prf(sols.loc[qid]['ref_id'],subidx.loc[qid]['ref_id'])
            bits.append((qid,b));prs.append((p,r,f))
        reports[arm]={'official_score':official,'accuracy':sum(bool(b['val']) for _,b in bits)/len(bits),
            'correct':sum(bool(b['val']) for _,b in bits),'citation_precision':sum(x[0] for x in prs)/len(prs),
            'citation_recall':sum(x[1] for x in prs)/len(prs),'citation_f1':sum(x[2] for x in prs)/len(prs),
            'na_component':sum(float(b['na']) for _,b in bits)/len(bits),
            'false_abstentions':sum(scorer.is_blank(subidx.loc[qid]['answer_value']) and not scorer.is_blank(sols.loc[qid]['answer_value']) for qid in protocol['question_ids']),
            'incorrect_nonblank':sum(not scorer.is_blank(subidx.loc[qid]['answer_value']) and not bool(next(b['val'] for i,b in bits if i==qid)) for qid in protocol['question_ids'])}
        reports[arm]['row_bits']={qid:b for qid,b in bits}
    for qid in protocol['question_ids']:
        a=reports['A_native']['row_bits'][qid];d=reports['D_P']['row_bits'][qid]
        pa=arm_submissions['A_native'].set_index('id').loc[qid];pd_=arm_submissions['D_P'].set_index('id').loc[qid]
        a_f=scorer.ref_prf(sols.loc[qid]['ref_id'],pa['ref_id'])[2];d_f=scorer.ref_prf(sols.loc[qid]['ref_id'],pd_['ref_id'])[2]
        paired.append({'question_id':qid,'ground_truth':sols.loc[qid]['answer_value'],'A_answer':pa['answer_value'],'D_answer':pd_['answer_value'],
            'A_correct':bool(a['val']),'D_correct':bool(d['val']),'A_citation_f1':a_f,'D_citation_f1':d_f,
            'A_row_score':.75*float(a['val'])+.2*float(a['ref'])+.05*float(a['na']),
            'D_row_score':.75*float(d['val'])+.2*float(d['ref'])+.05*float(d['na'])})
    pd.DataFrame([{k:v for k,v in x.items() if k!='ground_truth'} for x in paired]).to_csv(run_dir/'PAIRED_SCORES.csv',index=False,encoding='utf-8-sig')
    save(run_dir/'OFFICIAL_SCORE.json',{'scorer_sha256':file_hash(score_path),'question_ids':protocol['question_ids'],
        'scores':{k:{kk:vv for kk,vv in v.items() if kk!='row_bits'} for k,v in reports.items()},'labels_read_after_freeze':True,
        'prediction_freeze_sha256':file_hash(run_dir/'PREDICTION_FREEZE.json')})
    # Release SQLite handles and remove only this run's disposable index copy.
    from wattbot.native.submission_run import close_native_store
    fts.close()
    close_native_store(SimpleNamespace(store=store))
    if tmp.resolve().parent != run_dir.resolve() or not tmp.name.startswith('wattbot-native-ad-'):
        raise ContractError('Refusing to remove a path outside this run-owned temporary index directory')
    shutil.rmtree(tmp)
    return {'run_id':protocol['run_id'],'status':'COMPLETED_AND_SCORED','freeze':freeze,
        'scores':{k:{kk:vv for kk,vv in v.items() if kk!='row_bits'} for k,v in reports.items()},
        'budget':budget.receipt(),'available_credit_usd':str(available),'eligible_wafer_endpoint_count':len(eligible)}

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('run_dir');args=ap.parse_args()
    print(json.dumps(asyncio.run(execute(Path(args.run_dir).resolve())),indent=2))
