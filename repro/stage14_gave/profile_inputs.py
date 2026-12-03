"""Measure tokenizer and image grids without loading model weights or CUDA."""
import json,hashlib
from pathlib import Path
from PIL import Image
from transformers import AutoProcessor
from repro.stage14_gave.structural import structure,prompt
root=Path('outputs/research/stage14_raster_visual_understanding/structural_first_20261126')
sha='1ad5fe316b0c23849e2a54649def380f73ec8c65480bb6360af7c4b380855721'
o=json.loads((root/'ocr'/f'{sha}.json').read_text());d=json.loads((root/'chartdete'/f'{sha}.json').read_text())
img=Image.open(o['image']).convert('RGB'); proc=AutoProcessor.from_pretrained(str(__import__('repro.cp_runtime.visual_assets',fromlist=['x']).qwen_dir()),local_files_only=True)
template=Path('outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/frozen/pilot_h1_v2/A1_E0_PROMPT.txt').read_text();question="What was Facebook's PUE in 2016?"; requirement='Extract only the Facebook 2016 PUE observation and identify the appropriate axis; preserve uncertainty.'
obs=[]
for item in o['observations']:
 pts=item['polygon'];obs.append({'text':item['text'],'bbox':[min(p[0] for p in pts),min(p[1] for p in pts),max(p[0] for p in pts),max(p[1] for p in pts)]})
full=structure(d['detections'],obs);keep={'plot_area','x_axis_area','y_axis_area','x_title','y_title','legend_area','legend_label','legend_patch','xlabel','ylabel'}
compact=structure([{'kind':v['kind'],'bbox':[round(x) for x in v['bbox']]} for v in d['detections'] if v['kind'] in keep],obs)
records=[]
for max_pixels in (2097152,1048576,524288):
 im=img.copy()
 if im.width*im.height>max_pixels:
  scale=(max_pixels/(im.width*im.height))**.5; im=im.resize((int(im.width*scale),int(im.height*scale)),Image.Resampling.BICUBIC)
 for label,struct in [('full',full),('compact',compact)]:
  text=prompt(question,requirement,struct,template)
  inputs=proc.apply_chat_template([{'role':'user','content':[{'type':'image','image':im},{'type':'text','text':text}]}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt',enable_thinking=False)
  records.append({'input_size':list(im.size),'max_pixels':max_pixels,'structure':label,'input_tokens':inputs['input_ids'].shape[-1],'visual_tokens':int((inputs['input_ids']==proc.tokenizer.convert_tokens_to_ids('<|image_pad|>')).sum()),'image_grid_thw':inputs['image_grid_thw'].tolist(),'prompt_bytes':len(text.encode()),'prompt_sha256':hashlib.sha256(text.encode()).hexdigest()})
(root/'input_profiles.json').write_text(json.dumps(records,indent=2)+'\n');print(json.dumps(records,indent=2))
