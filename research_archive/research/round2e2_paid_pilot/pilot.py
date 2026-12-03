"""New bounded real proof-head pilot on authenticated saved A evidence.

No offline proof is used as a completion; inference inputs contain question-only
metadata and original evidence. Production source/policy and frozen index are read-only.
"""
from pathlib import Path
from decimal import Decimal
from dataclasses import asdict
from functools import partial
import json,sys,time,argparse
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from wattbot.api_budget import SharedBudget,money,safe_json
from wattbot.common import digest,file_hash
from wattbot.contracts import ContractError,EvidenceError,EvidencePacket,SourceSpan,Question
from wattbot.corpus import Corpus
from wattbot.kohaku_production import KohakuWattBot
from wattbot.kohaku_recovery import recover_geometry_tables
from wattbot.openrouter_resume import WaferLimit,load_openrouter
from wattbot.scientific import refine
from wattbot.scientific_run import ProofCompletion,read
from wattbot.source_selection import source_prompt,evaluate_source_bound,SPAN_SYSTEM
from wattbot.operand_verification import verify_operand_bindings
from wattbot.answer_serialization import serialize_answer
from wattbot.storage import save,run_lock
from wattbot.submission_run import current_worker_check
from wattbot.transport import bounded_call

IDS=['q222','q243','q133']
TAGS={arm:'round2e2_paid_pilot_'+arm for arm in ['CONTROL','CANDIDATE']}


def packet(data):
    copy=dict(data);copy['spans']=[SourceSpan(**span) for span in copy['spans']]
    return EvidencePacket(**copy)


def scoped(data,baseline,reservation=Decimal(0)):
    n=len(baseline['entries'])
    if data['entries'][:n]!=baseline['entries'] or data['legacy']!=baseline['legacy']:
        raise ContractError('Historical canonical ledger prefix changed')
    fresh=data['entries'][n:]
    if any(e['candidate'] not in TAGS.values() or e['question_id'] not in IDS for e in fresh):
        raise ContractError('Unapproved concurrent writer or scope')
    if len(fresh)+int(reservation>0)>8:raise ContractError('Eight-new-physical-request ceiling')
    # Conservatively retain every reservation even after a cheaper completion.
    exposure=sum((money(e['reservation_dollars']) for e in fresh),Decimal(0))
    if exposure+reservation>Decimal('.20'):raise ContractError('Pilot working ceiling reached; .05 reserve untouched')
    return fresh


class PilotBudget(SharedBudget):
    def __init__(self):
        self.baseline=read(OUT/'ledger_before.json');self.approval=read(OUT/'authorization.json')
        self.approval_hash=file_hash(OUT/'authorization.json');self.pending=Decimal(0)
        super().__init__(ROOT/'outputs/research/backbone_api_budget',max_calls=self.baseline['max_calls'],workspace_root=ROOT)
        self.authorize_single_writer(ROOT/'outputs/research/linux_migration_20261115/windows_single_writer_confirmation.json')
    def _read(self):
        data=super()._read()
        if hasattr(self,'baseline'):scoped(data,self.baseline,self.pending)
        return data
    def call(self,candidate,question_id,limits,kwargs,**options):
        self._require_single_writer();current_worker_check()
        a=self.approval
        if (file_hash(OUT/'authorization.json')!=self.approval_hash or a['working_ceiling']!='0.20'
          or a['total_ceiling']!='0.25' or a['reserve']!='0.05' or a['maximum_new_physical_requests']!=8
          or candidate not in TAGS.values() or question_id not in IDS or not isinstance(limits,WaferLimit)
          or asdict(limits)!=a['limits']):raise ContractError('Pilot authorization/model/route boundary changed')
        if time.time()-read(OUT/'PREFLIGHT.json')['checked_at']>3600:raise ContractError('Preflight expired')
        if any(file_hash(Path(p))!=h for p,h in a['source_hashes'].items()):raise ContractError('Source/configuration provenance changed')
        if (OUT/'circuit.json').exists():raise ContractError('Circuit open; unknown liability cannot retry')
        _,reserve=limits.request(kwargs);self.pending=reserve
        def dispatch(body,deadline):
            self.pending=Decimal(0)
            return bounded_call(body,deadline)
        try:
            raw=super().call(candidate,question_id,limits,kwargs,pricing_verified=True,transport=dispatch)
            if raw.get('provider')!='Wafer':raise ContractError('Serving provider differs from approved Wafer route')
            save(OUT/'budget_progress.json',{'fresh_entries':scoped(self._read(),self.baseline),'working_ceiling':'0.20','reserve':'0.05'})
            return raw
        except BaseException as e:
            save(OUT/'circuit.json',{'state':'open','reason':str(e),'type':type(e).__name__,'unknown_liabilities_retained':True,'automatic_transport_retries':0})
            raise
        finally:self.pending=Decimal(0)


