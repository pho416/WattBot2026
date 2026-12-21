"""Explicitly authorized, sequential M1 constructor diagnostic; no retries."""
import gzip,hashlib,json,re,sys,urllib.request
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn.m1_constructor_adapter import adapt_constructor,assemble_resolver
from repro.m1_scn.prepare_phase_d import PHASE_D_SYSTEM_PROMPT
O=Path('outputs/research/llm_option_constructor_diagnostic_20261128'); P=d.P
LEDGER=O/'M1_CONSTRUCTOR_EXECUTION_LEDGER.json'; PLAN=O/'M1_CONSTRUCTOR_RESOLVER_PLAN.json'; SEAL=O/'M1_CONSTRUCTOR_RESOLVER_PLAN.sha256'
CAP=Decimal('.235'); PRIOR=Decimal('.139112496'); MODEL=d.MODEL

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prior_committed():
    base=d.historical_committed(); f=P/'AUTO_P3_REMEDIATED_EXECUTION_LEDGER.json';x=json.loads(f.read_text());entries=x['entries']
    if len(entries)!=8 or any(e['status']!='completed' for e in entries):raise RuntimeError('prior P3 liabilities unresolved')
    total=base+sum((Decimal(e['cost']) for e in entries),Decimal(0))
    if total!=PRIOR:raise RuntimeError('historical committed amount changed')
    return total

