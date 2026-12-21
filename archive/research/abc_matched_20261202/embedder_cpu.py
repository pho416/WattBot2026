_MODEL = None
def get_embed(root):
    """WattBot's production Jina v3 encoder (local snapshot, offline, CPU). The remote-code cache is a scratch materialization of
    data/phase2/models/hf_native whose Windows-exported blob-pointer files were resolved to their local blobs (no download, assets untouched)."""
    global _MODEL
    if _MODEL is None:
        import os, sys, glob
        from functools import partial
        cache = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026/outputs/submission_evirag_graph_20261202/hf_native_materialized'
        saved = {k: os.environ.get(k) for k in ('HF_HOME', 'HF_HUB_CACHE', 'HF_MODULES_CACHE', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'TOKENIZERS_PARALLELISM')}
        os.environ.update({'HF_HOME': cache, 'HF_HUB_CACHE': cache + '/hub', 'HF_MODULES_CACHE': cache + '/modules', 'HF_HUB_OFFLINE': '1',
                           'TRANSFORMERS_OFFLINE': '1', 'TOKENIZERS_PARALLELISM': 'false'})
        sys.path.insert(0, str(root / 'references/upstream/kohakurag/src'))
        from kohakurag.embeddings import JinaEmbeddingModel
        snap = glob.glob(str(root / 'data/phase2/models/hub/models--jinaai--jina-embeddings-v3/snapshots/*'))[0]
        _MODEL = JinaEmbeddingModel(model_name=snap, device='cpu'); _MODEL._ensure_model()
        for k, v in saved.items():          # do not leak the scratch cache env into the production builder
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        _MODEL._model.encode = partial(_MODEL._model.encode, batch_size=8)
    def embed(texts):
        return [list(map(float, v)) for v in _MODEL._model.encode(list(texts))]
    return embed
