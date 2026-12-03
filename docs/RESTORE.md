# Restoring the project

```
git clone https://github.com/pho416/WattBot2026.git && cd WattBot2026
git checkout wattbot2026-final-0.904
python -m venv .venv && . .venv/bin/activate && pip install -e '.[test,onnx]'
python tools/verify_final_submission.py            # integrity of the 0.904 CSV
python frozen/assemble_portable.py /tmp/out.csv    # re-derive it (offline)
zstd -dc --long=26 archive/research_outputs_light.tar.zst | tar -xf - -C .   # restores outputs-style receipts/ledgers (into ./ ; move under outputs/ if code expects it)
```
Competition data: download `train_QA.csv`, `test_Q.csv`, `Score.py` from Kaggle into `data/raw/`; copy `frozen/corpus/metadata.csv` there;
`python download_corpus.py` fetches the PDFs. Rebuild parsed corpus / BM25 / Kohaku native index per `docs/ASSET_MANIFEST.md`
(hash-checked). Clone upstreams at the SHAs in `docs/UPSTREAM.md` (KohakuRAG → `references/upstream/kohakurag`).
Model weights (jina-embeddings-v3 etc.) download from Hugging Face on first use.

Not in Git (raw, regenerable or too large): Kohaku `native.db` (≈458 MB), HF model caches, RAFR/GAVE image caches, PNG visual caches, conda/venv
environments, raw API request/response dumps. A compressed copy of the raw jsonl evidence (`research_outputs_heavy_raw.tar.zst`)
was kept on the original GPU server (see the closeout report for its path).
