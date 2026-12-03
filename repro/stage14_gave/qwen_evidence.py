"""Generate development visual evidence from an original image and OCR hints."""
import argparse, hashlib, json, os, re, time
from pathlib import Path
from repro.stage14_gave.gpu_guard import check_gpus
from repro.stage14_gave.storage import configure
configure()
from repro.stage14_gave.structural import prompt, scale_coordinates, structural_crop_box, entity_panel_crop_box, subplot_associations, subplot_crop_box, crop_records, compact_ocr
from repro.stage14_gave.binding import independent_dual_axis_measure, independent_line_value_at_x, independent_stacked_bar_argmax, independent_stacked_bar_measure, independent_scatter_min_at_x, reconcile_visual_claims

def main():
    p=argparse.ArgumentParser(); p.add_argument('--image',required=True); p.add_argument('--question',required=True); p.add_argument('--requirement',required=True); p.add_argument('--ocr',required=True); p.add_argument('--detections'); p.add_argument('--bar-detections'); p.add_argument('--binding'); p.add_argument('--max-pixels',type=int,default=2097152); p.add_argument('--max-new-tokens',type=int,default=512); p.add_argument('--output',required=True); a=p.parse_args()
    visible=os.environ.get('CUDA_VISIBLE_DEVICES','').split(',')
    if len(visible)!=2 or any(not v.startswith('GPU-') for v in visible): raise ValueError('Set two GPU UUIDs')
    idle=check_gpus()
    import torch
    from PIL import Image
    from transformers import AutoProcessor,Qwen3_5ForConditionalGeneration
    if torch.cuda.device_count()!=2: raise RuntimeError('Expected two devices')
    for i in range(2):
        x=torch.ones((16,16),dtype=torch.float16,device=f'cuda:{i}')
        if (x@x)[0,0].item()!=16: raise RuntimeError('CUDA computation failed')
    path=Path(a.image); imagehash=hashlib.sha256(path.read_bytes()).hexdigest(); ocr=json.loads(Path(a.ocr).read_text())
    if ocr['image_sha256']!=imagehash: raise ValueError('OCR image mismatch')
    with Image.open(path) as im: image=im.convert('RGB')
    original=image.size
    observations=[]
    for o in ocr.get('rectified_observations',ocr['observations']):
        xs=[p[0] for p in o['polygon']]; ys=[p[1] for p in o['polygon']]
        observations.append({'text':o['text'],'bbox':[min(xs),min(ys),max(xs),max(ys)],'score':o['score'],'rectified':bool(o.get('rectified',False))})
    detections=[]; raw_detections=[]; independent_measurement=None
    if a.detections:
        det=json.loads(Path(a.detections).read_text())
        if det['image_sha256']!=imagehash: raise ValueError('Detection image mismatch')
        raw_detections=det['detections']; detections=raw_detections
    audit=None
    if a.binding:
        audit=json.loads(Path(a.binding).read_text())
        audit=audit.get('structure',audit)
        independent_measurement=independent_dual_axis_measure(a.image,a.question,ocr,raw_detections,audit)
    # Keep candidate identities and useful spatial hints while avoiding verbose
    # floating-point detector output that can exhaust attention memory.
    keep={'plot_area','x_axis_area','y_axis_area','x_title','y_title','legend_area','legend_label','legend_patch'}
    detections=[{'kind':d['kind'],'bbox':[round(v) for v in d['bbox']]} for d in detections if d['kind'] in keep]
    panel_box=entity_panel_crop_box(raw_detections,observations,a.question,original)
    subplot_data=subplot_associations(raw_detections,observations,original)
    sibling_crop=subplot_crop_box(raw_detections,subplot_data,original)
    crop_box=panel_box or sibling_crop or structural_crop_box(raw_detections,original)
    if a.bar_detections:
        bar_data=json.loads(Path(a.bar_detections).read_text())
        if bar_data['image_sha256']!=imagehash:raise ValueError('Bar detection image mismatch')
        measurement=independent_stacked_bar_measure(a.image,a.question,ocr,raw_detections,bar_data['detections'],panel_box or crop_box)
        if measurement.get('status')=='bound':independent_measurement=measurement
        elif re.search(r'\b(longest|largest|maximum|max|highest|smallest|minimum|min|lowest)\b',a.question,re.I):
            measurement=independent_stacked_bar_argmax(a.image,a.question,ocr,raw_detections,bar_data['detections'],panel_box or crop_box)
            if measurement.get('status')=='bound':independent_measurement=measurement
    if independent_measurement is None or independent_measurement.get('status')!='bound':
        if re.search(r'\b(?:million|billion|trillion)\b',a.question,re.I):
            measurement=independent_line_value_at_x(a.image,a.question,ocr,raw_detections)
            if measurement.get('status')=='bound':independent_measurement=measurement
    if independent_measurement is None or independent_measurement.get('status')!='bound':
        if re.search(r'\b(lowest|minimum|smallest)\b',a.question,re.I) and re.search(r'\b(?:19|20)\d{2}\b',a.question):
            measurement=independent_scatter_min_at_x(a.image,a.question,ocr,raw_detections)
            if measurement.get('status')=='bound':independent_measurement=measurement
    if crop_box:image=image.crop(tuple(crop_box))
    detections=crop_records(detections,crop_box)
    observations=[{'text':o['text'],'bbox':[round(v) for v in o['bbox']],'score':o['score'],'rectified':bool(o.get('rectified',False))} for o in observations]
    observations=crop_records(observations,crop_box)
    compact_text=compact_ocr(observations,a.question)
    panel_summary=[]
    if subplot_data:
        ox,oy=(crop_box[0],crop_box[1]) if crop_box else (0,0)
        for panel in subplot_data:
            b=panel['bbox']; local=[round(b[0]-ox),round(b[1]-oy),round(b[2]-ox),round(b[3]-oy)]
            captions=[x['text'] for x in panel['subcaptions']]
            panel_summary.append({'panel_id':panel['panel_id'],'plot_bbox':local,'subcaptions':captions})
            for item in panel['subcaptions']:
                compact_text.append({'t':item['text'][:100],'b':[round(item['bbox'][0]-ox),round(item['bbox'][1]-oy),round(item['bbox'][2]-ox),round(item['bbox'][3]-oy)]})
    if audit:
        structural={'legend':[{'text':x['text'],'swatch_rgb':x['swatch']['rgb'] if x.get('swatch') else None,'plot_color_candidates':x['plot_color_candidates']} for x in audit['legend']], 'axes':[{'plot_id':x['plot_id'],'ticks':{k:[t.get('value') if isinstance(t,dict) else t for t in v] for k,v in x['ticks'].items()},'binding':'unverified'} for x in audit['axes']], 'panels':audit['panels'],'stack_scope':audit['stack_scope'],'ocr_text_candidates':compact_text,'note':'Candidate observations, not validated binding.'}
    else:
        structural={'observations':compact_text,'note':'OCR and detector observations are uncertain; infer bindings from image.'}
        if not panel_summary and not (independent_measurement and independent_measurement.get('status')=='bound'):
            # A calibrated binding already summarizes relevant geometry. Do
            # not serialize every detector box as a second, token-heavy copy.
            structural['detected_regions']=[{'kind':d['kind'],'bbox':d['bbox']} for d in detections[:16]]
    if panel_summary:structural['subplot_associations']=panel_summary
    if independent_measurement and independent_measurement.get('status')=='bound':
        binding_hint={k:v for k,v in independent_measurement.items() if k!='components'}
        if 'components' in independent_measurement:binding_hint['components']=[{k:v for k,v in row.items() if k!='bbox'} for row in independent_measurement['components']]
        structural['independent_pixel_binding']=binding_hint
    crop_size=(crop_box[2]-crop_box[0],crop_box[3]-crop_box[1]) if crop_box else original
    structural=scale_coordinates(structural,crop_size,image.size)
    structural['source_image_size']=list(original);structural['source_crop_bbox']=crop_box or [0,0,*original]
    if image.width*image.height>a.max_pixels:
        scale=(a.max_pixels/(image.width*image.height))**.5; image=image.resize((max(1,int(image.width*scale)),max(1,int(image.height*scale))),Image.Resampling.BICUBIC)
    template=Path('outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/frozen/pilot_h1_v2/A1_E0_PROMPT.txt').read_text()
    text=prompt(a.question,a.requirement,structural,template)
    model_path=str(__import__('repro.cp_runtime.visual_assets',fromlist=['x']).qwen_dir())
    processor=AutoProcessor.from_pretrained(model_path,local_files_only=True)
    placement={'model.visual':0,'model.language_model.embed_tokens':0,'model.language_model.rotary_emb':0,'model.language_model.norm':1,'lm_head':1}; placement.update({f'model.language_model.layers.{i}':int(i>=15) for i in range(32)})
    start=time.monotonic(); model=Qwen3_5ForConditionalGeneration.from_pretrained(model_path,dtype=torch.float16,attn_implementation='sdpa',device_map=placement,local_files_only=True).eval()
    inputs=processor.apply_chat_template([{'role':'user','content':[{'type':'image','image':image},{'type':'text','text':text}]}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt',enable_thinking=False).to(model.device)
    memory_before=[{'allocated':torch.cuda.memory_allocated(i),'reserved':torch.cuda.memory_reserved(i),'free':torch.cuda.mem_get_info(i)[0]} for i in range(2)]
    try:
        with torch.inference_mode(): output=model.generate(**inputs,do_sample=False,max_new_tokens=a.max_new_tokens)
    except torch.cuda.OutOfMemoryError as exc:
        row={'status':'oom','error':str(exc),'input_tokens':int(inputs['input_ids'].shape[-1]),'image_grid_thw':inputs['image_grid_thw'].tolist(),'original_size':original,'source_crop_bbox':crop_box,'input_image_size':image.size,'memory_before':memory_before,'peak_allocated_mib':[torch.cuda.max_memory_allocated(i)/2**20 for i in range(2)],'gpu_start':idle,'max_new_tokens':a.max_new_tokens,'independent_measurement':independent_measurement}
        Path(a.output).write_text(json.dumps(row,indent=2)+'\n'); raise
    ids=output[0,inputs['input_ids'].shape[-1]:].tolist(); decoded=processor.decode(ids,skip_special_tokens=True)
    body=decoded.strip()
    if body.startswith('```'):
        lines=body.splitlines()
        body='\n'.join(lines[1:-1]).strip() if len(lines)>=3 and lines[-1].strip()=='```' else ''
    try:
        parsed=json.loads(body)
        if not isinstance(parsed,dict): parsed=None
    except json.JSONDecodeError: parsed=None
    reconciled=reconcile_visual_claims(parsed,independent_measurement) if parsed and independent_measurement else parsed
    row={'status':'ok','input_tokens':int(inputs['input_ids'].shape[-1]),'memory_before':memory_before,'image_sha256':imagehash,'original_size':original,'source_crop_bbox':crop_box,'input_image_size':image.size,'image_grid_thw':inputs['image_grid_thw'].tolist(),'visual_token_count':int((inputs['input_ids']==processor.tokenizer.convert_tokens_to_ids('<|image_pad|>')).sum()),'model_revision':Path(model_path).name,'gpu_start':idle,'structure':structural,'independent_measurement':independent_measurement,'prompt_sha256':hashlib.sha256(text.encode()).hexdigest(),'output_text':decoded,'evidence_json':parsed,'reconciled_evidence':reconciled,'eos':bool(ids) and ids[-1]==248044,'seconds':time.monotonic()-start,'peak_allocated_mib':[torch.cuda.max_memory_allocated(i)/2**20 for i in range(2)],'max_new_tokens':a.max_new_tokens}
    Path(a.output).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n'); print(json.dumps({'parse_ok':parsed is not None,'eos':row['eos'],'seconds':row['seconds'],'output':decoded},ensure_ascii=False))
if __name__=='__main__': main()
