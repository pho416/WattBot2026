"""Six frozen capability requests under an explicitly authorized sequential cap."""
import gzip,hashlib,json,sys,urllib.request
from decimal import Decimal
from pathlib import Path
from wattbot.common import digest
from repro.m1_scn import auto_p3_safe_dispatch as d
from repro.m1_scn import run_m1_constructor_diagnostic as prior_run
O=Path('outputs/research/capability_first_diagnostic_20261128');LEDGER=O/'CAPABILITY_PILOT_EXECUTION_LEDGER.json';CAP=Decimal('.235');PRIOR=Decimal('.176179676');RES=Decimal('.041844736')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def prior_committed():
 prior=prior_run.prior_committed();x=json.loads((prior_run.LEDGER).read_text())['entries']
 if len(x)!=12 or any(e['status']!='completed' for e in x):raise RuntimeError('prior M1 diagnostic has unresolved reservations')
 total=prior+sum((Decimal(e['cost']) for e in x),Decimal(0))
 if total!=PRIOR:raise RuntimeError('prior committed spend changed')
 return total

def frozen():
 seal=json.loads((O/'FREEZE_MANIFEST.json').read_text())
 for name,h in seal['files_sha256'].items():
  if sha(O/name)!=h:raise RuntimeError('frozen file changed: '+name)
 m=json.loads((O/'CAPABILITY_PILOT_MANIFEST.json').read_text());c=json.loads((O/'SOURCE_GROUNDED_CONTRASTS.json').read_text());system=(O/'PILOT_SYSTEM_PROMPT.txt').read_text()
 with gzip.open(O/'CAPABILITY_PILOT_REQUESTS.jsonl.gz','rt') as f:rows=[json.loads(x) for x in f]
 if len(rows)!=6 or len(c['pairs'])!=48:raise RuntimeError('request count mismatch')
 expected={x['pair_id']:x for x in c['pairs']}
 for row,meta in zip(rows,m['requests']):
  b=row['request'];wire=json.dumps(b,ensure_ascii=False).encode();p=b['provider']
  if (digest(b)!=row['canonical_sha256'] or hashlib.sha256(wire).hexdigest()!=row['wire_sha256'] or row['canonical_sha256']!=meta['canonical_sha256'] or row['wire_sha256']!=meta['wire_sha256'] or len(wire)!=row['wire_bytes'] or b['messages'][0]['content']!=system or b['model']!=d.MODEL or b['max_tokens']!=8192 or b['reasoning']!={'effort':'medium'} or b['temperature']!=0 or p!={'only':['wafer/us'],'allow_fallbacks':False,'max_price':{'prompt':.036,'completion':.5,'request':0}}):raise RuntimeError('request identity/routing mismatch')
  msg=b['messages'][1]['content'];prefix='Source passages and question pairs:\n'
  if not msg.startswith(prefix):raise RuntimeError('unexpected request serialization')
  payload=json.loads(msg[len(prefix):]);
  if set(payload)!={'passages','pairs'} or len(payload['pairs'])!=8:raise RuntimeError('invalid model payload')
  for q in payload['pairs']:
   if set(q) not in ({'pair_id','source_passage_id','question_a','question_b'},{'pair_id','source_passage_id','question_a','question_b','quote_options'}):raise RuntimeError('label or unexpected field in model payload')
   x=expected[q['pair_id']];src=c['passages'][x['source_passage_id']]
   if x['capability']!=row['capability'] or any(q[k]!=x[k] for k in ('source_passage_id','question_a','question_b')) or payload['passages'][q['source_passage_id']]!={'source_id':src['source_id'],'passage':src['passage']} or q.get('quote_options')!=x.get('quote_options'):raise RuntimeError('payload differs from frozen contrast')
 return rows

def endpoint():
 with urllib.request.urlopen('https://openrouter.ai/api/v1/models/'+d.MODEL+'/endpoints',timeout=30) as f:return d.validate_endpoint(json.load(f))

def main():
 if sys.argv[1:]!=['--authorized-live']:raise RuntimeError('authorized invocation required')
 rows=frozen();prior_committed()
 if LEDGER.exists():raise RuntimeError('existing ledger; no automatic restart')
 if PRIOR+RES>CAP:raise RuntimeError('first reservation exceeds cap')
 e=endpoint();print('ENDPOINT',e['tag'],e['status'],e['pricing'],'prior',PRIOR,'cap',CAP,flush=True)
 d.PRIOR=PRIOR;d.CAP=CAP;d.LIVE_DISPATCH_ENABLED=True;seq=[r['canonical_sha256'] for r in rows]
 for row in rows:
  try:
   endpoint();req={'request':row['request'],'sha':row['canonical_sha256'],'wire_sha':row['wire_sha256']};response=d._dispatch_one(LEDGER,req,lambda x:d.live_transport(x,title='CP-capability-diagnostic'),check_prior=prior_committed,sequence=seq,expected_max_tokens=8192,reservation=RES);choice=(response.get('choices') or [{}])[0]
   print(json.dumps({'capability':row['capability'],'cost':response['usage']['cost'],'finish':choice.get('finish_reason'),'response_id':response.get('id')}),flush=True)
  except Exception as exc:
   print(json.dumps({'status':'STOP','capability':row['capability'],'error_type':type(exc).__name__,'reason':str(exc)[:200]}),flush=True);return
 print('FINISHED',flush=True)
if __name__=='__main__':main()
