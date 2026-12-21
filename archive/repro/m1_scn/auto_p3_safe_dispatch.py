"""Fail-closed P3 dispatcher. No live operation until a future code-level authorization."""
import json,os,fcntl,hashlib,gzip,urllib.request
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest

CAP=Decimal('.185'); PRIOR=Decimal('.110991636'); RES=Decimal('.045940736')
LIVE_DISPATCH_ENABLED=False
MODEL='deepseek/deepseek-v4.1-flash-1017'
ROOT=Path(__file__).resolve().parents[3]
P=ROOT/'outputs/research/cp_full60_stability_prep_20261128'
HIST=ROOT/'outputs/research/post_oracle_cp_60q_prep_20261127/CP_60Q_WAFER_EXECUTION_LEDGER.json'
LIVE_LEDGER=P/'AUTO_P3_REMEDIATED_EXECUTION_LEDGER.json'
ARCHIVE_SHA='9848890f235a7480171b9b644d72128ed911f0c811194b19b471ad0a3481848c'
MAPPING_SHA='5616ef08f3be4deec8db3c54c09b490780c48a7d9fe321c86788116facf20a2f'
LEDGERS=('PHASE_B_EXECUTION_LEDGER.json','PHASE_B2_EXECUTION_LEDGER.json','PHASE_C_EXECUTION_LEDGER.json','P4_EXECUTION_LEDGER.json','P4_C2_EXECUTION_LEDGER.json','P3_PILOT_12_EXECUTION_LEDGER.json','P3_Q009_16K_EXECUTION_LEDGER.json')

def historical_committed(expected=Decimal('.110991636')):
    hist=json.loads(HIST.read_text()); unresolved=[e for e in hist['entries'] if e['status'] not in ('completed','cancelled')]
    if len(unresolved)!=1 or Decimal(unresolved[0]['reserved_usd'])!=Decimal('.008842312') or not any(row[0]=='q057' for row in unresolved[0]['rows']):raise RuntimeError('q057 liability mismatch')
    total=Decimal('.008842312')
    for name in LEDGERS:
        entries=json.loads((P/name).read_text())['entries']
        if any(e['status'] not in ('completed','cancelled') for e in entries):raise RuntimeError('historical unresolved liability')
        for e in entries:
            if e['status']=='completed':
                cost=Decimal(e['actual_cost_usd'])
                if not cost.is_finite() or cost<0:raise RuntimeError('invalid historical cost')
                total+=cost
    if total!=expected:raise RuntimeError('historical committed spend changed')
    return total

def frozen_requests():
    archive=P/'AUTO_P3_REMEDIATED_8_REQUESTS.jsonl.gz';mapping=P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json'
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=ARCHIVE_SHA or hashlib.sha256(mapping.read_bytes()).hexdigest()!=MAPPING_SHA:raise RuntimeError('frozen artifact changed')
    with gzip.open(archive,'rt',encoding='utf8') as f:rows=[json.loads(line) for line in f]
    if len(rows)!=8 or [(r['question_id'],r['ordering']) for r in rows]!=[(q,d) for q in ('q009','q029','q004','q086') for d in ('forward','reverse')]:raise RuntimeError('frozen sequence changed')
    return rows

def validate_endpoint(data):
    endpoints=[e for e in data['data']['endpoints'] if e.get('tag')=='wafer/us' and e.get('provider_name')=='Wafer']
    if len(endpoints)!=1:raise ValueError('pinned endpoint unavailable')
    e=endpoints[0];pricing=e['pricing']
    prompt=Decimal(pricing['prompt']);completion=Decimal(pricing['completion']);per_request=Decimal(pricing.get('request','0'))
    if (not all(v.is_finite() and v>=0 for v in (prompt,completion,per_request)) or e.get('status')!=0
        or prompt>Decimal('.000000036') or completion>Decimal('.0000005') or per_request!=0
        or int(e['context_length'])<1048576 or int(e['max_completion_tokens'])<16384):raise ValueError('endpoint limits or pricing incompatible')
    return e

def live_transport(request,title='CP-auto-p3'):
    # Uses the same exact OpenRouter urllib transport and serializer as the validated 59q runner.
    if not LIVE_DISPATCH_ENABLED:raise RuntimeError('LIVE DISPATCH DISABLED')
    from wattbot.generation.native_answer import _load_openrouter_key
    body=request['request'];wire=json.dumps(body,ensure_ascii=False).encode()
    req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',data=wire,method='POST',headers={'Authorization':'Bearer '+_load_openrouter_key(),'Content-Type':'application/json','HTTP-Referer':'https://wattbot2026.local','X-Title':title})
    with urllib.request.urlopen(req,timeout=180) as response:return json.load(response)

