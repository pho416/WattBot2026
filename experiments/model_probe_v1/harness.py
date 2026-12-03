"""Isolated opt-in OpenRouter probe. No transport runs without explicit --live.

The caller must supply an authorized cohort, fresh endpoint limits and prices,
a hard cap, and an exclusive new ledger. No retries or automatic continuation.
"""
import argparse, copy, fcntl, gzip, hashlib, json, os, re, sys, urllib.request
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from experiments.m1_scope_and_citation_v1.scope_prompt_v2 import make_scope_v2_request
from repro.stage15.stage15_runner import parse_native_answer, _load_openrouter_key
from repro.stage17.submit_pipeline import validate_and_ground_citations, load_metadata_index
import Score as scorer

ARCHIVE=ROOT/'outputs/research/cp_full60_stability_prep_20261128/FROZEN_60_PINNED_REQUESTS.jsonl.gz'
ARCHIVE_SHA='f4bea97d37088d2db3fe55b4767774c7dba2f094fed3131e666b876a75f20956'
EXPOSED_RESULTS=ROOT/'outputs/research/cp_full60_stability_prep_20261128/STABILITY_59_F1_RESULTS.json'
GOLD=ROOT/'outputs/research/cp_offline_review_20261128/gold_exposed_60.json'
# Reconciled through candidate_v2_preprod_verify_20261201, q057 counted once.
PRIOR=Decimal('0.647068157')
BUDGET_LEDGER=ROOT/'outputs/research/model_probe_shared_budget.json'

def load_frozen(qids):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=ARCHIVE_SHA: raise ValueError('frozen archive hash mismatch')
    exposed={x['question_id'] for x in json.loads(EXPOSED_RESULTS.read_text())['questions']}
    if not qids or len(qids)!=len(set(qids)) or not set(qids)<=exposed: raise ValueError('question outside exposed cohort or duplicate')
    out={}
    with gzip.open(ARCHIVE,'rt') as f:
        for line in f:
            if not any('"question_id": "'+q+'"' in line or '"question_id":"'+q+'"' in line for q in qids): continue
            row=json.loads(line)
            if row['question_id'] in qids:out[row['question_id']]=row['request']
    if set(out)!=set(qids):raise ValueError('missing frozen requests')
    return out

def make_request(original, model, prompt_variant, provider, in_price, out_price):
    if not model or not provider:raise ValueError('explicit model and provider required')
    body=copy.deepcopy(original) if prompt_variant=='baseline' else make_scope_v2_request(original,enabled=True)
    if prompt_variant not in ('baseline','m1_scope_v2'):raise ValueError('unknown prompt variant')
    body['model']=model
    body['provider']={'only':[provider],'allow_fallbacks':False,'max_price':{'prompt':float(in_price),'completion':float(out_price),'request':0}}
    return body

def evaluate(original, raw, gold, metadata):
    msg=original['messages'][1]['content'];question=msg.split('Question: ',1)[1].split('\n\nContext:',1)[0].strip();unit=json.loads(msg.split('Additional info (JSON): ',1)[1].split('\n',1)[0])['answer_unit']
    parsed=parse_native_answer(raw,question,unit,deterministic_v2=True)
    visible=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)',msg));grounded,receipt=validate_and_ground_citations(parsed,visible_refs=visible,metadata_index=metadata)
    bits=scorer.row_bits(gold,grounded);p,r,f=scorer.ref_prf(gold['ref_id'],grounded['ref_id'])
    return {'parsed':parsed,'grounded':grounded,'grounding':receipt,'precision':p,'recall':r,'f1':f,'official_score':.75*bits['val']+.2*f+.05*bits['na']}

def _save(path, state):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w') as f:json.dump(state,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,path);fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def verify_endpoint(model,route,input_price,output_price,context):
    url='https://openrouter.ai/api/v1/models/'+model+'/endpoints'
    with urllib.request.urlopen(url,timeout=30) as f:data=json.load(f)
    found=[x for x in data['data']['endpoints'] if x.get('tag')==route and x.get('status')==0]
    if len(found)!=1:raise ValueError('provider endpoint unavailable or ambiguous')
    e=found[0];p=e['pricing'];inp=Decimal(p['prompt']);out=Decimal(p['completion']);fee=Decimal(p.get('request','0'))
    if not all(v.is_finite() and v>=0 for v in (inp,out,fee)) or inp>input_price/Decimal(1000000) or out>output_price/Decimal(1000000) or fee!=0 or int(e['context_length'])<context or int(e['max_completion_tokens'])<8192:raise ValueError('endpoint exceeds verified price/context/output ceiling')
    for k in ('input_cache_read','input_cache_write','input_cache_write_1h'):
        if k in p and p[k] is not None:
            cache_price=Decimal(str(p[k]))
            if not cache_price.is_finite() or cache_price<0 or cache_price>input_price/Decimal(1000000):raise ValueError('cache pricing exceeds input ceiling')
    if p.get('overrides'):raise ValueError('tiered pricing requires explicit model-specific review')
    return e

