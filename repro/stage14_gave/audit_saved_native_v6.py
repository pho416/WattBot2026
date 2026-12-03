"""Read-only developer integration audit of saved native requests; no labels/calls."""
import gzip,hashlib,json,pathlib,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from repro.stage14_gave.native_integration import source_candidates
from repro.stage14_gave.native_integration_v6 import enrich_or_fallback
p=ROOT/'outputs/research/stage13_table_raster_research/stage13_20261124';o=ROOT/'outputs/research/stage14_raster_visual_understanding/final_validation_20261126'; ids=['q016','q031','q066','q073','q244','q257','q511','q565']
with gzip.open(p/'R_BODIES.jsonl.gz','rt') as f:bodies={r['question_id']:r['body'] for line in f if (r:=json.loads(line))['config']=='R0' and r['question_id'] in ids}
rows={r['question_id']:r for line in open(p/'R_RESULTS.jsonl') if (r:=json.loads(line))['config']=='R0' and r['depth']==16 and r['question_id'] in ids}
results=[]
for q in ids:
 body=bodies[q];nodes=rows[q]['supplements']
 if q=='q565':body=json.loads((o.parent/'structural_first_20261126/auto_q565_baseline_body.json').read_text())
 start=time.monotonic()
 try:
  candidates=source_candidates(body,nodes,ROOT); err=None
 except Exception as e:candidates=[];err=repr(e)
 fallback=enrich_or_fallback(body,nodes,ROOT,{},'missing-image',expected_config={'model_revision':'none','prompt_sha256':'none'})
 results.append({'question_id':q,'native_request_sha256':hashlib.sha256(json.dumps(body,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'node_scope':'saved R0 supplemental node IDs, not complete retrieval','node_count':len(nodes),'candidate_count':len(candidates),'top':candidates[0] if candidates else None,'error':err,'fallback':fallback['status'],'fallback_reason':fallback.get('reason'),'unchanged':fallback['body']==body,'seconds':round(time.monotonic()-start,2)})
 print(q,len(candidates),fallback['status'],flush=True)
(o/'SAVED_NATIVE_RETRIEVAL_AUDIT.json').write_text(json.dumps({'purpose':'prior development requests, not independent visual holdout; retrieval and missing-receipt fallback only','provider_calls':0,'items':results},indent=2)+'\n')
