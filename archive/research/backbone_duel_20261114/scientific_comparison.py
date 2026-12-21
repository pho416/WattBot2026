"""Controlled answer-head ablation over immutable, real native retrievals."""
from dataclasses import asdict,replace
from datetime import datetime,timezone
from decimal import Decimal
import csv
import json
import os
import shutil
from pathlib import Path
import sys
import time
import zipfile

ROOT=Path('E:/WattBot2026');sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget,execution_environment,safe_json
from wattbot.backbone_live import authorize,verified_limits
from wattbot.benchmark import eligible
from wattbot.common import digest,file_hash,write_csv
from wattbot.contracts import ContractError,Question
from wattbot.corpus import Corpus
from wattbot.evaluation import grade_rows
from wattbot.scientific import native_packets,refine
from wattbot.storage import save,run_lock

OUT=ROOT/'outputs/research/backbone_duel_20261114';RUN=OUT/'answer_head'
TAG='kohaku_scientific_native'
STRUCTURED=False
RECOVERY=False
REUSE=None

def controls():
    questions=[];records={};paths={}
    for folder in [OUT,OUT/'confirmation']:
        freeze=json.loads((folder/'prediction_freeze.json').read_text())
        for raw in json.loads((folder/'inputs.json').read_text()):
            q=Question.from_dict(raw);questions.append(q)
            path=folder/'live/kohaku_source_native/questions'/(q.id+'.json')
            hashes={Path(p).as_posix():h for p,h in freeze['predictions']['kohaku_source_native'].items()}
            assert file_hash(path)==hashes[path.relative_to(folder).as_posix()]
            records[q.id]=json.loads(path.read_text());paths[q.id]=path
    allowed,_,_=eligible(ROOT);assert {q.id for q in questions}<=allowed
    return questions,records,paths

def prepare():
    assert not (RUN/'protocol.json').exists()
    assert json.loads((OUT/'step6_recommendation.json').read_text())['classification_complete']
    questions,records,paths=controls();corpus=Corpus.load(ROOT)
    # Authenticate every native snippet against the genuine existing store.
    from kohakuvault import KVault
    vault=KVault(str(OUT/'kohaku_index/native.db'),table='rag_nodes_kv')
    checked=0
    for record in records.values():
        for e in record['evidence']:
            original=vault[e['node_id']]
            assert e['text']==original['text'] and e['metadata']==original['metadata'];checked+=1
    budget=SharedBudget.for_workspace(ROOT);before=budget.receipt()
    limits,_=verified_limits(OUT);limits=replace(limits,max_request_bytes=512000,max_output_tokens=8192)
    maximum=(Decimal(512000+8192)*Decimal(limits.input_per_million)+Decimal(8192)*Decimal(limits.output_per_million))/Decimal(1000000)
    new_call_bound=26 if REUSE else 52
    assert maximum*new_call_bound<Decimal(before['remaining_working_dollars'])
    protocol={'created_at':datetime.now(timezone.utc).isoformat(),'question_ids':[q.id for q in questions],
        'stage':'exposed development answer-head ablation; not independent validation',
        'candidates':['saved_native_control',TAG],
        'scientific_settings':{'structured_same_page_sources':STRUCTURED,'targeted_recovery':RECOVERY,'max_proof_attempts':2},
        'comparison':'Real saved native retrieval and predictions reused unchanged; only the answer head changes. All 26 predictions freeze before official grading. No new native call or retrieval is credited.',
        'retention':'Require an aggregate correctness improvement, no new wrong values on previously correct cases, and manual original-source/fidelity review. Otherwise reject or revise before fresh evaluation.',
        'historical_source_hashes':{q:file_hash(p) for q,p in paths.items()},
        'scorer_sha256':file_hash(ROOT/'Score.py'),'mechanism_assessment_sha256':file_hash(OUT/'step6_recommendation.json'),
        'limits':asdict(limits),'budget_before':before,'maximum_physical_calls':new_call_bound,
        'worst_full_quota_dollars':str(maximum*new_call_bound),'global_hard_cap':'2.00','working_ceiling':'1.80','reserve':'0.20',
        'reuse_first_requests_from':str(REUSE) if REUSE else None}
    if REUSE:
        prior=json.loads((REUSE/'protocol.json').read_text())
        assert prior['question_ids']==protocol['question_ids']
        assert prior['scientific_settings']['structured_same_page_sources']==STRUCTURED
        assert not prior['scientific_settings']['targeted_recovery']
        protocol['reused_prediction_freeze_sha256']=file_hash(REUSE/'prediction_freeze.json')
    RUN.mkdir(exist_ok=True);save(RUN/'protocol.json',protocol)
    save(RUN/'inputs.json',[asdict(q) for q in questions])
    save(RUN/'offline_fidelity.json',{'native_snippets_checked_against_genuine_vault':checked,
        'historical_predictions_unchanged':True,'source_coordinate_and_decimal_contract_tests':'6 passed; synthetic tests only, not end-to-end inference',
        'semantic_scope_and_header_association':'Model assessed and explicitly marked; not formal entailment'})
    finish_prepare()
    print('ANSWER_HEAD_READY',len(questions),'worst full-quota reservation',protocol['worst_full_quota_dollars'])

