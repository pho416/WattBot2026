"""Stage 13B family 3: SmolVLM-500M-Instruct (pinned revision, isolated E: cache, CPU, greedy, bounded generation).

Inputs to the model are the image and a fixed generic prompt only (no caption, no reference, no question text).
Prompts are pre-declared below and identical for every image of a task:
  A  classification/eligibility on all RASTER_CLASSIFICATION_SET items (58)
  B  structure, C  qualitative relations, D  data table: on the 11 benchmark charts with reference annotations
Processor settings = model-card defaults. Sequential; refuses to start below MIN_AVAILABLE_GB of available RAM.
Resumable: RASTER_VLM_RESULTS.jsonl, one record per (figure_id, task).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

# Pinned model cache outside the repo; WATTBOT_STAGE13_MODEL_CACHE overrides the Windows default (portable).
MODEL_CACHE = Path(os.environ.get('WATTBOT_STAGE13_MODEL_CACHE') or 'E:/GPU154_Export/stage13_model_cache')
PIN = json.loads((MODEL_CACHE / 'SMOLVLM_PIN.json').read_text())
PIN['path'] = str(MODEL_CACHE / 'hf' / ('models--' + PIN['repo'].replace('/', '--')) / 'snapshots' / PIN['revision'])
MIN_AVAILABLE_GB = 3.0
TASKS = {
    'A': ('Look at this image. Is it a data chart, meaning a plot of numbers such as a line chart, bar chart, scatter plot, '
          'area chart, box plot or pie chart? Photos, diagrams, flowcharts, maps, screenshots and tables are not data charts.\n'
          'Answer with one line exactly in this format:\n'
          'CHART: yes or no; TYPE: line, bar, line+bar, area, scatter, box, pie, radar, heatmap, other or none; '
          'DUAL_Y_AXIS: yes or no; LOG_AXIS: yes or no; LEGEND: yes or no', 60),
    'B': ('Describe the structure of this chart. Answer exactly in this format, one item per line:\n'
          'X_AXIS: <axis title> | <unit or none> | <linear or log>\n'
          'Y_AXIS: <left axis title> | <unit or none> | <linear or log>\n'
          'RIGHT_Y_AXIS: <right axis title or none>\n'
          'SERIES: <series name> = <colour>; <series name> = <colour>', 160),
    'C': ('Describe the data in this chart qualitatively. Answer exactly in this format, one item per line:\n'
          'TREND: <series name> = increasing, decreasing, flat or mixed; <series name> = increasing, decreasing, flat or mixed\n'
          'HIGHEST: <name of the series with the highest values across most of the chart>\n'
          'CROSSING: yes or no (do any two series cross?)', 120),
    'D': ('Generate the underlying data table of this chart. Write a header row and then one row per x value, '
          'with cells separated by |.', 320),
}
POSITIVES = ['q511'] + [f'P{i:02d}' for i in range(1, 11)]


def available_gb():
    import psutil
    return psutil.virtual_memory().available / 2**30


def main(out, tasks='ABCD'):
    out = Path(out)
    if available_gb() < MIN_AVAILABLE_GB:
        raise SystemExit(f'available RAM {available_gb():.2f} GB < {MIN_AVAILABLE_GB} GB; not starting')
    os.environ.setdefault('OMP_NUM_THREADS', '4')
    import psutil
    import torch
    from PIL import Image
    from transformers import AutoModelForVision2Seq, AutoProcessor
    torch.set_num_threads(4)
    proc_ = psutil.Process()
    t0 = time.time()
    processor = AutoProcessor.from_pretrained(PIN['path'])
    model = AutoModelForVision2Seq.from_pretrained(PIN['path'], torch_dtype=torch.float32).eval()
    load_s = round(time.time() - t0, 1)
    cset = json.loads((out / 'RASTER_CLASSIFICATION_SET.json').read_text(encoding='utf-8'))['items']
    res = out / 'RASTER_VLM_RESULTS.jsonl'
    done = set()
    if res.exists():
        done = {(r['figure_id'], r['task']) for r in map(json.loads, res.read_text(encoding='utf-8').splitlines()) if r}
    jobs = [(fid, 'A') for fid in cset] if 'A' in tasks else []
    jobs += [(fid, t) for t in 'BCD' if t in tasks for fid in POSITIVES]
    peak = proc_.memory_info().rss
    with res.open('a', encoding='utf-8') as h:
        for fid, task in jobs:
            if (fid, task) in done:
                continue
            prompt, max_new = TASKS[task]
            img = Image.open(out / cset[fid]['file']).convert('RGB')
            msgs = [{'role': 'user', 'content': [{'type': 'image'}, {'type': 'text', 'text': prompt}]}]
            text = processor.apply_chat_template(msgs, add_generation_prompt=True)
            inputs = processor(text=text, images=[img], return_tensors='pt')
            t = time.time()
            with torch.no_grad():
                ids = model.generate(**inputs, max_new_tokens=max_new, do_sample=False)
            gen = processor.batch_decode(ids[:, inputs['input_ids'].shape[1]:], skip_special_tokens=True)[0].strip()
            peak = max(peak, proc_.memory_info().rss)
            rec = {'figure_id': fid, 'task': task, 'model': PIN['repo'], 'revision': PIN['revision'],
                   'seconds': round(time.time() - t, 1), 'input_tokens': int(inputs['input_ids'].shape[1]),
                   'rss_gb': round(proc_.memory_info().rss / 2**30, 2), 'peak_rss_gb': round(peak / 2**30, 2),
                   'available_gb': round(available_gb(), 2), 'model_load_seconds': load_s, 'max_new_tokens': max_new,
                   'output_text': gen}
            h.write(json.dumps(rec, ensure_ascii=False) + '\n')
            h.flush()
            print(fid, task, rec['seconds'], 's', gen[:100].replace('\n', ' / '), flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'ABCD')
