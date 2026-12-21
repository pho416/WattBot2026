"""Execute remaining local extraction arms, recording all failures without retries."""
import json,pathlib,subprocess,sys,time
sys.path.insert(0,str(pathlib.Path.cwd()))
from wattbot.visual.gave.gpu_guard import check_gpus
p=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2');logs=p/'attempts';logs.mkdir(exist_ok=True)
for q in ('q007','q014','q021'):
 for arm,script,folder in [('C','run_v6_official.py','v6_receipts'),('B','run_a1_official.py','a1_receipts')]:
  path=p/folder/f'{q}.json';path.parent.mkdir(exist_ok=True)
  if path.exists():raise SystemExit('Refusing overwrite '+str(path))
  for _ in range(120):
   try:check_gpus();break
   except RuntimeError:time.sleep(2)
  else:raise SystemExit('GPU unavailable')
  started=time.monotonic()
  try:
   r=subprocess.run([sys.executable,'repro/stage14_gave/'+script,q],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=400);res={'returncode':r.returncode,'stdout':r.stdout,'wall_seconds':time.monotonic()-started}
  except subprocess.TimeoutExpired as e:res={'returncode':'timeout','stdout':str(e.stdout),'wall_seconds':time.monotonic()-started}
  (logs/f'{q}_{arm}.json').write_text(json.dumps(res,indent=2)+'\n')
  if not path.exists():
   raw=p/folder/f'{q}.raw.json'
   data=json.loads(raw.read_text()) if raw.exists() else {'status':'failed','error':'launch failed or timed out; see attempt log'}
   path.write_text(json.dumps(data,indent=2)+'\n')
  print(q,arm,res['returncode'],round(res['wall_seconds'],1),flush=True);time.sleep(5)
 subprocess.run(['.venv/bin/python','archive/repro/stage14_gave/compose_official_arms.py',q],check=True)