def live_dispatch_one(row):
    if not LIVE_DISPATCH_ENABLED:raise RuntimeError('LIVE DISPATCH DISABLED')
    if any((P/name).exists() for name in ('AUTO_P3_8Q_RESPONSES.jsonl','AUTO_P3_8Q_EXECUTION_LEDGER.json')):raise RuntimeError('legacy P3 execution artifacts require reconciliation')
    rows=frozen_requests();match=[r for r in rows if r['canonical_sha256']==row.get('canonical_sha256') and r['wire_sha256']==row.get('wire_sha256')]
    if len(match)!=1 or row!=match[0]:raise ValueError('request is not an exact frozen body')
    # A read-only endpoint check is required at execution time; this is not called in preparation.
    url='https://openrouter.ai/api/v1/models/'+MODEL+'/endpoints'
    with urllib.request.urlopen(url,timeout=30) as f:validate_endpoint(json.load(f))
    req={'request':row['request'],'sha':row['canonical_sha256'],'wire_sha':row['wire_sha256']}
    return _dispatch_one(LIVE_LEDGER,req,live_transport,check_prior=historical_committed,sequence=[r['canonical_sha256'] for r in rows])


def main():
    raise RuntimeError('LIVE DISPATCH DISABLED: explicit new authorization and semantic eligibility review required')

def _save(path,data):
    path=Path(path);tmp=path.with_suffix('.tmp')
    with tmp.open('w') as f:json.dump(data,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def _dispatch_one(path,request,send,check_prior=None,sequence=None,expected_max_tokens=16384,reservation=None):
    """Durably reserve before the transport and retain uncertainty after any exception."""
    reservation=RES if reservation is None else Decimal(reservation)
    if reservation<=0 or not reservation.is_finite():raise ValueError('invalid reservation')
    minimum=Decimal(1048576)*Decimal('.000000036')+Decimal(expected_max_tokens)*Decimal('.0000005')
    if reservation<minimum:raise ValueError('reservation below verified full-context ceiling')
    body=request['request'];wire=json.dumps(body,ensure_ascii=False).encode()
    if digest(body)!=request['sha'] or hashlib.sha256(wire).hexdigest()!=request['wire_sha']:
        raise ValueError('request identity mismatch')
    provider=body.get('provider') or {}
    if (body.get('model')!=MODEL or body.get('temperature')!=0.0 or body.get('reasoning')!={'effort':'medium'} or provider.get('only')!=['wafer/us'] or provider.get('allow_fallbacks') is not False
            or provider.get('max_price')!={'prompt':0.036,'completion':0.5,'request':0}
            or body.get('max_tokens')!=expected_max_tokens or len(wire)>256000):
        raise ValueError('routing, token or wire guard failed')
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with (p.parent/(p.name+'.lock')).open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if check_prior is not None and check_prior()!=PRIOR:raise RuntimeError('prior mismatch')
        state=json.loads(p.read_text()) if p.exists() else {'prior_including_q057':str(PRIOR),'cap':str(CAP),'entries':[]}
        if Decimal(state['prior_including_q057'])!=PRIOR or Decimal(state['cap'])!=CAP:raise ValueError('ledger budget identity mismatch')
        if any(x['status'] not in ('completed','cancelled') for x in state['entries']):raise RuntimeError('unresolved request; no retry')
        if any(x['sha']==request['sha'] for x in state['entries']):raise RuntimeError('duplicate request; no retry')
        if sequence is not None:
            completed=[e['sha'] for e in state['entries'] if e['status']=='completed']
            if len(completed)>=len(sequence) or completed!=sequence[:len(completed)] or sequence[len(completed)]!=request['sha']:raise RuntimeError('frozen sequence mismatch')
        committed=PRIOR+sum((Decimal(x['cost']) if x['status']=='completed' else Decimal(x['reservation']) for x in state['entries'] if x['status']!='cancelled'),Decimal(0))
        if committed+reservation>CAP:raise RuntimeError('hard cap exceeded')
        state['entries'].append({'sha':request['sha'],'status':'reserved','reservation':str(reservation)});_save(p,state)
        try:
            response=send(request);cost=Decimal(str(response['usage']['cost']))
            if not cost.is_finite() or cost<0 or cost>reservation or response.get('provider')!='Wafer' or response.get('model')!=body['model']:raise ValueError('invalid provider or cost')
            state['entries'][-1].update(status='completed',cost=str(cost),response=response);_save(p,state);return response
        except BaseException:
            state['entries'][-1]['status']='uncertain';_save(p,state);raise


def mock_dispatch_one(path,request,send):
    return _dispatch_one(path,request,send)