def prepare():
    if (OUT/'authorization.json').exists():raise ContractError('Prepared pilot already exists; do not recreate authorization')
    pre=read(OUT/'PREFLIGHT.json')
    if not pre['passed']:raise ContractError('Preflight failed')
    if time.time()-pre['checked_at']>3600:raise ContractError('Preflight expired')
    for arm in TAGS:
        for sub in ['packets','first_requests','predictions']:
            (OUT/sub/arm).mkdir(parents=True,exist_ok=True)
    before=read(OUT/'SOURCE_HASHES_BEFORE.json')
    if any(file_hash(Path(p))!=h for p,h in before.items()):raise ContractError('Sources changed after preflight')
    split=read(ROOT/'data/splits/retrieval_seed2026.json');lock=read(ROOT/'outputs/research/LOCKED_DEV_EVAL_MANIFEST.json')
    if not set(IDS)<=set(split['development'])-set(lock['question_ids']) or set(IDS)&set(split['validation']):raise ContractError('Protected pilot question')
    inputs={q['id']:q for q in read(ROOT/'outputs/research/round2b_paired_pilot/inputs.json') if q['id'] in IDS}
    save(OUT/'inputs.json',[inputs[i] for i in IDS])
    controls=read(ROOT/'outputs/research/round2b_paired_pilot/native_controls.json')
    for i in IDS:
        c=controls[i]
        if c['mock_inference'] is not False or file_hash(Path(c['historical_native_path']))!=c['historical_native_sha256']:
            raise ContractError('Historical real native provenance failed')
    save(OUT/'native_controls.json',{i:controls[i] for i in IDS})
    protocol=read(ROOT/'outputs/submission/trial_01/protocol.json')
    corpus=Corpus.load(ROOT);limits=WaferLimit(**protocol['limits'])
    variants=read(ROOT/'outputs/research/round2d_operand_followup/VARIANT_TRACES.json')
    from kohakuvault import KVault
    provenance={};packets_by_id={}
    with KVault(Path(protocol['index'])/'native.db',table='rag_nodes_kv',read_only=True) as vault:
      for i in IDS:
        raw=variants[i+'_A'];sources=[packet(s) for s in raw['final_evidence']]
        for s in sources:
            n=vault[s.chunk_id];m=n['metadata'];expected=corpus.documents[s.doc_id]['source_sha256']
            if (s.source_kind!='native_kohaku_context' or s.id!='kohaku:'+s.chunk_id
              or n['text']!=s.text or m['document_id']!=s.doc_id or m['page']!=s.page or s.source_sha256!=expected):
                raise ContractError('Saved A source/index membership failed: '+s.id)
            if m.get('source_sha256') not in (None,expected):raise ContractError('Native node source hash differs')
            if m.get('source_sha256') is None and vault[s.doc_id]['metadata']['source_sha256']!=expected:
                raise ContractError('Inherited document source hash differs')
        if raw['trace'].get('index_rebuilt') is not False or raw['trace'].get('paid_recovery_calls',0)!=0:
            raise ContractError('Saved A retrieval compatibility failed')
        packets_by_id[i]=sources
        provenance[i]={'source_packet_count':len(sources),'packet_digest':digest([asdict(s) for s in sources]),
          'native_index_membership_checked':len(sources),'source_pdf_hashes_verified':True,
          'retrieval_trace':raw['trace'],'selected_new_ids':raw['selected_new_ids'],
          'retrieval_origin':'frozen ROUND2D A results; exact nodes authenticated against original frozen index; no new retrieval/planner calls'}
    save(OUT/'A_PROVENANCE.json',provenance)
    policy_base=read(Path(protocol['policy']));policy_sources={str(p):file_hash(p) for p in ROOT.glob('wattbot/*.py')}
    for arm in TAGS:
        policy=dict(policy_base,controlled_experiment=True,source_span_selection=True,evidence_complete_selection=False,
          question_page_recovery=True,operand_query_fallback=True,scope_operand_selection=False,
          source_operand_verification=arm=='CANDIDATE',table_geometry_adapter=arm=='CANDIDATE',source_hashes=policy_sources,
          note='Experimental proof-head comparison only; inherits approved head, not production promotion.')
        save(OUT/f'policy_{arm}.json',policy)
        # Invoke the current constructor to validate all actual dependencies.
        bot=KohakuWattBot(ROOT,None,None,None,limits,OUT/f'policy_{arm}.json')
        if bot.scope_operand_selection or not bot.operand_query_fallback:raise ContractError('Required A/C policy mismatch')
    forecasts={};cache={}
    def request_check(prompt):
        return limits.request({'model':limits.model,'messages':[{'role':'system','content':SPAN_SYSTEM},{'role':'user','content':prompt}],
          'max_tokens':limits.max_output_tokens,'temperature':0,'response_format':{'type':'json_object'},'provider':{'max_price':{'request':'0'}}})
    for i in IDS:
        q=Question.from_dict(inputs[i]);base=packets_by_id[i]
        extra,trace=recover_geometry_tables(q,corpus,base,cache,prompt_builder=partial(source_prompt,ROOT),request_check=request_check)
        for arm in TAGS:
            sources=base+(extra if arm=='CANDIDATE' else [])
            save(OUT/'packets'/arm/(i+'.json'),[asdict(s) for s in sources])
            prompt=source_prompt(ROOT,q,sources);body,reserve=request_check(prompt)
            save(OUT/'first_requests'/arm/(i+'.json'),body)
            forecasts[i+'/'+arm]={'request_sha256':digest(body),'prompt_bytes':len(prompt.encode()),'request_bytes':len(json.dumps(body,ensure_ascii=False).encode()),
              'reservation':str(reserve),'source_packets':len(sources),'geometry_ids':[s.id for s in extra] if arm=='CANDIDATE' else [],
              'geometry_recovery':trace if arm=='CANDIDATE' else None}
    worst_retry=limits.request({'model':limits.model,'messages':[{'role':'user','content':'retry bound'}],'max_tokens':8192})[1]
    # Use the actual maximum request-byte cap for two possible additional calls.
    worst_retry=(Decimal(limits.max_request_bytes+8192)*Decimal(limits.input_per_million)+Decimal(limits.max_output_tokens)*Decimal(limits.output_per_million))/1000000
    forecast=sum((money(f['reservation']) for f in forecasts.values()),Decimal(0))+2*worst_retry
    if forecast>Decimal('.20'):raise ContractError('Six paired calls plus two bounded retries exceed working allocation')
    save(OUT/'REQUEST_FORECAST.json',{'first_requests':forecasts,'two_retry_maximum_each':str(worst_retry),'conservative_total':str(forecast),'working_ceiling':'0.20'})
    sources=dict(before)
    for p in OUT.rglob('*.json'):
        if p.name not in {'authorization.json'}:sources[str(p)]=file_hash(p)
    for p in OUT.glob('*.py'):sources[str(p)]=file_hash(p)
    save(OUT/'authorization.json',{'confirmation_source':'explicit_user_confirmation',
      'confirmation':'User authorizes ROUND2E.2 paid pilot: .25 total allocation, .20 working, .05 reserve; at most 8 NEW physical API requests including retries; approved model/provider only; q222/q243/q133 paired CONTROL/CANDIDATE proof heads; C OFF; no production activation.',
      'working_ceiling':'0.20','total_ceiling':'0.25','reserve':'0.05','maximum_new_physical_requests':8,'limits':asdict(limits),
      'question_ids':IDS,'candidates':list(TAGS.values()),'source_hashes':sources,'scope':'Fresh real proof-head inference on identical authenticated saved A retrieval, not full end-to-end RAG',
      'retry_policy':'Six first calls, then at most two second proof attempts for unresolved/rejected results; no transport/unknown-charge retry.'})
    print('PREPARED: authenticated saved A contexts; actual feature dependencies validated; conservative 8-call forecast',forecast,flush=True)


