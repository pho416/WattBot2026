"""Host-only Qwen CUDA smoke, with an occupancy check before allocation."""
import hashlib, json, os, resource, time
from pathlib import Path
from repro.stage14_gave.gpu_guard import check_gpus

if __name__ == '__main__':
    visible = os.environ.get('CUDA_VISIBLE_DEVICES', '').split(',')
    if len(visible) != 2 or any(not x.startswith('GPU-') for x in visible):
        raise SystemExit('Set CUDA_VISIBLE_DEVICES to exactly two full GPU UUIDs')
    idle = check_gpus()
    import torch
    from PIL import Image
    from transformers import AutoProcessor, Qwen3_5ForConditionalGeneration
    if torch.cuda.device_count() != 2:
        raise SystemExit('Expected exactly two visible CUDA devices')
    probes = []
    for i in range(2):
        x = torch.ones((16, 16), dtype=torch.float16, device=f'cuda:{i}')
        value = (x @ x)[0, 0].item()
        if value != 16: raise RuntimeError('CUDA matrix multiplication failed')
        probes.append({'logical_device': i, 'physical_uuid': visible[i], 'name': torch.cuda.get_device_name(i), 'matrix_result': value})
        del x
    model_path = Path(str(__import__('repro.cp_runtime.visual_assets',fromlist=['x']).qwen_dir()))
    records = json.loads(Path('outputs/research/stage14_raster_visual_understanding/fusion_20261125/frozen/QUESTIONS_FROZEN.json').read_text())
    item = records['dev']['D17']
    image_path = Path(item['image'])
    image_hash = hashlib.sha256(image_path.read_bytes()).hexdigest()
    if image_hash != item['image_sha256']: raise ValueError('Image hash mismatch')
    with Image.open(image_path) as im: image = im.convert('RGB')
    original = image.size
    if image.width * image.height > 2097152:
        scale = (2097152 / (image.width * image.height)) ** .5
        image = image.resize((max(1,int(image.width*scale)),max(1,int(image.height*scale))), Image.Resampling.BICUBIC)
    processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
    placement = {'model.visual':0,'model.language_model.embed_tokens':0,'model.language_model.rotary_emb':0,'model.language_model.norm':1,'lm_head':1}
    placement.update({f'model.language_model.layers.{i}':int(i>=15) for i in range(32)})
    start = time.monotonic()
    model = Qwen3_5ForConditionalGeneration.from_pretrained(model_path, dtype=torch.float16, attn_implementation='sdpa', device_map=placement, local_files_only=True).eval()
    inputs = processor.apply_chat_template([{'role':'user','content':[{'type':'image','image':image},{'type':'text','text':'Describe the kind of chart in one sentence.'}]}], tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt',enable_thinking=False).to(model.device)
    with torch.inference_mode(): output = model.generate(**inputs, do_sample=False, max_new_tokens=48)
    ids = output[0, inputs['input_ids'].shape[-1]:].tolist()
    grid = inputs.get('image_grid_thw')
    row = {'gpu_start':idle,'probes':probes,'torch':torch.__version__,'cuda_build':torch.version.cuda,'model_revision':model_path.name,'image_sha256':image_hash,'original_size':original,'input_image_size':image.size,'image_grid_thw':grid.tolist() if grid is not None else None,'visual_token_count':int((inputs['input_ids']==processor.tokenizer.convert_tokens_to_ids('<|image_pad|>')).sum()),'output':processor.decode(ids,skip_special_tokens=True),'output_token_count':len(ids),'peak_allocated_mib':[round(torch.cuda.max_memory_allocated(i)/2**20) for i in range(2)],'seconds':round(time.monotonic()-start,2),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    out = Path('outputs/research/stage14_raster_visual_understanding/structural_first_20261126/cuda_smoke.json')
    out.write_text(json.dumps(row,indent=2)+'\n')
    print(json.dumps(row,indent=2))
