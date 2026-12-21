"""Retry only prior GPU-guard failures, preserving the original attempts."""
import hashlib,json,pathlib,subprocess,sys,time
root=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126'); inputs=json.loads((root/'HOLDOUT_INPUTS.json').read_text()); out=root/'visual_receipts'
sys.path.insert(0,str(pathlib.Path.cwd()))
from wattbot.visual.gave.gpu_guard import check_gpus
for item in inputs['cases']:
    log=out/(item['id']+'.log'); receipt=out/(item['id']+'.json')
    if receipt.exists():continue
    if not log.exists():raise SystemExit('missing original attempt '+item['id'])
    old=json.loads(log.read_text())
    if old.get('returncode')!=1 or 'At least one selected GPU is unavailable or occupied' not in old.get('stdout',''):continue
    newlog=out/(item['id']+'.guard_retry.log')
    if newlog.exists():raise SystemExit('retry already exists')
    for _ in range(120):
        try:check_gpus();break
        except RuntimeError:time.sleep(2)
    else:raise SystemExit('GPU unavailable')
    image=pathlib.Path(item['image']);sha=hashlib.sha256(image.read_bytes()).hexdigest()
    if sha!=item['source']['image_sha256']:raise SystemExit('image mismatch')
    cmd=[sys.executable,'-m','wattbot.visual.gave.qwen_evidence','--image',str(image),'--question',item['question'],'--requirement',item['requirement'],'--ocr',str(root/'ocr'/f'{sha}.json'),'--detections',str(root/'detections'/f'{sha}.json'),'--bar-detections',str(root/'bar_detections'/f'{sha}.json'),'--max-pixels','524288','--max-new-tokens','512','--output',str(receipt)]
    start=time.monotonic()
    try:
        p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=360); row={'returncode':p.returncode,'wall_seconds':time.monotonic()-start,'stdout':p.stdout}
    except subprocess.TimeoutExpired as e:row={'returncode':'timeout','wall_seconds':time.monotonic()-start,'stdout':str(e.stdout)}
    newlog.write_text(json.dumps(row,indent=2)+'\n'); print(item['id'],row['returncode'],round(row['wall_seconds'],1),flush=True)
    time.sleep(5)
