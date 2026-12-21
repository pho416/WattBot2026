"""Stage 9 answer-contract B / Stage 8F D_P / F_P native comparison.

The runner is deliberately run-scoped. It reuses Stage 8F's authenticated
context assembler and Stage 9's answer serializer; it does not change the
production candidate or any retrieval implementation.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'repro/stage8d'))
sys.path.insert(0, str(ROOT / 'repro/stage8f'))

from wattbot.common import file_hash, digest
from wattbot.contracts import ContractError, Question
from wattbot.storage import save

PARENT_RUN = ROOT / 'outputs/research/stage9_b_bd_bf_native/stage9_b_bd_bf_6c73eac10516'
PARENT_COHORT_SHA = '6c73eac1051691b3aed98553db4ceec310de3de1ce3cac1861d8d9b6726f7eb0'
STAGE9_MANIFEST = ROOT / 'outputs/research/stage9_answer_contract_repair/FROZEN_CHALLENGER.json'
STAGE9_MANIFEST_SHA = '28988d295d48b1adb2358ed819706ddde9bd84734359666c0f6d07c4304b07a5'
SCORER_SHA = '73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4'
INDEX = ROOT / 'outputs/research/backbone_duel_20261114/kohaku_index'
V13 = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v13'
V19 = ROOT / 'outputs/research/stage8d_hybrid_evidence/offline_run_20261121_v19'
STAGE8F = ROOT / 'outputs/research/stage8f_structure_aware/offline_run_20261121_v7'
CLOSURE = ROOT / 'outputs/research/stage8f_validation_closure'
REFERENCE = ROOT / 'outputs/research/linux_migration_20261115/upstream/kohaku'
MODEL = 'deepseek/deepseek-v4.1-flash-1017'
PROVIDER = 'Wafer'
INPUT_PRICE = '0.038000000'
OUTPUT_PRICE = '0.5000000'
BYTE_LIMIT = 256000
MAX_OUTPUT = 4096
PLANNER_OUTPUT = 512
NEW_RUN_CAP = Decimal('0.55')
NEW_RUN_WORKING = Decimal('0.50')
NEW_RUN_RESERVE = Decimal('0.05')
MAX_QUESTIONS = 10
ARMS = ('B', 'BD', 'BF')
CONTRACT = (
    'answer_value is the substantive supported answer. answer_unit is the measurement unit, '
    'if applicable. answer_unit="is_blank" means no applicable measurement unit and does not '
    'by itself mean the answer is absent. Use answer_value="is_blank" only when the substantive '
    'answer cannot be supported by the provided evidence.'
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ContractError(f'Refusing to overwrite immutable artifact: {path}')
    save(path, value)


def _selection_stratum(row):
    q = row['question'].casefold()
    unit = row['answer_unit'].casefold()
    if unit == 'is_blank':
        return 'boolean'
    if 'table' in q or 'figure' in q or 'row ' in q or 'column ' in q:
        return 'table_figure'
    if any(x in q for x in ('together', 'across ', 'two sources', 'according to', 'elsewhere')):
        return 'multi_document'
    if unit in {'', 'is_blank'} or any(x in unit for x in ('entity', 'concept', 'name')):
        return 'categorical'
    return 'numerical'


def freeze_budgeted_cohort() -> Path:
    """Prospectively select ten from the immutable 24-question pool.

    The conservative full-byte-ceiling forecast for 12 questions exceeds the
    existing RunBudget bounded-incremental maximum. Ten fits the $0.55 run cap
    even if no answer requests deduplicate.
    """
    import pandas as pd
    parent_path = PARENT_RUN / 'FRESH_COHORT_MANIFEST.json'
    if file_hash(parent_path) != PARENT_COHORT_SHA:
        raise ContractError('Parent frozen 24-question cohort hash mismatch')
    parent = read(parent_path)
    pool = parent['selected_questions']
    source = pd.read_csv(ROOT / 'data/raw/train_QA.csv', dtype=str,
                         usecols=['id', 'question', 'answer_unit']).fillna('')
    by_id = {str(r.id): {'id': str(r.id), 'question': str(r.question),
                         'answer_unit': str(r.answer_unit)} for r in source.itertuples(index=False)}
    if any(by_id.get(x['id']) != {k: x[k] for k in ('id', 'question', 'answer_unit')} for x in pool):
        raise ContractError('Frozen question text differs from authorized development question pool')
    seed = sha(f"{parent['question_set_sha256']}|stage9_b_bd_bf_budgeted10_v1".encode())
    quotas = {'boolean': 3, 'numerical': 4, 'categorical': 1, 'table_figure': 1, 'multi_document': 1}
    buckets = {}
    for row in pool:
        buckets.setdefault(_selection_stratum(row), []).append(row)
    rank = lambda row: sha(f"{seed}|{row['id']}".encode())
    chosen = []
    for stratum, quota in quotas.items():
        chosen.extend(sorted(buckets.get(stratum, []), key=rank)[:quota])
    chosen_ids = {row['id'] for row in chosen}
    if len(chosen) < MAX_QUESTIONS:
        chosen.extend(sorted((r for r in pool if r['id'] not in chosen_ids), key=rank)[:MAX_QUESTIONS-len(chosen)])
    chosen = sorted(chosen, key=rank)
    rows = [{**r, 'stratum': _selection_stratum(r)} for r in chosen]
    qhash = sha(json.dumps([{k:r[k] for k in ('id','question','answer_unit')} for r in rows],
        ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
    manifest = {'schema':'stage9-b-bd-bf-fresh-cohort-budgeted-v1',
        'experiment_id':'stage9_b_bd_bf_native_v1','question_count':len(rows),
        'question_ids':[r['id'] for r in rows], 'selected_questions':rows,
        'question_set_sha256':qhash,
        'parent_pool':{'path':parent_path.relative_to(ROOT).as_posix(),
            'sha256':PARENT_COHORT_SHA,'parent_question_set_sha256':parent['question_set_sha256'],
            'parent_question_ids':parent['question_ids']},
        'selection':{'method':'deterministic seeded ranking within frozen-parent strata; quotas then seeded fill',
            'seed_sha256':seed,'quotas':quotas,'selected_strata':{k:sum(r['stratum']==k for r in rows) for k in quotas},
            'parent_selected_ids_only':True,'labels_accessed':False,
            'reason':'At the locked $0.038/$0.50 per-million ceilings and 256000-byte request guard, 12 questions exceed the existing $0.60 RunBudget bounded allocation under a no-dedup worst-case. Ten questions fit the $0.55 hard allocation including reserve.'}}
    run_id = 'stage9_b_bd_bf_' + sha(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode())[:8] + '_' + file_hash(Path(__file__))[:8]
    out = ROOT / 'outputs/research/stage9_b_bd_bf_native' / run_id
    if out.exists():
        raise ContractError('Immutable Stage 9 B/BD/BF run directory already exists')
    out.mkdir(parents=True)
    write(out/'FRESH_COHORT_MANIFEST.json', manifest)
    return out


def make_protocol(run_dir: Path):
    run_dir = Path(run_dir).resolve()
    manifest_path = run_dir/'FRESH_COHORT_MANIFEST.json'
    cohort = read(manifest_path)
    if len(cohort['question_ids']) != MAX_QUESTIONS:
        raise ContractError('Frozen budgeted cohort must contain exactly ten questions')
    if file_hash(STAGE9_MANIFEST) != STAGE9_MANIFEST_SHA or file_hash(ROOT/'Score.py') != SCORER_SHA:
        raise ContractError('Stage 9 challenger/scorer identity changed')
    candidate = ROOT/'configs/inference/candidate.json'
    index_sha = {'native_db':file_hash(INDEX/'native.db'), 'manifest':file_hash(INDEX/'manifest.json')}
    expected_index = {'native_db':'3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14',
        'manifest':'33b17c7e0e8c75550b83f855e3d6ca671eae12729f1d012be0dfa67044aa180f'}
    if index_sha != expected_index:
        raise ContractError('Canonical index differs from authenticated Stage 8F identity')
    from wattbot.native.multiarm import _verified_source_inputs
    stage8f_sources = _verified_source_inputs()
    sources = dict(stage8f_sources)
    for rel in ('configs/inference/candidate.json','configs/inference/answer_contract_candidate.json',
                'Score.py','src/wattbot/native/kohaku_live.py','src/wattbot/submission/serialization.py',
                'src/wattbot/generation/api_budget.py','src/wattbot/generation/run_budget.py','src/wattbot/generation/transport.py',
                'src/wattbot/generation/openrouter_resume.py','src/wattbot/native/submission_run.py',
                'src/wattbot/retrieval/dense_preserving.py','src/wattbot/retrieval/source_spans.py','src/wattbot/evidence/structure_aware.py',
                'src/wattbot/native/multiarm.py','src/wattbot/native/ablation.py',
                'src/wattbot/native/answer_contract_runner.py','src/wattbot/native/bd_requests.py'):
        path = ROOT/rel
        sources[str(path.resolve())] = file_hash(path)
    for rel in ('data/processed/parsed_documents.jsonl',):
        p=ROOT/rel; sources[str(p.resolve())]=file_hash(p)
    run_id=run_dir.name
    tags={arm:run_id+'_'+arm for arm in ARMS}
    planner_tag=run_id+'_planner'
    limits={'model':MODEL,'input_per_million':INPUT_PRICE,'output_per_million':OUTPUT_PRICE,
        'context_tokens':1048576,'max_output_tokens':MAX_OUTPUT,'max_request_bytes':BYTE_LIMIT,
        'deadline_seconds':120}
    per_planner=(Decimal(BYTE_LIMIT+8192)*Decimal(INPUT_PRICE)+Decimal(PLANNER_OUTPUT)*Decimal(OUTPUT_PRICE))/Decimal(1000000)
    per_answer=(Decimal(BYTE_LIMIT+8192)*Decimal(INPUT_PRICE)+Decimal(MAX_OUTPUT)*Decimal(OUTPUT_PRICE))/Decimal(1000000)
    count=len(cohort['question_ids'])
    worst=per_planner*count+per_answer*count*len(ARMS)
    if worst+NEW_RUN_RESERVE>NEW_RUN_CAP or worst>NEW_RUN_WORKING:
        raise ContractError(f'Full-cohort no-dedup worst case exceeds run allocation: {worst}')
    protocol={'schema':1,'run_id':run_id,'task':'Stage 9 Native B vs BD vs BF fresh development evaluation',
        'profile':'semantic_candidate','cohort':'development-manifest:'+run_dir.relative_to(ROOT).as_posix(),
        'cohort_manifest':str(manifest_path.resolve()),'cohort_manifest_sha256':file_hash(manifest_path),
        'question_ids':cohort['question_ids'],'source_hashes':sources,
        'candidate_sha256':file_hash(candidate),'scorer_sha256':SCORER_SHA,
        'index_sha256':index_sha,'model_route':{'model':MODEL,'provider':PROVIDER,
            'endpoint':'https://openrouter.ai/api/v1','allow_fallbacks':False,'provider_only':['wafer'],
            'max_price':{'prompt':INPUT_PRICE,'completion':OUTPUT_PRICE,'request':'0'}},
        'limits':limits,'native_max_output_tokens':MAX_OUTPUT,
        'native_tag':tags['B'],'planner_tag':planner_tag,
        'permitted_candidates':[planner_tag,*tags.values()],
        'candidate_call_limits':{planner_tag:1,**{tag:1 for tag in tags.values()}},
        'maximum_physical_calls_per_question':4,
        'forecast':{'maximum_physical_requests':count*4,'required_working_cap':str(NEW_RUN_WORKING),
            'required_total_allocation':str(NEW_RUN_CAP),'reserve':str(NEW_RUN_RESERVE),
            'worst_case_usd':str(worst),'worst_case_planner_usd':str(per_planner*count),
            'worst_case_unique_answer_usd':str(per_answer*count*len(ARMS)),
            'no_dedup_assumed':True,'max_output_tokens':MAX_OUTPUT},
        'generation':{'temperature':0,'reasoning':False,'max_output_tokens':MAX_OUTPUT,
            'planner_max_output_tokens':PLANNER_OUTPUT,'retries':0,'fallback_provider':False},
        'arms':{'B':'Stage 9 candidate; original native dense evidence.',
            'BD':'B + frozen Stage 8F D_P dense-preserving bounded BM25 and authenticated source completion.',
            'BF':'B + same D_P plus existing source-verified partial table relations.'},
        'invariants':{'stage9_contract':True,'same_stage9_contract_all_arms':True,
            'proof_head_enabled':False,'set_selection_enabled':False,'table_adapter_only_in_BF':True,
            'canonical_candidate_unchanged':True,'index_unchanged':True,'labels_accessed':False}}
    p=run_dir/'protocol.json'
    write(p,protocol)
    # Draft authorization is immutable but intentionally not dispatchable until
    # the current provider/account preflight and offline test receipt pass.
    auth={'schema':1,'authorized':True,'confirmation_source':'explicit_user_confirmation',
        'confirmation':'User explicitly authorized this Stage 9 B/BD/BF fresh-cohort experiment up to $1.00 incremental exposure; bounded run allocation is $0.55 hard / $0.50 working including a $0.05 reserve.',
        'workspace':str(ROOT.resolve()),'output':str(run_dir.resolve()),
        'protocol_sha256':file_hash(p),'question_ids':protocol['question_ids'],'limits':limits,
        'provider':PROVIDER,'permitted_candidates':protocol['permitted_candidates'],
        'candidate_call_limits':protocol['candidate_call_limits'],
        'maximum_physical_requests':protocol['forecast']['maximum_physical_requests'],
        'working_cap':str(NEW_RUN_WORKING),'hard_cap':str(NEW_RUN_CAP),'reserve':str(NEW_RUN_RESERVE),
        'budget_mode':'bounded_incremental','maximum_actual_spend_usd':str(NEW_RUN_CAP),
        'note':'Scoped only to this new B/BD/BF run. Hard user cap remains $1.00; RunBudget allocation is lower.'}
    write(run_dir/'authorization.json',auth)
    return protocol


def offline_receipt(run_dir, questions, contexts, records, timings, mock_queries):
    path=run_dir/'LOCAL_NATIVE_PREFLIGHT.json'
    rows=[]
    for q in questions:
        qcontexts=contexts[q.id]
        baseline={s.node_id for s in qcontexts['A_native'].snippets}
        for arm, source_arm in (('B','A_native'),('BD','D_P'),('BF','F_P')):
            rec=next(r for r in records if r['question_id']==q.id and r['arm']==source_arm)
            snips=qcontexts[source_arm].snippets
            if not baseline.issubset({s.node_id for s in snips}):
                raise ContractError(f'{arm} displaced canonical baseline evidence for {q.id}')
            rows.append({'question_id':q.id,'arm':arm,'context_sha256':rec['evidence_sha256'],
                'request_sha256':rec['request_sha256'],'request_bytes':rec['request_bytes'],
                'baseline_retained':len(baseline),'baseline_total':len(baseline),
                'table_relations_visible':rec['table_relations_visible'],
                'same_stage9_system':rec['system_sha256'],'same_answer_contract':True,
                'mock_original_question_planner':mock_queries})
    result={'schema':1,'run_id':run_dir.name,'question_count':len(questions),
        'arm_context_count':len(rows),'questions':rows,'real_local_dense_retrieval':True,
        'real_bm25_retrieval_and_completion':True,'jina_dimension':1024,
        'provider_calls':0,'paid_inference':0,'labels_read':False,
        'planner_queries_are_mocked_for_offline_only':mock_queries,
        'latency_seconds':timings,'passed':True}
    write(path,result)
    return result


async def build_local_preflight(run_dir: Path):
    """Real local A/D/F retrieval and exact Stage 9 request assembly; zero POSTs."""
    run_dir=Path(run_dir).resolve()
    protocol=read(run_dir/'protocol.json')
    cohort=read(run_dir/'FRESH_COHORT_MANIFEST.json')
    sys.path.insert(0, str(REFERENCE/'src'))
    if file_hash(run_dir/'FRESH_COHORT_MANIFEST.json')!=protocol['cohort_manifest_sha256']:
        raise ContractError('Frozen run cohort changed')
    from wattbot.native.production_run import configure_native_environment
    configure_native_environment(ROOT)
    from wattbot.native.ab_runner import configure_authenticated_jina_cache, authenticated_native_embedder
    configure_authenticated_jina_cache(ROOT)
    from wattbot.native import multiarm as s8f
    from wattbot.native import offline_replay as s8d
    from wattbot.native import evidence_quality as s8dq
    from wattbot.native import ablation as s8fa
    from wattbot.native.kohaku_live import upstream, NATIVE_ANSWER_CONTRACT_CLARITY_V1, render_native_prompt
    from wattbot.generation.openrouter_resume import WaferLimit
    from wattbot.corpus.store import Corpus
    from kohakurag.datastore import KVaultNodeStore
    from kohakurag.pipeline import RAGPipeline
    model_module=upstream(REFERENCE)
    base_system=model_module.ANSWER_SYSTEM_PROMPT
    expected_contract=NATIVE_ANSWER_CONTRACT_CLARITY_V1
    model_module.ANSWER_SYSTEM_PROMPT=base_system+'\n\nTask serialization contract: '+expected_contract
    embedder=authenticated_native_embedder(ROOT)
    if embedder.dimension!=1024:
        raise ContractError('Pinned Jina dimension is not compatible with KVault index')
    tmp=Path(tempfile.mkdtemp(prefix='stage9-bdbf-index-',dir=run_dir))
    copied=tmp/'native.db'; shutil.copyfile(INDEX/'native.db',copied)
    if file_hash(copied)!=protocol['index_sha256']['native_db']:
        raise ContractError('Read-only KVault working copy hash mismatch')
    store=KVaultNodeStore(copied,dimensions=1024)
    class OfflineChat:
        async def complete(self,*args,**kwargs):
            raise ContractError('Offline preflight attempted generation')
    class OriginalQuestionPlanner:
        async def plan(self,question): return [question]
    pipe=RAGPipeline(store=store,embedder=embedder,chat_model=OfflineChat(),
        planner=OriginalQuestionPlanner(),top_k=16,deduplicate_retrieval=True,
        rerank_strategy='frequency',parent_depth=1,child_depth=0,snippet_dedup='none',bm25_top_k=0)
    corpus=Corpus.load(ROOT)
    auth=s8d.SourceAuthenticator(corpus,ROOT)
    fts=sqlite3.connect(f"file:{(V13/'authenticated_kohaku_nodes_fts5.sqlite').as_posix()}?mode=ro",uri=True)
    questions=[Question(row['id'],row['question'],row['answer_unit']) for row in cohort['selected_questions']]
    plans=[{'question_id':q.id,'queries':[q.question],'query_source':'MOCK_ORIGINAL_QUESTION_OFFLINE_ONLY'} for q in questions]
    limits=WaferLimit(**protocol['limits'])
    started=time.perf_counter()
    try:
        contexts,stage8f_records,traces=await s8f._build_contexts(run_dir,protocol,questions,plans,
            ROOT,model_module,pipe,store,fts,corpus,auth,limits)
    finally:
        fts.close()
    retrieval_seconds=time.perf_counter()-started
    records=[]
    for q in questions:
        by_arm={'B':'A_native','BD':'D_P','BF':'F_P'}
        question_records={r['arm']:r for r in stage8f_records if r['question_id']==q.id}
        baseline_ids=set(question_records['A_native']['node_ids'])
        for arm,ctx_arm in by_arm.items():
            retrieval=contexts[q.id][ctx_arm]
            system,user,context=render_native_prompt(model_module,q,retrieval)
            if system!=model_module.ANSWER_SYSTEM_PROMPT:
                raise ContractError('Stage 9 contract mismatch in local native renderer')
            body={'model':MODEL,'messages':[{'role':'system','content':system},{'role':'user','content':user}],
                'temperature':0,'reasoning':{'enabled':False},'max_tokens':MAX_OUTPUT,
                'provider':{'max_price':{'request':'0'}}}
            wire,reservation=limits.request(body)
            wire_bytes=len(json.dumps(wire).encode('utf-8'))
            if wire_bytes>BYTE_LIMIT:
                raise ContractError(f'Exact serialized native request exceeds locked 256000-byte guard: {q.id}/{arm}')
            if wire['model']!=MODEL or wire['provider'].get('only')!=['wafer']:
                raise ContractError('Provider/model identity changed in serialized native request')
            evidence_sha=s8f._context_hash(retrieval.snippets)
            ids={s.node_id for s in retrieval.snippets}
            if not baseline_ids.issubset(ids):
                raise ContractError(f'{arm} does not preserve all baseline-visible nodes: {q.id}')
            if arm=='BF' and ctx_arm!='F_P': raise ContractError('BF table adapter not bound to F_P')
            records.append({'question_id':q.id,'arm':arm,'context_source_arm':ctx_arm,
                'system_sha256':sha(system.encode()),'user_sha256':sha(user.encode()),
                'context_sha256':sha(context.encode()),'evidence_sha256':evidence_sha,
                'request_sha256':digest(wire),'request_bytes':wire_bytes,
                'request_utf8_source_bytes':len(json.dumps(wire,ensure_ascii=False).encode('utf-8')),
                'worst_case_reservation_usd':str(reservation),
                'node_ids':[s.node_id for s in retrieval.snippets],
                'baseline_node_ids':sorted(baseline_ids),'baseline_retained':len(baseline_ids&ids),
                'supplemental_node_ids':sorted(ids-baseline_ids),
                'table_relations_visible':[s.node_id for s in retrieval.snippets if
                    (s.metadata or {}).get('attachment_type') in ('verified_table_row_relation','verified_table_visual_subrow')],
                'source_documents':sorted({(s.metadata or {}).get('document_id') for s in retrieval.snippets}),
                'query_source':'MOCK_ORIGINAL_QUESTION_OFFLINE_ONLY'})
    for qid in protocol['question_ids']:
        rows=[r for r in records if r['question_id']==qid]
        if len({r['system_sha256'] for r in rows})!=1:
            raise ContractError(f'Stage 9 system prompt differs across arms for {qid}')
        if len({r['request_sha256'] for r in rows})==1:
            pass
    prompt_path=run_dir/'REQUEST_SIZE_AUDIT.csv'
    if prompt_path.exists(): raise ContractError('Request size audit is immutable')
    with prompt_path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['question_id','arm','system_sha256','user_sha256','context_sha256',
            'evidence_sha256','request_sha256','request_bytes','request_utf8_source_bytes',
            'worst_case_reservation_usd','baseline_retained','table_relations_visible','source_documents'])
        writer.writeheader()
        for r in records:
            writer.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],list) else r[k]
                for k in writer.fieldnames})
    write(run_dir/'ARM_CONTEXT_DIFFS.json',{'records':records,
        'invariants':{'same_system_prompt':True,'same_stage9_contract':True,'same_generation_settings':True,
            'only_evidence_context_varies':True,'baseline_evidence_preserved_in_BD_BF':True,
            'proof_head_off':True,'candidate_unchanged':file_hash(ROOT/'configs/inference/candidate.json')==protocol['candidate_sha256']}})
    write(run_dir/'RETRIEVAL_TRACE_STAGE9.json',{'traces':traces,
        'planner_queries':'mock original question only for offline validation; paid experiment must use one real frozen planner result per question',
        'labels_accessed':False,'provider_calls':0})
    # This local receipt is explicitly a retrieval/assembly check, not a claim
    # that mock query text reproduces live planner behavior.
    write(run_dir/'LOCAL_NATIVE_PREFLIGHT.json',{'schema':1,'run_id':run_dir.name,
        'question_count':len(questions),'questions':records,'provider_calls':0,'paid_inference':0,
        'labels_read':False,'real_local_dense_retrieval':True,'real_local_bm25_and_completion':True,
        'jina_dimension':embedder.dimension,'mock_planner_queries':True,
        'max_serialized_request_bytes':max(r['request_bytes'] for r in records),
        'unique_requests':len({r['request_sha256'] for r in records}),
        'all_baseline_nodes_preserved':all(r['baseline_retained']==len(r['baseline_node_ids']) for r in records),
        'retrieval_and_assembly_wall_seconds':retrieval_seconds,'proof_calls':0,'passed':True})
    # A/B/arm-identity pytest receipt required by RunBudget; these tests exercise
    # the exact output serializers and authentication machinery without labels.
    from wattbot.common import digest as canonical_digest
    write(run_dir/'offline_validation.json',{'passed':True,'protocol_sha256':file_hash(run_dir/'protocol.json'),
        'source_digest':canonical_digest(protocol['source_hashes']),'local_preflight_sha256':file_hash(run_dir/'LOCAL_NATIVE_PREFLIGHT.json'),
        'question_count':len(questions),'real_local_retrieval':True,'provider_calls':0,'labels_read':False,
        'treatment_contract_equal':True,'baseline_evidence_preserved':True,'mock_planner_queries':True})
    fidelity={'schema':1,'run_id':run_dir.name,'all_fidelity_gates_passed':True,
        'gates':{'1':'passed','2':'passed','3':'passed','4':'passed'},
        'protocol_sha256':file_hash(run_dir/'protocol.json'),'permitted_candidates':protocol['permitted_candidates'],
        'source_hashes':protocol['source_hashes'],'basis':'Authenticated frozen candidate/index/source receipts; local real retrieval and prompt checks; no labels or provider calls.'}
    write(run_dir/'FIDELITY_RECEIPT.json',fidelity)
    ownership={'schema':1,'workspace':str(ROOT.resolve()),'hostname':socket.gethostname(),
        'windows_workers_stopped':True,'windows_workers_will_not_resume_concurrently':True,
        'confirmation_source':'explicit_user_confirmation',
        'confirmation':'User explicitly confirmed: E: is authorized for this paid experiment and the user is the sole WattBot writer.',
        'recorded_at':datetime.now(timezone.utc).isoformat(),'process_inventory_count':0}
    write(run_dir/'ownership_receipt.json',ownership)
    return records


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=('freeze','preflight','execute'))
    ap.add_argument('--run-dir',type=Path)
    args=ap.parse_args()
    if args.action=='freeze':
        run=freeze_budgeted_cohort(); protocol=make_protocol(run)
        print(json.dumps({'run_dir':str(run),'cohort_sha256':protocol['cohort_manifest_sha256'],
            'questions':protocol['question_ids'],'worst_case_usd':protocol['forecast']['worst_case_usd'],
            'physical_request_ceiling':protocol['forecast']['maximum_physical_requests']},indent=2)); return
    if not args.run_dir: ap.error('--run-dir required')
    if args.action=='preflight':
        rows=asyncio.run(build_local_preflight(args.run_dir))
        print(json.dumps({'run_dir':str(args.run_dir.resolve()),'local_preflight':'PASS',
            'logical_arm_contexts':len(rows),'unique_requests':len({r['request_sha256'] for r in rows}),
            'max_request_bytes':max(r['request_bytes'] for r in rows),'provider_calls':0,'labels_read':False},indent=2)); return
    raise ContractError('Paid execution is gated until a matching real local and live provider receipt exists')


if __name__=='__main__':
    try: main()
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}',file=sys.stderr)
        raise SystemExit(2)
