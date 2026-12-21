"""Fail closed on occupied or incorrectly selected physical GPU UUIDs."""
import os, subprocess

def check_gpus():
    visible=os.environ.get('CUDA_VISIBLE_DEVICES','').split(',')
    if not visible or any(not x.startswith('GPU-') for x in visible) or len(set(visible))!=len(visible):
        raise RuntimeError('CUDA_VISIBLE_DEVICES must contain distinct full GPU UUIDs')
    output=subprocess.check_output(['nvidia-smi','--query-gpu=uuid,memory.used,utilization.gpu','--format=csv,noheader,nounits'],text=True)
    state={}
    for line in output.splitlines():
        uuid,mem,util=(x.strip() for x in line.split(',')); state[uuid]=(int(mem),int(util))
    occupied=set(subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid','--format=csv,noheader'],text=True).split())
    if any(u not in state or u in occupied or state[u][0]>128 or state[u][1]>5 for u in visible):
        raise RuntimeError('At least one selected GPU is unavailable or occupied')
    return {u:state[u] for u in visible}