def evaluate(arm,raw,q,sources):
    result=evaluate_source_bound(ROOT,raw,q,sources)
    if result is not None and arm=='CANDIDATE':result['operand_binding_verification']=verify_operand_bindings(q,result,sources)
    return result


def run_one(arm,q,budget,limits,attempts):
    sources=[packet(s) for s in read(OUT/'packets'/arm/(q.id+'.json'))]
    control=read(OUT/'native_controls.json')[q.id]
    completion=ProofCompletion(budget,limits,TAGS[arm],q.id)
    start=time.perf_counter()
    try:
        result=refine(q,control,sources,completion,max_attempts=attempts,system=SPAN_SYSTEM,
          prompt_builder=partial(source_prompt,ROOT),proof_evaluator=partial(evaluate,arm),reject_native_fallback=arm=='CANDIDATE')
        result=serialize_answer(q,result)
    except EvidenceError as e:
        # Preserve rejected generated proofs, explicitly represent unresolved output.
        result={'id':q.id,'status':'unresolved','submission':{'id':q.id,'answer_value':'is_blank','answer_unit':q.answer_unit,
          'ref_id':'[]','explanation':'Generated proof rejected by source-bound validation.'},'verification':'rejected_model_proof',
          'proof_attempts':getattr(e,'proof_attempts',[]),'rejection':str(e),'native_control':control['submission'],
          'evidence':[asdict(s) for s in sources],'recovery_trace':getattr(e,'recovery_trace',None)}
    result.update(arm=arm,scientific_calls=completion.calls,elapsed_seconds=time.perf_counter()-start,
      actual_model_inference=True,fresh_native_inference=False,fresh_retrieval=False,source_context='authenticated saved A plus candidate-only verified geometry',
      policy_sha256=file_hash(OUT/f'policy_{arm}.json'),authorization_sha256=file_hash(OUT/'authorization.json'))
    save(OUT/'predictions'/arm/(q.id+'.json'),safe_json(result))
    print(q.id,arm,result['status'],result['submission']['answer_value'],'calls',len(completion.calls),flush=True)
    return result


