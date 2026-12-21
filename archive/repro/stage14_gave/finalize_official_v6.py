"""Freeze exact locally prepared comparison schedule; never dispatch."""
import copy,hashlib,json,pathlib,sys
from decimal import Decimal
sys.path.insert(0,str(pathlib.Path.cwd()))
from wattbot.generation.openrouter_resume import WaferLimit
p=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2');cohort=json.loads((p/'COHORT_INPUTS_FROZEN.json').read_text());cfg=json.loads(pathlib.Path('outputs/research/stage13_table_raster_research/stage13_20261124/builder_protocol/protocol.json').read_text())['limits'];limit=WaferLimit(**cfg);groups={};details=[]
for q in cohort['questions']:
 qid=q['id'];n=json.loads((p/'native'/f'{qid}.json').read_text());a=n['arm_A_body']
 for arm in 'ABC':
  if arm=='A':body=a;status='baseline'
  else:
   doc=json.loads((p/'native'/f'{qid}_arm_{arm}.json').read_text());body=doc['body'];status=doc.get('status','enriched')
  restored=copy.deepcopy(body);restored['messages'][1]['content']=a['messages'][1]['content']
  if restored!=a:raise ValueError(qid+' '+arm+' changed non-evidence fields')
  if not body['messages'][1]['content'].startswith(a['messages'][1]['content']):raise ValueError('Baseline prompt is not retained')
  normalized,reservation=limit.request(body)
  if normalized!=body:raise ValueError('Provider-normalized request differs')
  wire=json.dumps(body).encode('utf-8');h=hashlib.sha256(wire).hexdigest()
  if h not in groups:groups[h]={'sha256':h,'request_bytes':len(wire),'reservation_usd':str(reservation),'members':[]}
  groups[h]['members'].append(qid+':'+arm)
  details.append({'qid':qid,'arm':arm,'status':status,'request_sha256':h,'request_bytes':len(wire)})
unique=list(groups.values());total=sum((Decimal(v['reservation_usd']) for v in unique),Decimal(0))
result={'status':'PREPARED_NO_PAID_CALLS','comparison':'A=BD_C2_V; B=A+A1-E0; C=A+Structural-First GAVE V6','cohort_sha256':hashlib.sha256((p/'COHORT_INPUTS_FROZEN.json').read_bytes()).hexdigest(),'gold_sha256':hashlib.sha256((p/'OFFICIAL_GOLD_FROZEN.csv').read_bytes()).hexdigest(),'scorer_sha256':hashlib.sha256(pathlib.Path('Score.py').read_bytes()).hexdigest(),'cohort_exposure':cohort['exposure_warning'],'planner':cohort['planner'],'logical_answer_requests':len(details),'physical_answer_requests':len(unique),'paid_planner_requests':0,'deduplication':'Identical complete transport bodies receive the same single response, within the same model configuration.','unique_request_groups':unique,'arms':details,'historical_route_limits':cfg,'reservation_usd':str(total),'reservation_basis':'WaferLimit bound against each exact transport body; assumes frozen price ceilings, zero request fee, no retries and provider eligibility; recompute after Stage15 model selection.', 'estimated_usd':'see separate historical estimate; provider usage and pricing may differ','dispatch_performed':False,'stage15':'Evidence and question fixed; uniformly bind selected reasoning model and settings to every arm, recompute hashes/dedup/cost and obtain separate Stage14 paid authorization.'}
(p/'PAIRED_REQUEST_MANIFEST.json').write_text(json.dumps(result,indent=2)+'\n');print('logical',len(details),'physical',len(unique),'max_usd',total)
