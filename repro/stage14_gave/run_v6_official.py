"""Run frozen V6 visual extractor on a native-request-selected authenticated raster."""
import hashlib,json,pathlib,subprocess,sys
p=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2'); qid=sys.argv[1]
q=next(x for x in json.loads((p/'COHORT_INPUTS_FROZEN.json').read_text())['questions'] if x['id']==qid);native=json.loads((p/'native'/f'{qid}.json').read_text());sel=native['automatic_candidates'][0];image=p/'images'/f'{qid}.png';sha=hashlib.sha256(image.read_bytes()).hexdigest()
sys.path.insert(0,str(pathlib.Path.cwd()))
check="import hashlib,json,sys; from repro.stage14_gave.native_integration import figure_bytes; d=json.load(open(sys.argv[1])); print(hashlib.sha256(figure_bytes(d['automatic_candidates'][0],'.')).hexdigest())"
auth=subprocess.check_output(['.venv/bin/python','-c',check,str(p/'native'/f'{qid}.json')],text=True).strip()
if sha!=auth:raise ValueError('Figure identity mismatch')
out=p/'v6_receipts';out.mkdir(exist_ok=True);raw=out/(qid+'.raw.json')
if raw.exists():raise ValueError('Do not overwrite generated receipt')
cmd=[sys.executable,'-m','repro.stage14_gave.qwen_evidence','--image',str(image),'--question',q['question'],'--requirement','Extract source-grounded visual observations relevant to the question, without a final answer.','--ocr',str(p/'ocr'/f'{sha}.json'),'--detections',str(p/'detections'/f'{sha}.json'),'--bar-detections',str(p/'bar_detections'/f'{sha}.json'),'--max-pixels','524288','--max-new-tokens','512','--output',str(raw)]
r=subprocess.run(cmd);print('exit',r.returncode,flush=True)
if r.returncode:raise SystemExit(r.returncode)
d=json.loads(raw.read_text());d['source']={k:sel[k] for k in ('document_id','page','figure','source_sha256','region')};d['extraction_config']={'model_revision':d['model_revision'],'prompt_sha256':d['prompt_sha256'],'max_pixels':524288,'max_new_tokens':512,'thinking':False,'do_sample':False,'ocr_sha256':hashlib.sha256((p/'ocr'/f'{sha}.json').read_bytes()).hexdigest(),'detector_sha256':hashlib.sha256((p/'detections'/f'{sha}.json').read_bytes()).hexdigest(),'bar_detector_sha256':hashlib.sha256((p/'bar_detections'/f'{sha}.json').read_bytes()).hexdigest()}
(out/(qid+'.json')).write_text(json.dumps(d,indent=2)+'\n')