def execute():
    current_worker_check();load_openrouter(ROOT)
    budget=PilotBudget();limits=WaferLimit(**budget.approval['limits'])
    questions=[Question.from_dict(q) for q in read(OUT/'inputs.json')]
    with run_lock(OUT):
        results={}
        for q in questions:
          for arm in TAGS:
            path=OUT/'predictions'/arm/(q.id+'.json')
            results[q.id,arm]=read(path) if path.exists() else run_one(arm,q,budget,limits,1)
        retries=0
        for q in questions:
          # Prioritize targeted q222, then regressions, within the same proof contract.
          for arm in ['CANDIDATE','CONTROL']:
            result=results[q.id,arm]
            unresolved=result.get('verification') in {'unverified_native_fallback','rejected_model_proof'} or result['status']=='unresolved'
            if not unresolved or retries>=2:continue
            previous=[e for e in scoped(budget._read(),budget.baseline) if e['candidate']==TAGS[arm] and e['question_id']==q.id]
            if len(previous)>=2:continue
            results[q.id,arm]=run_one(arm,q,budget,limits,2);retries+=1
        fresh=scoped(budget._read(),budget.baseline)
        save(OUT/'prediction_freeze.json',{'predictions':{i+'/'+arm:file_hash(OUT/'predictions'/arm/(i+'.json')) for i in IDS for arm in TAGS},
          'authorization_sha256':file_hash(OUT/'authorization.json'),'fresh_entries':fresh,'new_physical_requests':len(fresh),
          'actual_cost':str(sum((money(e.get('actual_cost',0)) for e in fresh),Decimal(0))),
          'conservative_exposure':str(sum((money(e['reservation_dollars']) for e in fresh),Decimal(0))),
          'reserve_untouched':'0.05','proof_retry_calls':retries})
    print('PAID PILOT COMPLETE:',len(fresh),'new requests; actual',sum((money(e.get('actual_cost',0)) for e in fresh),Decimal(0)),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);a=p.parse_args()
    if a.action=='prepare':prepare()
    else:execute()
