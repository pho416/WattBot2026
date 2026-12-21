# Restoring the project

```
git clone https://github.com/pho416/WattBot2026.git && cd WattBot2026
git checkout wattbot2026-final-0.904
python -m venv .venv && . .venv/bin/activate && pip install -e '.[test,onnx]'
python tools/verify_final_submission.py            # integrity of the 0.904 CSV
python frozen/assemble_portable.py /tmp/out.csv    # re-derive it (offline)
zstd -dc --long=26 archive/research_outputs_light.tar.zst | tar -xf - -C .   # restores outputs-style receipts/ledgers (into ./ ; move under outputs/ if code expects it)
```
Competition data: download `train_QA.csv` and `test_Q.csv` from Kaggle into `data/raw/` (`Score.py` is already at the repo root); copy `frozen/corpus/metadata.csv` there;
`python download_corpus.py` fetches the PDFs. Rebuild parsed corpus / BM25 / Kohaku native index per `docs/ASSET_MANIFEST.md`
(hash-checked). Clone upstreams at the SHAs in `docs/UPSTREAM.md` (KohakuRAG → `references/upstream/kohakurag`).
Model weights (jina-embeddings-v3 etc.) download from Hugging Face on first use.

Not in Git (raw, regenerable or too large): Kohaku `native.db` (≈458 MB), HF model caches, RAFR/GAVE image caches, PNG visual caches, conda/venv
environments, raw API request/response dumps. A compressed copy of the raw jsonl evidence (`research_outputs_heavy_raw.tar.zst`)
was kept on the original GPU server (see the closeout report for its path).

## Focused test status at archival (clean clone, no restored index)
12 production/verification test files (integrity, pipeline config, profiles, assembly, verifier, packer, EviRAG E5, observer, evidence completion, live P1 repair, graph-lite, mock pipeline): **89 passed, 4 failed, 1 skipped**.
- `test_cp_mock_pipeline::…stage17_builder_contract`, `test_cp_packer_query_top1::…frozen_b5_wrapper…`: need the rebuilt SQLite FTS index (`indexes/`), absent in a clean clone.
- `test_cp_final_evidence_observer::test_59_frozen_wire_observer_is_read_only`: needs `STABILITY_59_F1_RESULTS.json` (>256 KB, only in the raw heavy archive, not in Git).
- `test_cp_graph_lite::…replaces_evidence_centric_sample_only_for_gated_questions`: fails on assertion (`evidence_centric` vs `graph_lite`) in the research-only graph-lite experiment; also fails in the original worktree, i.e. pre-existing, not caused by cleanup.
Final-submission integrity test passes.
