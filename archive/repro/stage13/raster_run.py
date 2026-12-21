"""Run raster methods on the frozen benchmark images (offline; extraction inputs = image + caption only).

DePlot: google/deplot @ pinned revision (isolated cache outside the repo), CPU, greedy decoding,
prompt from the model card. Classical: archive/repro/stage13/raster_classical.py. Raw outputs are stored verbatim;
evaluation against references happens separately (raster_eval.py).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from repro.stage13.raster_classical import digitize  # noqa: E402

# Pinned model cache outside the repo; WATTBOT_STAGE13_MODEL_CACHE overrides the Windows default (portable).
MODEL_CACHE = Path(os.environ.get('WATTBOT_STAGE13_MODEL_CACHE') or 'E:/GPU154_Export/stage13_model_cache')
PIN = json.loads((MODEL_CACHE / 'DEPLOT_PIN.json').read_text())
PIN['path'] = str(MODEL_CACHE / 'hf' / ('models--' + PIN['repo'].replace('/', '--')) / 'snapshots' / PIN['revision'])
PROMPT = 'Generate underlying data table of the figure below:'


def images(out):
    sel = json.loads((out / 'figures/benchmark/_selection.json').read_text(encoding='utf-8'))
    items = [{'id': 'q511', 'file': out / 'figures/q511_patterson2021_p9_xref75_original.png',
              'caption': 'Figure 4: Reproduction of Figure 4 from So et al. Dots on the blue line represent various sizes of plain '
                         'Transformer NLP models, while dots on the red line represent various sizes of the open-sourced Evolved '
                         'Transformer architecture that was discovered by the neural architecture search run in [So19]. Red arrows '
                         'are at 131M and 210M parameters and show that an Evolved Transformer can achieve higher accuracy at less cost: '
                         'it runs 1.3X faster and produces 1.3x less CO2e.'}]
    items += [{'id': k, 'file': out / 'figures/benchmark' / v['file'], 'caption': v['caption']} for k, v in sel.items()]
    return items


def main(out):
    out = Path(out)
    os.environ.setdefault('OMP_NUM_THREADS', '2')
    import torch
    torch.set_num_threads(2)
    from PIL import Image
    from transformers import Pix2StructForConditionalGeneration, Pix2StructProcessor
    import psutil
    proc = psutil.Process()
    t0 = time.time()
    processor = Pix2StructProcessor.from_pretrained(PIN['path'])
    model = Pix2StructForConditionalGeneration.from_pretrained(PIN['path']).eval()
    load_s = time.time() - t0
    res = out / 'RASTER_EXTRACTION_RESULTS.jsonl'
    done = {json.loads(l)['figure_id'] + json.loads(l)['method'] for l in res.read_text(encoding='utf-8').splitlines()} if res.exists() else set()
    with res.open('a', encoding='utf-8') as h:
        for it in images(out):
            if it['id'] + 'classical_hue_tracking_v1' not in done:
                t = time.time()
                c = digitize(it['file'], it['caption'])
                h.write(json.dumps({'figure_id': it['id'], 'method': 'classical_hue_tracking_v1', 'seconds': round(time.time() - t, 3),
                                    'output': c}, ensure_ascii=False) + '\n')
            if it['id'] + 'deplot' in done:
                continue
            img = Image.open(it['file']).convert('RGB')
            t = time.time()
            inputs = processor(images=img, text=PROMPT, return_tensors='pt')
            with torch.no_grad():
                ids = model.generate(**inputs, max_new_tokens=512, do_sample=False)
            text = processor.decode(ids[0], skip_special_tokens=True)
            h.write(json.dumps({'figure_id': it['id'], 'method': 'deplot', 'model': 'google/deplot',
                                'revision': PIN['revision'], 'prompt': PROMPT, 'seconds': round(time.time() - t, 1),
                                'rss_gb': round(proc.memory_info().rss / 2**30, 2), 'model_load_seconds': round(load_s, 1),
                                'output_text': text, 'image_px': list(img.size)}, ensure_ascii=False) + '\n')
            h.flush()
            print(it['id'], 'deplot', round(time.time() - t, 1), 's', text[:120].replace('\n', ' '), flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
