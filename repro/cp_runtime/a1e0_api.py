"""A1-E0 visual extraction through a vision-capable API model (targeted alternative when local GPUs are unavailable).

Same as production A1-E0: figure selection (RAFR), authenticated PDF region rendering (figure_bytes, dpi 144), the frozen A1-E0 prompt
template, max_pixels resize, max_new_tokens 1800, greedy (temperature 0), thinking disabled, receipt schema -> the receipt goes through
RAFR's unchanged authentication/admission. Different: the model is served by OpenRouter (default qwen/qwen3.5-9b, the same Qwen3.5-9B
family as the local A1-E0 checkpoint); the receipt records model_revision='openrouter:<model>' and arm 'A1-E0-API'.

Budget: every call reserves a conservative fixed amount on the campaign SharedCap and settles the provider-reported usage cost; a
transport failure settles the full reservation (uncertain) and is never retried.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from repro.stage17 import live_visual_runtime as lv

RESERVE = Decimal('0.01')


def _fence(text: str):
    body = (text or '').strip()
    if body.startswith('```'):
        lines = body.splitlines()
        body = '\n'.join(lines[1:-1]).strip() if len(lines) >= 3 and lines[-1].strip() == '```' else ''
    try:
        return json.loads(body)
    except Exception:
        return None


def run_a1_e0_api(*, cand: Mapping[str, Any], question: str, root: Path, cache_dir: Path, send, cap, model: str = 'qwen/qwen3.5-9b',
                  dpi: int = 144, max_pixels: int = 2097152, max_new_tokens: int = 1800, log=None):
    from PIL import Image
    from repro.stage14_gave.native_integration import figure_bytes
    img_dir, rec_dir = cache_dir / 'images', cache_dir / 'a1_e0_api_receipts'
    for d in (img_dir, rec_dir):
        d.mkdir(parents=True, exist_ok=True)
    png = figure_bytes(dict(cand), root, dpi=dpi)
    img_sha = hashlib.sha256(png).hexdigest()
    img_path = img_dir / f'{img_sha}.png'
    if not img_path.is_file():
        img_path.write_bytes(png)
    prompt = lv.V6_PROMPT_TEMPLATE.read_text(encoding='utf-8').format(question=question)
    psha = hashlib.sha256(prompt.encode('utf-8')).hexdigest()
    key = hashlib.sha256(json.dumps([img_sha, psha, model, max_pixels, max_new_tokens]).encode()).hexdigest()[:24]
    path = rec_dir / f'{key}.json'
    if path.is_file():
        rec = json.loads(path.read_text(encoding='utf-8'))
        return (rec, img_path, rec['extraction_config']), {'source': 'a1_e0_api_disk_cache', 'figure_id': cand.get('figure_id')}
    with Image.open(io.BytesIO(png)) as f:
        image = f.convert('RGB')
    if image.width * image.height > max_pixels:
        s = (max_pixels / (image.width * image.height)) ** 0.5
        image = image.resize((max(1, int(image.width * s)), max(1, int(image.height * s))), Image.Resampling.BICUBIC)
    buf = io.BytesIO(); image.save(buf, format='PNG')
    body = {'model': model, 'temperature': 0, 'max_tokens': max_new_tokens, 'reasoning': {'enabled': False}, 'usage': {'include': True},
            'messages': [{'role': 'user', 'content': [
                {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()}},
                {'type': 'text', 'text': prompt}]}]}
    cap.reserve(RESERVE)
    try:
        resp = send(body)
    except BaseException as ex:
        cap.settle(RESERVE, RESERVE)
        return None, {'source': 'a1_e0_api_failed', 'reason': f'{type(ex).__name__}: {ex}'[:200], 'figure_id': cand.get('figure_id')}
    cost = Decimal(str(((resp or {}).get('usage') or {}).get('cost', RESERVE)))
    cap.settle(min(cost, RESERVE) if cost >= 0 else RESERVE, RESERVE)
    ch = (resp.get('choices') or [{}])[0]
    text = (ch.get('message') or {}).get('content') or ''
    ec = {'model_revision': f'openrouter:{model}', 'prompt_sha256': psha, 'max_pixels': max_pixels, 'max_new_tokens': max_new_tokens,
          'thinking': False, 'do_sample': False, 'arm': 'A1-E0-API'}
    src = {k: cand[k] for k in ('document_id', 'page', 'figure', 'source_sha256', 'region')}
    rec = {'status': 'ok' if text else 'empty', 'eos': ch.get('finish_reason') == 'stop', 'image_sha256': img_sha, 'model_revision': ec['model_revision'],
           'prompt_sha256': psha, 'source': src, 'extraction_config': ec, 'output_text': text, 'evidence_json': _fence(text),
           'usage': resp.get('usage'), 'provider': resp.get('provider'), 'served_model': resp.get('model')}
    path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if log is not None:
        log.append({'figure_id': cand.get('figure_id'), 'cost': str(cost), 'provider': resp.get('provider'), 'finish': ch.get('finish_reason')})
    return (rec, img_path, ec), {'source': 'a1_e0_api_executed', 'figure_id': cand.get('figure_id'), 'cost': str(cost)}


def make_provider(*, cached_provider, question: str, cache_dir: Path, root: Path, send, cap, trace: list, model: str = 'qwen/qwen3.5-9b',
                  use_cache: bool = True):
    own_psha = hashlib.sha256(lv.V6_PROMPT_TEMPLATE.read_text(encoding='utf-8').format(question=question).encode('utf-8')).hexdigest()

    def _p(cand):
        if use_cache and cached_provider is not None:
            hit = cached_provider(cand)                 # historical cache is keyed by (document, page) only
            if hit is not None:
                rec = hit[0] or {}
                psha = rec.get('prompt_sha256') or (rec.get('extraction_config') or {}).get('prompt_sha256')
                if psha == own_psha:                    # the A1-E0 prompt is question-conditioned: reuse only this question's receipt
                    trace.append({'source': 'historical_receipt_cache_hit', 'figure_id': cand.get('figure_id')}); return hit
                trace.append({'source': 'historical_receipt_other_question_skipped', 'figure_id': cand.get('figure_id')})
        res, meta = run_a1_e0_api(cand=cand, question=question, root=root, cache_dir=cache_dir, send=send, cap=cap, model=model)
        trace.append(meta)
        return res
    return _p
