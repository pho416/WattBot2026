# External upstream repositories

Upstreams are **not vendored** in this repository (nested clones were removed). Re-clone at the pinned SHA when needed.
"License" is what the local checkout contained; where no LICENSE file was present it says so and the upstream must be checked
before any reuse. This project makes no claim of original authorship over any mechanism listed here.

| Name | URL | Commit | License (local checkout) | Role |
|---|---|---|---|---|
| KohakuRAG | https://github.com/Kohaku-Lab/KohakuRAG | f3d27c8d24616b75508795766355632640979e5b | no LICENSE file found in checkout | **Used in final**: retrieval/indexing substrate (`kohakurag` imported by `wattbot/cp_unified_retrieval.py`, `wattbot/modelapi_submission.py`) |
| PaperQA2 (paper-qa) | https://github.com/Future-House/paper-qa | c692d0dfeac4a0296599f7fe21a253a58b7ac12a | Apache-2.0 | research-only (native evaluation) |
| IRCoT | https://github.com/StonyBrookNLP/ircot | 3c1820f698eea5eeddb4fba3c56b64c961e063e4 | LICENSE present | research-only (reference) |
| HippoRAG | https://github.com/OSU-NLP-Group/HippoRAG | d5c8329422e0a0b834a15874545cb6a74b4f9b26 | LICENSE present | research-only |
| OpenScholar | https://github.com/AkariAsai/OpenScholar | 0e9b8fb912273d3dae39e593da86e4f6d3bf8de1 | LICENSE present | research-only |
| S2G-RAG | https://github.com/nianaaa/S2G-RAG | a891e5652a8521e4ddbea1fa76771ff6819819e7 | no LICENSE file found | research-only |
| SURE-RAG | https://github.com/mouwumou/SURE-RAG | fa9ec380d32eb9092512a8d00f906828b036b0fb | LICENSE present | research-only (adapted SuRE experiments) |
| SuRE (ICLR'24) | https://github.com/bbuing9/ICLR24_SuRe | 6320590871bdfb88166c953baed27dc532f89dd8 | no LICENSE file found | research-only |
| CRAG | https://github.com/HuskyInSalt/CRAG | de7c2961ae624a1483a138c5798e1f6d0c4fb0e0 | none; partial checkout, license unverified | reference only, nothing adapted |
| FinQA | https://github.com/czyssrs/FinQA | 0f16e2867befa6840783e58be38c9efb9229d742 | LICENSE present | research-only (numeric reasoning reference) |
| TAT-QA | https://github.com/NExTplusplus/TAT-QA | 870accc41953dcde885aabeb963d94aabdc0fbc3 | LICENSE present | research-only |
| Program-of-Thoughts | https://github.com/wenhuchen/Program-of-Thoughts | 850399c3eff8c37458a9d642c4a98df287f50f3a | LICENSE present | research-only |
| evirag-bench (EviRAG) | https://github.com/amethystani/evirag-bench | 1ee7e4ab9a9ebc3cfd26c55993e27657ae93dee6 | MIT | EviRAG-derived E5 strategies / graph / retrieval roles ported into the answer stage (`wattbot/cp_*`, `repro/cp_runtime/*regen*`) |

Further reference checkouts (docling, MinerU, pymupdf4llm, CRAG-in-KDD-Cup2024, WAG_BOT, a prior wattbot-2026 repo) are listed with
SHAs in `docs/upstream/ref_repos_manifest.json`. Of these, `pymupdf4llm` is a runtime dependency (installed from PyPI, see `pyproject.toml`).
Model weights (HF hub snapshots, ONNX exports, VL reranker) are downloaded at runtime and never stored in Git.