def frozen():
    m=json.loads((O/'M1_CONSTRUCTOR_12Q_MANIFEST.json').read_text())
    files=[(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz','constructor_archive_sha256'),(O/'CONSTRUCTOR_PROMPT.txt','prompt_sha256'),(O/'PRIVATE_CANDIDATE_ALIAS_MAPPING.json','private_alias_sha256'),(P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json','base_mapping_sha256'),(Path('archive/repro/m1_scn/m1_constructor_adapter.py'),'adapter_sha256')]
    for path,k in files:
        if sha(path)!=m[k]:raise RuntimeError('frozen input changed: '+str(path))
    if hashlib.sha256(PHASE_D_SYSTEM_PROMPT.encode()).hexdigest()!=m['resolver_system_prompt_sha256']:raise RuntimeError('resolver prompt changed')
    with gzip.open(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz','rt') as f:rows=[json.loads(x) for x in f]
    if len(rows)!=4:raise RuntimeError('incorrect frozen constructor count')
    for r,meta in zip(rows,m['requests'][:4]):
        wire=json.dumps(r['request'],ensure_ascii=False).encode()
        if r['canonical_sha256']!=digest(r['request']) or r['wire_sha256']!=hashlib.sha256(wire).hexdigest() or any(r[k]!=meta[k] for k in ('question_id','canonical_sha256','wire_sha256','wire_bytes')):raise RuntimeError('constructor identity mismatch')
    return m,rows

def endpoint():
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/'+MODEL+'/endpoints',timeout=30) as f:return d.validate_endpoint(json.load(f))

def dispatch(rows,sequence):
    d.PRIOR=PRIOR;d.CAP=CAP;d.LIVE_DISPATCH_ENABLED=True
    existing=json.loads(LEDGER.read_text())['entries'] if LEDGER.exists() else []
    if any(e['status']!='completed' for e in existing):raise RuntimeError('unresolved reservation, no retries')
    done={e['sha'] for e in existing}
    for row in rows:
        if row['canonical_sha256'] in done:continue
        endpoint()
        r={'request':row['request'],'sha':row['canonical_sha256'],'wire_sha':row['wire_sha256']}
        try:
            response=d._dispatch_one(LEDGER,r,d.live_transport,check_prior=prior_committed,sequence=sequence)
            c=(response.get('choices') or [{}])[0];print(json.dumps({'qid':row['question_id'],'stage':row['stage'],'ordering':row.get('ordering'),'cost':response['usage']['cost'],'finish':c.get('finish_reason'),'response_id':response.get('id')}),flush=True)
        except Exception as exc:
            print(json.dumps({'status':'STOP','qid':row['question_id'],'stage':row['stage'],'ordering':row.get('ordering'),'error_type':type(exc).__name__,'reason':str(exc)[:250]}),flush=True);return False
    return True

def freeze_resolvers(rows):
    if PLAN.exists() or SEAL.exists():raise RuntimeError('resolver plan already exists; do not overwrite')
    state=json.loads(LEDGER.read_text());entries={e['sha']:e for e in state['entries']}
    if len(entries)!=4 or any(entries.get(r['canonical_sha256'],{}).get('status')!='completed' for r in rows):raise RuntimeError('constructor phase incomplete')
    cp={r['question_id']:r['request'] for r in map(json.loads,gzip.open(P/'FROZEN_60_PINNED_REQUESTS.jsonl.gz','rt')) if r['question_id'] in {x['question_id'] for x in rows}}
    aliases=json.loads((O/'PRIVATE_CANDIDATE_ALIAS_MAPPING.json').read_text())['cases'];old=json.loads((P/'AUTO_P3_REMEDIATED_OPTION_MAPPING.json').read_text())['cases'];plans=[];audit={}
    for row in rows:
        q=row['question_id'];c=(entries[row['canonical_sha256']]['response'].get('choices') or [{}])[0];txt=(c.get('message') or {}).get('content');user=cp[q]['messages'][1]['content']
        try:
            if c.get('finish_reason')!='stop':raise ValueError('constructor truncated')
            result=json.loads(txt); pool=row['request']['messages'][1]['content'].split('Candidate paths (neutral IDs):\n',1)[1].split('\n\nReturn the requested constructor JSON:',1)[0];paths=json.loads(pool)
            question=re.search(r'\nQuestion: (.*?)\n\nContext:',user,re.S).group(1);unit=json.loads(re.search(r'Additional info \(JSON\): (\{[^\n]+\})',user).group(1))['answer_unit'];source_ids=set(re.findall(r'\[ref_id=([A-Za-z0-9_.-]+)\]',user))
            options=adapt_constructor(result,question,paths,aliases[q],old[q]['options'],source_ids);pair=[]
            for order in ('forward','reverse'):
                body=assemble_resolver(question,unit,user,result,options,paths,MODEL,order);wire=json.dumps(body,ensure_ascii=False).encode();pair.append({'question_id':q,'stage':'resolver','ordering':order,'canonical_sha256':digest(body),'wire_sha256':hashlib.sha256(wire).hexdigest(),'wire_bytes':len(wire),'request':body})
            plans.extend(pair);audit[q]={'status':'valid','options':options,'constructor_output':result,'option_count':len(options),'replacement_eligible_count':sum(bool(x['mapping'].get('replacement_eligible')) for x in options)}
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,json.JSONDecodeError) as exc:audit[q]={'status':'invalid_preserve_e5','error_type':type(exc).__name__,'reason':str(exc)[:300]}
    payload={'schema':'m1-constructor-dependent-resolvers-v1','constructor_archive_sha256':sha(O/'M1_CONSTRUCTOR_4Q_REQUESTS.jsonl.gz'),'constructor_ledger_sha256':sha(LEDGER),'prior_committed_usd':str(PRIOR),'cap_usd':str(CAP),'audit':audit,'requests':plans}
    d._save(PLAN,payload);SEAL.write_text(sha(PLAN)+'\n');print('FROZEN',len(plans),'resolver requests',sha(PLAN),flush=True)
    committed=PRIOR+sum(Decimal(e['cost']) for e in state['entries']); print('BUDGET committed',committed,'next_reservation',d.RES,'headroom',CAP-committed,'remaining_requests',len(plans),flush=True)
    return payload

def main():
    if sys.argv[1:]!=['--authorized-live']:raise RuntimeError('Explicit authorized-live invocation required')
    m,rows=frozen();prior_committed()
    if LEDGER.exists() or PLAN.exists() or SEAL.exists():raise RuntimeError('existing run: reconcile manually; no automatic restart')
    if PRIOR+d.RES>CAP:raise RuntimeError('first reservation exceeds cap')
    e=endpoint();print('ENDPOINT',e['tag'],e['status'],e['pricing'],'prior',PRIOR,'cap',CAP,flush=True)
    for row in rows:row['stage']='constructor'
    seq=[r['canonical_sha256'] for r in rows]
    if not dispatch(rows,seq):return
    plan=freeze_resolvers(rows)
    if sha(PLAN)!=SEAL.read_text().strip():raise RuntimeError('resolver plan hash mismatch')
    seq += [r['canonical_sha256'] for r in plan['requests']]
    for r in plan['requests']:
        if sha(PLAN)!=SEAL.read_text().strip():raise RuntimeError('resolver plan hash mismatch')
        if not dispatch([r],seq):return
    print('FINISHED',flush=True)
if __name__=='__main__':main()
