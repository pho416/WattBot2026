import json
from repro.m1_scn import auto_p3_safe_dispatch as d
rows=d.frozen_requests()
if d.LIVE_LEDGER.exists():raise RuntimeError('existing execution ledger; reconcile before resuming')
if any((d.P/x).exists() for x in ('AUTO_P3_8Q_RESPONSES.jsonl','AUTO_P3_8Q_EXECUTION_LEDGER.json')):raise RuntimeError('legacy execution artifacts')
assert d.historical_committed()==d.PRIOR
d.LIVE_DISPATCH_ENABLED=True
for row in rows:
 try:
  r=d.live_dispatch_one(row)
  c=(r.get('choices') or [{}])[0]
  print(json.dumps({'question_id':row['question_id'],'order':row['ordering'],'cost':r.get('usage',{}).get('cost'),'finish':c.get('finish_reason'),'provider':r.get('provider'),'response_id':r.get('id')}),flush=True)
 except Exception as exc:
  print(json.dumps({'status':'STOP','question_id':row['question_id'],'order':row['ordering'],'error_type':type(exc).__name__,'error':str(exc)[:300]}),flush=True);break