def finish_prepare():
    protocol=json.loads((RUN/'protocol.json').read_text())
    catalog=RUN/'pricing_catalog.json'
    if not catalog.exists():shutil.copyfile(OUT/'pricing_catalog.json',catalog)
    assert file_hash(catalog)==file_hash(OUT/'pricing_catalog.json')
    authorize_run(protocol)
    with zipfile.ZipFile(RUN/'source_snapshot.zip','x',zipfile.ZIP_DEFLATED) as z:
        for p in (ROOT/'wattbot').glob('*.py'):z.write(p,p.relative_to(ROOT))
        z.write(Path(__file__),'scientific_comparison.py')
    print('ANSWER_HEAD_AUTHORIZED')

def authorize_run(protocol):
    budget,limits=authorize(ROOT,RUN,[protocol['candidates'][1]],{
        'step6_errors_classified':True,'saved_native_sources_verified':True,
        'source_coordinate_and_calculator_checks':True,'unchanged_official_scorer':True,
        'protected_partitions_excluded':True,'all_attempts_global_budget_guarded':True})
    auth_path=RUN/'live_authorization.json';auth=json.loads(auth_path.read_text())
    auth['source_hashes'][str(Path(__file__).resolve())]=file_hash(Path(__file__))
    auth['prospective_scope']='User latest continuation: Steps 7-8, controlled compatible implementation and end-to-end evaluation. This is a new answer-head ablation, not a rescore of historical predictions.'
    save(auth_path,auth)

def run():
    protocol=json.loads((RUN/'protocol.json').read_text());questions,records,paths=controls()
    assert all(file_hash(paths[q])==h for q,h in protocol['historical_source_hashes'].items())
    environment=execution_environment();save(RUN/'execution_environment.json',environment)
    if not environment['key_available'] or not environment['http_worker']['key_available']:raise ContractError('OPENROUTER_API_KEY_NOT_AVAILABLE')
    budget=SharedBudget.for_workspace(ROOT);budget.authorize_fidelity(RUN/'live_authorization.json',RUN/'protocol.json')
    from wattbot.api_budget import ModelLimit
    limits=ModelLimit(**protocol['limits']);corpus=Corpus.load(ROOT)
    tag=protocol['candidates'][1];settings=protocol['scientific_settings'];search_holder={}
    reuse=Path(protocol['reuse_first_requests_from']) if protocol.get('reuse_first_requests_from') else None
    reuse_tag=None
    if reuse:
        assert file_hash(reuse/'prediction_freeze.json')==protocol['reused_prediction_freeze_sha256']
        reuse_tag=json.loads((reuse/'protocol.json').read_text())['candidates'][1]
    recovery_path=RUN/'operational_recovery.json'
    replay_ids=set(json.loads(recovery_path.read_text())['exact_response_replay_only_ids']) if recovery_path.exists() else set()
    (RUN/'questions').mkdir(exist_ok=True)
    with run_lock(RUN):
        for i,q in enumerate(questions,1):
            path=RUN/'questions'/(q.id+'.json')
            if path.exists():
                assert json.loads(path.read_text())['status'] in {'answer','abstain'};continue
            previous=[e for e in budget._read()['entries'] if e['candidate']==tag and e['question_id']==q.id]
            if previous and q.id not in replay_ids:raise ContractError('Prior paid attempt without checkpoint; preserve and reconcile before retry')
            start=time.perf_counter();count=0;replayed=[]
            def complete(system,prompt):
                nonlocal count
                count+=1
                if count>2:raise ContractError('Per-question proof attempt bound exceeded')
                kwargs={'model':limits.model,
                    'messages':[{'role':'system','content':system},{'role':'user','content':prompt}],
                    'temperature':0,'max_tokens':8192,'response_format':{'type':'json_object'}}
                if q.id in replay_ids:
                    body,_=limits.request(kwargs)
                    exact=[e for e in previous if e['status']=='completed' and e['request_hash']==digest(body)]
                    if not exact:raise ContractError('Operational replay request changed; no new paid call permitted')
                    entry=exact[0];replayed.append(entry['number'])
                    raw=json.loads((budget.directory/f"response-{entry['number']:04d}.json").read_text())
                else:
                    body,_=limits.request(kwargs)
                    cached=[e for e in budget._read()['entries'] if reuse_tag and e['candidate']==reuse_tag and e['question_id']==q.id and e['status']=='completed' and e['request_hash']==digest(body)]
                    if cached:
                        entry=cached[0];replayed.append(entry['number'])
                        raw=json.loads((budget.directory/f"response-{entry['number']:04d}.json").read_text())
                    elif count==1 and reuse:
                        raise ContractError('Predeclared first-request reuse is missing; no paid duplicate permitted')
                    else:
                        raw=budget.call(tag,q.id,limits,kwargs,pricing_verified=True)
                return {'content':raw['choices'][0]['message']['content'],'response_id':raw['id']}
            save(RUN/'progress.json',{'id':q.id,'question':i,'total':26,'state':'running'})
            def recover(queries):
                from wattbot.planning import analyze
                from wattbot.retrieval import HybridSearch,load_budget,assemble
                if 'search' not in search_holder:
                    import torch
                    torch.set_num_threads(4)
                    search_holder['search']=HybridSearch(ROOT,'hybrid-rerank')
                    search_holder['budget']=load_budget(ROOT,10000)
                plan=analyze(q);rankings=search_holder['search'].retrieve(plan,queries)
                packets,assembly=assemble(corpus,plan,rankings,search_holder['budget'],24)
                return packets,{'queries':queries,'native_existing_ranker_and_structural_assembly':asdict(rankings),'assembly':assembly}
            result=refine(q,records[q.id],native_packets(records[q.id],corpus,structured_pages=settings['structured_same_page_sources']),
                complete,recover=recover if settings['targeted_recovery'] else None)
            result.update(native_control_path=str(paths[q.id].relative_to(ROOT)),native_control_sha256=file_hash(paths[q.id]),
                elapsed_seconds=time.perf_counter()-start,protocol_sha256=file_hash(RUN/'protocol.json'),
                operational_exact_response_replay=replayed,
                elapsed_measurement_note='Replay-only processing time; original API seconds remain in the ledger' if replayed else 'Measured answer-head runtime')
            save(path,safe_json(result));print(f'[{i}/26] {q.id}: {result["status"]}, {result["verification"]}',flush=True)
        frozen={q.id:file_hash(RUN/'questions'/(q.id+'.json')) for q in questions}
        save(RUN/'prediction_freeze.json',{'protocol_sha256':file_hash(RUN/'protocol.json'),'predictions':frozen,'budget':budget.receipt()})
        save(RUN/'progress.json',{'state':'complete','predictions':26})

