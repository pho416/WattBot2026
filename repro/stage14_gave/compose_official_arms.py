"""Compose B/C from completed local attempts, with fail-closed A fallbacks."""
import copy,hashlib,json,pathlib,sys
sys.path.insert(0,str(pathlib.Path.cwd()))
from repro.stage14_gave.native_integration import figure_bytes
from repro.stage14_gave.native_integration_v6 import auto_enrich_v6,_valid_evidence
from repro.stage15.raster_evidence_context import render_raster_evidence,append_raster_evidence
from wattbot.native_c2_challenger import request_bytes
p=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2');qid=sys.argv[1];n=json.loads((p/'native'/f'{qid}.json').read_text());base=n['arm_A_body'];sel=n['automatic_candidates'][0];img=p/'images'/f'{qid}.png';sha=hashlib.sha256(img.read_bytes()).hexdigest();assert sha==hashlib.sha256(figure_bytes(sel,'.')).hexdigest();ident={k:sel[k] for k in ('document_id','page','figure','source_sha256','region')}
for arm in ('B','C'):
 path=p/('a1_receipts' if arm=='B' else 'v6_receipts')/(qid+'.json')
 if not path.exists():raise RuntimeError(f'Missing attempted {arm} receipt')
 r=json.loads(path.read_text());reason=None
 try:
  if arm=='B':
   if r.get('status')!='ok' or r.get('eos') is not True or r.get('image_sha256')!=sha or r.get('source')!=ident or not _valid_evidence(r.get('evidence_json')):raise ValueError('Invalid or incomplete A1 evidence provenance')
   snippet=render_raster_evidence(ref_id=sel['document_id'],page=sel['page'],figure=sel['figure'],image_sha256=sha,perception_model=r['model_revision'],prompt_sha256=r['prompt_sha256'],evidence=r['evidence_json']);body=append_raster_evidence(base,snippet)
   if request_bytes(body)>256000:raise ValueError('Request exceeds size limit')
  else:body=auto_enrich_v6(base,n['nodes'],'.',r,img,expected_config=r['extraction_config'])['body']
 except (ValueError,KeyError,TypeError,OSError) as exc:body=copy.deepcopy(base);reason=str(exc)
 check=copy.deepcopy(body);check['messages'][1]['content']=base['messages'][1]['content'];assert check==base
 result={'qid':qid,'arm':arm,'body':body,'status':'fallback' if reason else 'enriched','reason':reason,'serialized_bytes':request_bytes(body),'dispatch_performed':False}
 (p/'native'/f'{qid}_arm_{arm}.json').write_text(json.dumps(result,indent=2)+'\n');print(qid,arm,result['status'],result['serialized_bytes'])
