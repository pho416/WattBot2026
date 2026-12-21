"""Run frozen visual diagnostic without reading its separately stored labels."""
import hashlib, json, pathlib, subprocess, sys, time
root=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126')
inputs=json.loads((root/'HOLDOUT_INPUTS.json').read_text())
expected=json.loads((root/'HOLDOUT_PROTOCOL_FROZEN.json').read_text())['files_sha256']['HOLDOUT_INPUTS.json']
if hashlib.sha256((root/'HOLDOUT_INPUTS.json').read_bytes()).hexdigest()!=expected: raise SystemExit('input hash mismatch')
out=root/'visual_receipts'; out.mkdir(exist_ok=True)
for item in inputs['cases']:
    image=pathlib.Path(item['image']); sha=hashlib.sha256(image.read_bytes()).hexdigest()
    if sha!=item['source']['image_sha256']: raise SystemExit('source hash mismatch')
    receipt=out/(item['id']+'.json'); log=out/(item['id']+'.log')
    if receipt.exists() or log.exists(): raise SystemExit('refusing to overwrite prior attempt: '+item['id'])
    cmd=[sys.executable,'-m','wattbot.visual.gave.qwen_evidence','--image',str(image), '--question',item['question'], '--requirement',item['requirement'], '--ocr',str(root/'ocr'/f'{sha}.json'), '--detections',str(root/'detections'/f'{sha}.json'), '--bar-detections',str(root/'bar_detections'/f'{sha}.json'), '--max-pixels','524288', '--max-new-tokens','512', '--output',str(receipt)]
    start=time.monotonic()
    try:
        p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=360)
        status={'returncode':p.returncode,'wall_seconds':time.monotonic()-start,'stdout':p.stdout}
    except subprocess.TimeoutExpired as e:
        status={'returncode':'timeout','wall_seconds':time.monotonic()-start,'stdout':str(e.stdout)}
    log.write_text(json.dumps(status,indent=2)+'\n')
    print(item['id'],status['returncode'],round(status['wall_seconds'],1),flush=True)
