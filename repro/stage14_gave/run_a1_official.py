"""Generate frozen A1-E0 evidence locally from an automatically selected raster."""
import hashlib,json,os,pathlib,sys,time,subprocess
sys.path.insert(0,str(pathlib.Path.cwd()))
from repro.stage14_gave.gpu_guard import check_gpus
idle=check_gpus()
import torch
from PIL import Image
from transformers import AutoProcessor,Qwen3_5ForConditionalGeneration
p=pathlib.Path('outputs/research/stage14_raster_visual_understanding/final_validation_20261126/official_pair_v2');qid=sys.argv[1]
inputs=json.loads((p/'COHORT_INPUTS_FROZEN.json').read_text());q=next(x for x in inputs['questions'] if x['id']==qid)
native=json.loads((p/'native'/f'{qid}.json').read_text());selected=native['automatic_candidates'][0]; image_path=p/'images'/f'{qid}.png';sha=hashlib.sha256(image_path.read_bytes()).hexdigest()
check="import hashlib,json,sys; from repro.stage14_gave.native_integration import figure_bytes; d=json.load(open(sys.argv[1])); print(hashlib.sha256(figure_bytes(d['automatic_candidates'][0],'.')).hexdigest())"
auth=subprocess.check_output(['.venv/bin/python','-c',check,str(p/'native'/f'{qid}.json')],text=True).strip()
if sha!=auth:raise ValueError('Figure identity mismatch')
template=pathlib.Path('outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/frozen/pilot_h1_v2/A1_E0_PROMPT.txt').read_text(); prompt=template.format(question=q['question'])
model_path=str(__import__('repro.cp_runtime.visual_assets',fromlist=['x']).qwen_dir());model_revision=pathlib.Path(model_path).name
with Image.open(image_path) as f:image=f.convert('RGB')
if image.width*image.height>2097152:
 scale=(2097152/(image.width*image.height))**.5;image=image.resize((max(1,int(image.width*scale)),max(1,int(image.height*scale))),Image.Resampling.BICUBIC)
proc=AutoProcessor.from_pretrained(model_path,local_files_only=True); placement={'model.visual':0,'model.language_model.embed_tokens':0,'model.language_model.rotary_emb':0,'model.language_model.norm':1,'lm_head':1};placement.update({f'model.language_model.layers.{i}':int(i>=15) for i in range(32)})
start=time.monotonic();row={'qid':qid,'status':'failed','image_sha256':sha,'model_revision':model_revision,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'source':{k:selected[k] for k in ('document_id','page','figure','source_sha256','region')},'settings':{'dtype':'fp16','thinking':False,'do_sample':False,'max_new_tokens':1800,'max_pixels':2097152},'gpu_start':idle}
try:
 model=Qwen3_5ForConditionalGeneration.from_pretrained(model_path,dtype=torch.float16,attn_implementation='sdpa',device_map=placement,local_files_only=True).eval()
 inputs=proc.apply_chat_template([{'role':'user','content':[{'type':'image','image':image},{'type':'text','text':prompt}]}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt',enable_thinking=False).to(model.device)
 with torch.inference_mode():out=model.generate(**inputs,do_sample=False,max_new_tokens=1800)
 ids=out[0,inputs['input_ids'].shape[-1]:].tolist();text=proc.decode(ids,skip_special_tokens=True); body=text.strip()
 if body.startswith('```'):
  lines=body.splitlines();body='\n'.join(lines[1:-1]).strip() if len(lines)>=3 and lines[-1].strip()=='```' else ''
 try:evidence=json.loads(body)
 except (ValueError,TypeError):evidence=None
 row.update(status='ok',eos=bool(ids) and ids[-1]==248044,input_tokens=int(inputs['input_ids'].shape[-1]),output_text=text,evidence_json=evidence)
except Exception as exc:row.update(status='failed',error=repr(exc))
row['seconds']=time.monotonic()-start
out=p/'a1_receipts';out.mkdir(exist_ok=True);(out/f'{qid}.json').write_text(json.dumps(row,indent=2)+'\n');print(qid,row['status'],row.get('eos'),round(row['seconds'],1),flush=True)