def evaluate():
    protocol=json.loads((RUN/'protocol.json').read_text());freeze=json.loads((RUN/'prediction_freeze.json').read_text())
    assert freeze['protocol_sha256']==file_hash(RUN/'protocol.json')
    questions,native,_=controls();records={q.id:json.loads((RUN/'questions'/(q.id+'.json')).read_text()) for q in questions}
    assert all(file_hash(RUN/'questions'/(q+'.json'))==h for q,h in freeze['predictions'].items())
    for record in records.values():
        if record['verification']=='unverified_native_fallback':continue
        by_id={p['id']:p for p in record['evidence']}
        for f in record['facts']:
            p=by_id[f['evidence_id']]
            assert p['text'][f['source_start']:f['source_end']]==f['original_quote']
            assert f['source_sha256']==p['source_sha256']
    ids={q.id for q in questions};gold=[]
    for row in csv.DictReader((ROOT/'data/raw/train_QA.csv').open(encoding='utf-8-sig',newline='')):
        if row['id'] in ids:gold.append({k:row[k] for k in ('id','answer_value','answer_unit','ref_id')})
    scores={name:grade_rows(ROOT,gold,[r['submission'] for r in rows.values()],rows) for name,rows in [('saved_native_control',native),('checked_answer',records)]}
    old={r['id']:r for r in scores['saved_native_control']['per_question']};new={r['id']:r for r in scores['checked_answer']['per_question']}
    regressions=[q for q in ids if old[q]['value_correct'] and not new[q]['value_correct']]
    result={'scores':scores,'correctness_regressions':sorted(regressions),
        'retention_correctness_gate':scores['checked_answer']['answer_correctness']>scores['saved_native_control']['answer_correctness'] and not regressions,
        'fidelity_note':'Original-source coordinates and arithmetic audited; model-assessed operand/header/scope judgments still require comparative review.',
        'budget':SharedBudget.for_workspace(ROOT).receipt(),'independent_validation':False}
    target=RUN/'evaluation.json';assert not target.exists();save(target,result)
    print(json.dumps({k:{a:b for a,b in v.items() if a!='per_question'} for k,v in scores.items()},indent=2));print('REGRESSIONS',regressions)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','finish-prepare','run','evaluate'])
    parser.add_argument('--output',type=Path,default=RUN)
    parser.add_argument('--tag',default=TAG)
    parser.add_argument('--structured-tables',action='store_true')
    parser.add_argument('--targeted-recovery',action='store_true')
    parser.add_argument('--reuse-first-from',type=Path)
    args=parser.parse_args();RUN=args.output.resolve();TAG=args.tag
    STRUCTURED=args.structured_tables;RECOVERY=args.targeted_recovery;REUSE=args.reuse_first_from.resolve() if args.reuse_first_from else None
    {'prepare':prepare,'finish-prepare':finish_prepare,'run':run,'evaluate':evaluate}[args.action]()