def _run_locked(qids,requests,model,variant,route,prices,cap,reservation,context_limit,ledger,transport,verify,budget_path,budget):
    if ledger.exists():raise ValueError('existing ledger; no automatic resume')
    inp,out=prices
    if any(not x.is_finite() or x<0 for x in (inp,out,cap,reservation)) or context_limit<1 or reservation<(Decimal(context_limit)*inp+Decimal(8192)*out)/Decimal(1000000):raise ValueError('invalid prices or insufficient conservative reservation')
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(ROOT.parent/'wattbot_external/runtime/m1_scn_tokenizer/m1_scn_tokenizer.json'))
    for q in qids:
        body=make_request(requests[q],model,variant,route,inp,out)
        local_count=sum(len(tokenizer.encode(m['content'],add_special_tokens=False).ids) for m in body['messages'])
        if local_count+2048>context_limit:raise ValueError('estimated input plus framing exceeds reservation ceiling')
    ledger.parent.mkdir(parents=True,exist_ok=True);state={'prior':budget['committed'],'cap':str(cap),'reservation':str(reservation),'entries':[],'status':'running'};_save(ledger,state)
    golds=json.loads(GOLD.read_text());metadata=load_metadata_index()
    for q in qids:
        spent=Decimal(budget['committed'])
        if spent+reservation>cap:state.update(status='budget_interruption',reason='reservation exceeds cap');_save(ledger,state);return state
        try:verified=verify(model,route,inp,out,context_limit)
        except Exception as ex:state.update(status='endpoint_failure',reason=type(ex).__name__+': '+str(ex));_save(ledger,state);return state
        body=make_request(requests[q],model,variant,route,inp,out);wire=json.dumps(body,ensure_ascii=False).encode();budget['pending']={'ledger':str(ledger.resolve()),'question_id':q,'reservation':str(reservation)};_save(budget_path,budget);entry={'question_id':q,'status':'reserved','committed_before':str(spent),'reservation':str(reservation),'request':body,'wire_sha256':hashlib.sha256(wire).hexdigest(),'estimated_cost_ceiling':str(reservation)};state['entries'].append(entry);_save(ledger,state)
        try:
            response=transport(body);entry['response']=response;entry['usage']=response.get('usage');cost=Decimal(str(response['usage']['cost']))
            if not cost.is_finite() or cost<0 or cost>reservation or response.get('model')!=model or response.get('provider')!=verified.get('provider_name') or len(response.get('choices',[]))!=1:raise ValueError('invalid cost or response identity')
            budget.update(committed=str(spent+cost),pending=None);_save(budget_path,budget)
            entry.update(status='settled',actual_cost=str(cost),committed_after=str(spent+cost));_save(ledger,state)
            if int(response['usage']['prompt_tokens'])>context_limit:raise ValueError('actual input exceeded reservation ceiling')
            choice=response['choices'][0];entry['finish_reason']=choice.get('finish_reason');entry['raw_output']=choice.get('message',{}).get('content','');_save(ledger,state)
            if entry['finish_reason']!='stop':raise ValueError('non-stop finish')
            entry['evaluation']=evaluate(requests[q],entry['raw_output'],golds[q],metadata);_save(ledger,state)
        except Exception as ex:
            if entry['status']=='reserved':entry['status']='uncertain'
            state.update(status='failure',reason=type(ex).__name__+': '+str(ex));_save(ledger,state);return state
    state['status']='completed';_save(ledger,state);return state

def run(qids,requests,model,variant,route,prices,cap,reservation,context_limit,ledger,transport,verify, *, budget_ledger=None, prior_override=None):
    """Serialize all runs on a shared authoritative ledger; pending holds fail closed."""
    if prior_override is not None and budget_ledger is None:
        raise ValueError('prior override requires explicit test budget ledger')
    budget_path=Path(budget_ledger) if budget_ledger is not None else BUDGET_LEDGER
    floor=PRIOR if prior_override is None else Decimal(prior_override)
    if not floor.is_finite() or floor<0:
        raise ValueError('invalid prior')
    budget_path.parent.mkdir(parents=True,exist_ok=True)
    lock_path=budget_path.with_suffix(budget_path.suffix+'.lock')
    with lock_path.open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            if budget_path.exists():
                budget=json.loads(budget_path.read_text())
                committed=Decimal(budget['committed'])
                if not committed.is_finite() or committed<floor:
                    raise ValueError('shared ledger below reconciled prior')
                if budget.get('pending'):
                    raise RuntimeError('unresolved shared reservation')
            else:
                budget={'committed':str(floor),'pending':None}
                _save(budget_path,budget)
            return _run_locked(qids,requests,model,variant,route,prices,cap,reservation,context_limit,ledger,transport,verify,budget_path,budget)
        finally:
            fcntl.flock(lock,fcntl.LOCK_UN)

def live_transport(body):
    wire=json.dumps(body,ensure_ascii=False).encode();request=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=wire,method='POST',headers={'Authorization':'Bearer '+_load_openrouter_key(),'Content-Type':'application/json','X-Title':'isolated-model-probe'} )
    with urllib.request.urlopen(request,timeout=180) as response:return json.load(response)

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--prompt-variant',choices=('baseline','m1_scope_v2'),required=True);p.add_argument('--qids',nargs='+',required=True);p.add_argument('--live',action='store_true');p.add_argument('--provider');p.add_argument('--input-usd-per-million',type=Decimal);p.add_argument('--output-usd-per-million',type=Decimal);p.add_argument('--cap',type=Decimal);p.add_argument('--reservation',type=Decimal);p.add_argument('--context-limit',type=int);p.add_argument('--ledger',type=Path);a=p.parse_args()
    frozen=load_frozen(a.qids)
    if not a.live:
        print(json.dumps({'status':'OFFLINE_ONLY','questions':a.qids,'model':a.model,'prompt_variant':a.prompt_variant,'paid_calls':0}));return
    if any(v is None for v in (a.provider,a.input_usd_per_million,a.output_usd_per_million,a.cap,a.reservation,a.context_limit,a.ledger)):p.error('live requires provider, prices, cap, reservation, context limit and new ledger')
    print(json.dumps(run(a.qids,frozen,a.model,a.prompt_variant,a.provider,(a.input_usd_per_million,a.output_usd_per_million),a.cap,a.reservation,a.context_limit,a.ledger,live_transport,verify_endpoint),ensure_ascii=False))
if __name__=='__main__':main()
