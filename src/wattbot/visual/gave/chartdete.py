"""ChartDete adapter. Invoke with the pinned upstream checkout on PYTHONPATH."""
import argparse, hashlib, json, os, time
from pathlib import Path
from wattbot.visual.gave.gpu_guard import check_gpus
from wattbot.visual.gave.storage import configure
configure()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',required=True); p.add_argument('--checkpoint',required=True); p.add_argument('--output',required=True); p.add_argument('--threshold',type=float,default=.3); p.add_argument('images',nargs='+'); a=p.parse_args()
    visible=os.environ.get('CUDA_VISIBLE_DEVICES','').split(',')
    if len(visible)!=1 or not visible[0].startswith('GPU-'): raise ValueError('Set one full GPU UUID')
    idle=check_gpus()
    # torch 1.13 NVML device_count mishandles UUID visibility; translate the
    # already checked full UUID to the corresponding physical index before import.
    import subprocess
    mapping=dict(line.strip().split(', ') for line in subprocess.check_output(
        ['nvidia-smi','--query-gpu=uuid,index','--format=csv,noheader,nounits'],text=True).splitlines())
    os.environ['CUDA_VISIBLE_DEVICES']=mapping[visible[0]]
    import torch
    from mmdet.apis import init_detector,inference_detector
    x=torch.ones((16,16),device='cuda:0'); assert (x@x)[0,0].item()==16
    model=init_detector(a.config,a.checkpoint,device='cuda:0'); out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    ckhash=hashlib.sha256(Path(a.checkpoint).read_bytes()).hexdigest()
    for file in a.images:
        image=Path(file); imagehash=hashlib.sha256(image.read_bytes()).hexdigest(); start=time.monotonic()
        results=inference_detector(model,str(image)); torch.cuda.synchronize()
        if not isinstance(results,list): raise ValueError('Unsupported detector result shape')
        boxes=[]
        for name, array in zip(model.CLASSES,results):
            for row in array.tolist():
                if row[4]>=a.threshold: boxes.append({'kind':name,'bbox':row[:4],'score':row[4]})
        record={'image_sha256':imagehash,'checkpoint_sha256':ckhash,'config_sha256':hashlib.sha256(Path(a.config).read_bytes()).hexdigest(),'gpu_start':idle,'torch':torch.__version__,'seconds':time.monotonic()-start,'peak_allocated_mib':torch.cuda.max_memory_allocated()/2**20,'detections':boxes}
        (out/(imagehash+'.json')).write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__': main()
