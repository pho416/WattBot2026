# Upstream repository inventory

Verified 2026-11-14. Scope: source acquisition, provenance and static completeness checks only. No upstream installation, model execution, paid inference, benchmark, index rebuild or WattBot implementation change.

## Inventory and status

**READY** means executable source, configuration/examples and license are available for an execution-path audit, **not** that inference ran or the published result is reproducible. **PARTIAL** identifies a concrete source, licensing or reproduction limitation. **UNAVAILABLE** means no accessible implementation was established. Dependencies and weights were deliberately not installed/downloaded for any candidate.

| Project / verified upstream | Local source | Exact HEAD | License / reuse boundary | Status |
|---|---|---|---|---|
| [KohakuRAG](https://github.com/Kohaku-Lab/KohakuRAG) | [E:/ref_repos/KohakuRAG](../../../ref_repos/KohakuRAG) | `f3d27c8d24616b75508795766355632640979e5b` | Apache-2.0 declared in pyproject; no tracked root LICENSE/COPYING detected. Resolve notice packaging before copying. Dependencies/model licenses separate. | PARTIAL; executable source audit ready |
| [PaperQA2 / PaperQA family](https://github.com/Future-House/paper-qa) | [E:/ref_repos/paper-qa](../../../ref_repos/paper-qa) | `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` | Root Apache-2.0; PyMuPDF reader package AGPL-3.0; Docling/Nemotron/pypdf reader packages have their own licenses. Do not assume root license covers every reader. | READY for public-package audit |
| [PaperQA3](https://github.com/Future-House/paper-qa/discussions/1211) | No verified public implementation; PaperQA2 checkout is not PaperQA3 | None | No public code-reuse grant established for PaperQA3 | UNAVAILABLE |
| [OpenScholar](https://github.com/AkariAsai/OpenScholar) | [E:/ref_repos/OpenScholar](../../../ref_repos/OpenScholar) | `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1` | Root Apache-2.0; bundled Contriever LICENSE is CC-BY-NC-4.0; training subtree BSD-3-Clause. Model/data terms separate. | READY for inference-source audit; full reproduction conditional |
| [APEX CRAG](https://github.com/USTCAGI/CRAG-in-KDD-Cup2024) | [E:/ref_repos/CRAG-in-KDD-Cup2024](../../../ref_repos/CRAG-in-KDD-Cup2024) | `df3fea49e365520124453de85b70063a634c4b4d` | No tracked LICENSE/COPYING/NOTICE detected; public visibility does not authorize reuse. | PARTIAL; research-only source audit |
| [BensonAnalyst WattBot](https://github.com/BensonAnalyst/wattbot-2026) | [E:/ref_repos/wattbot-2026](../../../ref_repos/wattbot-2026) | `78d552437c33b8ee351b2e1e5cc06a67e02849d4` | MIT; retain copyright/license. Dependencies and competition data remain separate. | READY |
| [WAG_BOT](https://github.com/pho416/WAG_BOT) | [E:/ref_repos/WAG_BOT](../../../ref_repos/WAG_BOT) | `3410f93bf82c3cf618b5c89c462eca0faa4aad0c` | No tracked LICENSE/COPYING detected; reuse permission unestablished. | PARTIAL; research-only source audit |
| [HiKEY official author project](https://gyuhoshim.github.io/projects/hikey/) | None | None | No official code repository or code license verified | UNAVAILABLE |
| [ElectricSheep paper-linked source](https://gitlab.aicrowd.com/shizueyy/crag-new) | None | None | Source and license inaccessible | UNAVAILABLE |
| [Docling](https://github.com/docling-project/docling) | [E:/ref_repos/docling](../../../ref_repos/docling) | `31d14a74b7bddc850541ab8363b8585085845313` | MIT; model/dependency terms separate | READY for parser audit |
| [MinerU](https://github.com/opendatalab/MinerU) | [E:/ref_repos/MinerU](../../../ref_repos/MinerU) | `f0497e0c6e9575fa553ce57cc9aa867906a00572` | `LicenseRef-MinerU-Open-Source-License`: Apache-2.0 plus additional commercial thresholds and online-service attribution. Not plain Apache-2.0. | READY for parser audit; reuse conditional |
| [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm) | [E:/ref_repos/pymupdf4llm](../../../ref_repos/pymupdf4llm) | `1200f2aea92939a267eb0dbd7a0701c49b5084c5` | AGPL-3.0 or Artifex commercial license | PARTIAL; source audit ready, runtime packaging incomplete |

All nine local repositories have the expected origin URL and **zero porcelain working-tree entries** after acquisition. Existing three repositories retained their original HEADs and clean state. Git ownership checks required per-command `-c safe.directory=<exact path>`; no global Git configuration was changed.

## Acquisition and official identity

Reused the verified [source manifest](SOURCE_MANIFEST.json) and [upstream audit](UPSTREAM_CODE_AUDIT.md) for Kohaku, Benson, PaperQA, OpenScholar and APEX. WAG_BOT identity was confirmed by its origin and local README. Parser identities were checked against the official GitHub repository metadata and project documentation, then confirmed from checked-out README/packaging/license files. APEX's source URL also appears in the authors' [CRAG solution poster](https://mingyue-cheng.github.io/files/posters/crag_kddcup.pdf).

New clones: **paper-qa, OpenScholar, CRAG-in-KDD-Cup2024, docling, MinerU, pymupdf4llm**. Each used `--depth 1 --filter=blob:none --no-checkout`, process-local `GIT_LFS_SKIP_SMUDGE=1`, noninteractive Git and disabled checkout hooks. Sparse checkout was then materialized for source extensions, Markdown/docs, license files and YAML/TOML/configuration; PaperQA's JSON presets and lockfiles were explicitly included. No submodules were initialized. No pretrained weights, OCR checkpoints or document datasets were checked out/downloaded.

These are intentionally **source-only sparse checkouts**: images, sample PDFs, CSV/JSONL/parquet datasets, notebooks, binary models and most JSON resources are excluded. Their absence is not an upstream defect. Tracked file inventory remains available with `git ls-tree -r --name-only HEAD`; obtaining an omitted source configuration requires an explicit narrow checkout, not broad sparse-disable or package setup. Shallow clones do not contain the complete release/branch history.

### Unavailable sources

- **PaperQA3:** the public checkout README still identifies PaperQA2. In the [official discussion #1211](https://github.com/Future-House/paper-qa/discussions/1211), a maintainer stated on 2026-07-04 that there were no plans to open-source PaperQA3. No public PaperQA3 branch/release or separate official implementation was established; no replacement repository was invented.
- **HiKEY:** the [author project](https://gyuhoshim.github.io/projects/hikey/) and [ACL publication](https://aclanthology.org/2026.acl-long.818/) identify the work. The project displays “Code” without a hyperlink. GitHub name search did not establish an author-linked implementation; unrelated HiKey hardware repositories were ignored. This is an availability finding, not proof that code can never be released.
- **ElectricSheep:** its [primary technical report](https://openreview.net/pdf?id=swS1zdNlQ0) explicitly names the GitLab URL above. Web access returned “not accessible via this tool.” A noninteractive, credential-free `git ls-remote ... HEAD` also produced no result and was interrupted after remaining stalled for several minutes (exit 1 after interruption). No HTTP status, authentication cause, HEAD or license could be established. No clone or substitute was created.

## Executable source and reproduction boundaries

| Repository | Concrete audit entry points / configuration | Deliberately absent dependencies or unresolved reproduction boundary |
|---|---|---|
| KohakuRAG | `src/kohakurag/indexer.py`, `datastore.py`, `pipeline.py`, `parsers.py`, `vision.py`; README/examples and pyproject | KohakuVault, Torch/Transformers, embedding/vision/generator weights or endpoints. Hierarchical code is present; frequency/score aggregation is not a learned cross-encoder. |
| PaperQA | `src/paperqa/agents/{main,tools,search,env}.py`, `docs.py`, `core.py`; `src/paperqa/configs/*.json`, reader packages, tests, pyproject/uv.lock | fhaviary/fhlmi, Tantivy, reader dependencies and LLM/embedding endpoints. Public code does not establish access to private paper APIs/citation traversal or faithfully reproduce all published/private functionality. Current commit is not automatically the exact 2024 paper release. |
| OpenScholar | `run.py`, `src/open_scholar.py`, instructions/search API modules; `retriever/src`, `retriever/api`, RIC YAML; training source | Generator/retriever checkpoints, peS2o corpus/index and API credentials, spaCy model. Evaluations live in separately linked repositories, not this clone. Inspected peS2o feedback retrieval is commented out at line 658; Semantic Scholar recovery is a separate enabled route. |
| APEX | `main.py`, `models/model.py`, `models/load_model.py`, `models/router/router.py`, `models/retrieve/{retriever,build_vector_db}.py`, prompts and requirements | Trained domain/dynamism BGE-M3 routers, generator/embedding assets, mock-API data and tokenizer resources. Source graph auditable; runtime and reuse are not cleared. |
| Benson | `src/`, notebooks/examples, tests, requirements, README/WRITEUP | PDF corpus, embedding assets, API key/model. Prompt/normalization source is available; leaderboard claims are not local reproduction evidence. |
| WAG_BOT | `wattbot/{corpus,retrieval,reasoning,generation,evaluation}.py`, CLI, scripts, requirements, docs | Corpus/indexes/model assets. README documents CPU checks and incomplete GPU answer evaluation; no independently reproduced end-to-end accuracy established here. |
| Docling | `docling/document_converter.py`, `docling/pipeline/`, PDF backends, `datamodel/pipeline_options.py`, examples/docs; pyproject, uv.lock | Checkout packages `docling-slim` 2.150.0. `docling-core`, `docling-parse`/PDFium and selected OCR/layout/table/VLM extras are separate dependencies; model artifacts absent. Main repository alone is not every dependency's source. |
| MinerU | `mineru/cli/main.py`, `kit/main.py`, `backend/analysis/pdf/{pipeline,layout,tables,ocr}.py`, postprocessing, model source, docs/pyproject | Version 4.2.2; docvortex, mineru-vl-utils, ONNX runtime and backend-specific models; optional Torch/Transformers/vLLM. Do not run auto-download paths during audit. License requires separate commercial permission above 100M MAU or USD20M monthly revenue, and online-service attribution. |
| PyMuPDF4LLM | `src/helpers/{pymupdf_rag,document_layout}.py`, table HTML/chunking helpers, `src/ocr`, examples and tests | Current README says runtime moved into PyMuPDF 2.x and package is a transition placeholder. `src/__init__.py` imports `versions_file`, absent from this tracked tree; OCR ONNX artifact deliberately excluded. Audit retained source, but resolve official PyMuPDF build/source/version before claiming standalone faithful execution. |

License findings come from the pinned checkouts, not badges alone. Research inspection and legal reuse are separate. No license exceptions were inferred from competition participation.

## Existing snapshots and next audit directories

The existing [source_snapshots](source_snapshots/) contains **32 files**: 19 PaperQA and 13 OpenScholar files. Both new checkout HEADs equal their previously recorded manifest commits. All 32 snapshot files match their corresponding checkout text after line-ending and trailing-whitespace normalization; byte hashes differ, so do not silently replace their recorded hashes. Preserve these snapshots as earlier audit evidence; use the external Git checkouts for future full execution-path inspection. No snapshot was deleted, overwritten or expanded.

- **Full-mechanism execution-path audit:** use the exact KohakuRAG, paper-qa, OpenScholar and Benson directories in the inventory. APEX/WAG_BOT can be inspected but remain research-only until reuse permission is established.
- **Scientific PDF/table/figure/equation source audit:** use docling, MinerU and pymupdf4llm, plus PaperQA reader packages and Kohaku parsing/vision source. This establishes source access, not extraction accuracy or chart-understanding capability.
- **Faithful backbone reproduction preparation:** public PaperQA2 and Benson are the clearest licensed source starting points; OpenScholar remains conditional on retriever/checkpoint/API choices and subtree licenses; Kohaku requires license-notice completion and dependency assets. None was executed or certified as a faithful published-result reproduction in this task.
- **Research-only comparison without executable source:** PaperQA3, HiKEY and ElectricSheep. Do not represent their paper mechanisms as locally verified implementation.

**Summary:** three existing repositories reused unchanged; six new source-only repositories cloned; three requested systems have no accessible verified public implementation. Use the nine exact external directories above in the next SOTA selection task. WattBot code, tests, indexes, Score.py, protected evaluation data, historical predictions and earlier manifests remain untouched. Stop here before installation, benchmark or architecture changes.
