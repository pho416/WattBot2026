"""Zero-cost: do the graph passages contain the decisive spans? (diagnosis set only; controls held out). Eval-side: reads allowlisted gold."""
import json, sys, re, importlib.util
from pathlib import Path
M = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'; W = '/mmlab_students/storageStudents/nguyenvd/utrg-tribc/wt_sprint'
sys.path.insert(0, M); sys.path.insert(1, M + '/outputs/research/phase2_failure_analysis_20261202')
import wattbot; wattbot.__path__.insert(0, W + '/wattbot')
import allowlist as al
from wattbot import cp_measurement_binding as mb, cp_evirag_graph as eg
s = importlib.util.spec_from_file_location('r', M + '/outputs/research/binding_experiment_20261203/run.py'); run = importlib.util.module_from_spec(s); s.loader.exec_module(run)
DECISIVE = {'q011': ['Flan-T5-xxl'], 'q045': ['365'], 'q103': ['evaporat'], 'q029': ['3.1 L/kWh', '0.18'], 'q221': ['520', '433.2'], 'q052': ['2.9'],
            'q291': ['reducing the scale'], 'q441': ['renewable energy capacity'], 'q293': ['real income effect'], 'q432': ['GPT-4', 'Claude']}
ids = set(sys.argv[1:]) or set(DECISIVE); G = al.gold(); ctx = run.contexts(ids)
emb = importlib.util.module_from_spec(importlib.util.spec_from_file_location('e', M + '/outputs/research/abc_matched_20261202/embedder_cpu.py'))
emb.__spec__.loader.exec_module(emb); _raw = emb.get_embed(Path(M)); _cache = {}
def embed(texts):
    miss = [t for t in texts if t not in _cache]
    if miss:
        for t, v in zip(miss, _raw(miss)): _cache[t] = v
    return [_cache[t] for t in texts]
variants = dict(sys.argv[1:] and [] or [])
def cov(ps, spans):
    return [any(re.search(r'(?<![\d.])' + re.escape(sp) if sp[0].isdigit() else re.escape(sp), p['text'], re.I) for p in ps) for sp in spans]
for q in sorted(ids):
    c = ctx[q]; eff = c['effective']; question = G[q]['question']
    allb = [{'text': t} for _, t in mb.blocks(eff)]
    res = {'context': cov(allb, DECISIVE[q]),
           'G0_boost': cov(eg.select_passages(eff, question, boost=c.get('boost') or ()), DECISIVE[q]),
           'old_noboost': cov(eg.select_passages(eff, question), DECISIVE[q])}
    res['mmr_dense_k10'] = cov(mb.select_passages_unbiased(eff, question, embed), DECISIVE[q])
    if hasattr(mb, 'select_passages_hybrid'):
        res['hybrid_k10'] = cov(mb.select_passages_hybrid(eff, question, embed), DECISIVE[q])
        res['hybrid_k14'] = cov(mb.select_passages_hybrid(eff, question, embed, k=14), DECISIVE[q])
    print(q, ' '.join(f'{k}={"".join("1" if x else "0" for x in v)}' for k, v in res.items()), flush=True)
