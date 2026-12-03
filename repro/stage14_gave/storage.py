"""Default storage paths for the experimental GAVE processes."""
import os
from pathlib import Path

def configure():
    root=Path(__file__).resolve().parents[3]/'wattbot_external'
    values={'HF_HOME':root/'runtime/huggingface','HF_HUB_CACHE':root/'runtime/huggingface/hub','PADDLE_PDX_CACHE_HOME':root/'stage14_gave/paddlex-cache','TORCH_HOME':root/'runtime/torch','PIP_CACHE_DIR':root/'runtime/pip','CONDA_PKGS_DIRS':root/'runtime/conda-pkgs','CONDA_ENVS_PATH':root/'runtime/envs','TMPDIR':root/'runtime/tmp'}
    for key,path in values.items():
        path.mkdir(parents=True,exist_ok=True);os.environ.setdefault(key,str(path))
