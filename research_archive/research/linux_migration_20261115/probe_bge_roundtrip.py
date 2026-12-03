from __future__ import annotations

import asyncio
import json
from pathlib import Path
import runpy
import time

OUTPUT = Path(__file__).resolve().parent
context = runpy.run_path(str(OUTPUT / 'probe_native_retrieval.py'))
ROOT = context['ROOT']
save = context['save']


def main():
    if (OUTPUT / 'bge_native_embedding_roundtrip.json').exists():
        raise RuntimeError('Completed embedding probe must not be overwritten')
    import numpy as np
    import torch
    from wattbot.common import read_jsonl
    from wattbot.neural_assets import load_asset
    from wattbot.neural_backend import load_neural_model

    torch.set_num_threads(4)
    started = time.perf_counter()
    directory = ROOT / 'indexes/phase2/bge'
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['fingerprint']['backend'] == 'torch'
    assert manifest['fingerprint']['quantization'] == 'none'
    asset = load_asset(ROOT / 'data/phase2/models', 'embedding')
    model = load_neural_model('embedding', asset, ROOT / 'data/phase2/models', 'cpu')
    model.max_seq_length = manifest['fingerprint']['max_length']
    windows = read_jsonl(directory / 'mapping.jsonl')
    rows = [position for position, window in enumerate(windows)
            if len(window['text']) < 1000][:3]
    assert len(rows) == 3
    embeddings = np.load(directory / 'embeddings.npy', mmap_mode='r', allow_pickle=False)
    expected = embeddings[rows]
    vectors = model.encode_document([windows[row]['text'] for row in rows], prompt='',
                                    normalize_embeddings=True, show_progress_bar=False)
    assert vectors.shape == expected.shape
    assert np.isfinite(vectors).all()
    delta = np.abs(vectors - expected)
    matches = bool(np.allclose(vectors, expected, atol=1e-5, rtol=1e-4))
    save('bge_native_embedding_roundtrip.json', {
        'rows': rows, 'window_ids': [windows[row]['window_id'] for row in rows],
        'dimension': int(expected.shape[1]), 'max_absolute_delta': float(delta.max()),
        'matches_existing_document_embeddings': matches, 'atol': 1e-5, 'rtol': 1e-4,
        'seconds': time.perf_counter() - started, 'device': 'cpu',
        'indexes_rebuilt': 0, 'paid_api_calls': 0, 'network_disabled': True})
    assert matches, 'Fresh BGE embeddings differ from preserved embeddings'
    print(json.dumps({'matches': matches, 'max_absolute_delta': float(delta.max())}), flush=True)


if __name__ == '__main__':
    main()
