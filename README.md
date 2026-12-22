<div align="center">

# EviWatt

**An evidence-centric RAG system for cited question answering on the environmental impact of AI**

*EviWatt: Hệ thống hỏi đáp RAG hướng bằng chứng về tác động môi trường của AI*

[![tests](https://github.com/pho416/WattBot2026/actions/workflows/tests.yml/badge.svg)](https://github.com/pho416/WattBot2026/actions/workflows/tests.yml)
![Kaggle private leaderboard](https://img.shields.io/badge/Kaggle%20private%20LB-0.932%20%C2%B7%20top%2010-e0115f)
![Kaggle public leaderboard](https://img.shields.io/badge/public%20LB-0.904-0b1f4b)
![Python](https://img.shields.io/badge/python-3.11-3776ab)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[Live demo: browse all 317 answers →](https://pho416.github.io/WattBot2026/)**

<img src="docs/assets/demo-overview.jpg" alt="WattBot2026 answer explorer: key results, leaderboard progression and the pipeline" width="880">

</div>

EviWatt answers questions about the energy, water and carbon footprint of AI from a fixed corpus of 122 scientific
papers and reports. Every answer comes with a value, its unit and the documents that support it, or the system declines
when the corpus holds no evidence. It was built for the Kaggle WattBot 2026 challenge (hence the repository name) as the
course project of *Các kỹ thuật lập trình trong Trí tuệ nhân tạo* (AI Programming Techniques), University of
Information Technology, VNU-HCM; instructor Đặng Văn Thìn; author Bùi Cao Trí.

## Results

WattBot 2026 is a Kaggle challenge. Each question about AI's environmental footprint must be answered from a fixed corpus,
with a value, a unit and the supporting documents, or marked as not answerable from the corpus.

| | |
|---|---|
| **Private leaderboard** | **0.932, top 10** |
| Public leaderboard | 0.904 |
| Test questions answered | 317 |
| Corpus | 122 papers and reports |
| Answered "not in the corpus" | 29 |

Public leaderboard progression: 0.843 (early baseline) → 0.897 → 0.899 → **0.904** (final submission).

The official scorer (`Score.py`) weights answer value 0.75 (numbers within ±0.1%), citation F1 0.20 and correct
refusals 0.05. Answering a question the corpus cannot support scores zero, so guessing is worse than abstaining.

## What it answers

Real answers from the final submission:

| Question | Answer | Source |
|---|---|---|
| When training GPT-3 in a data center in Arizona, how many user requests would it take to consume a 500 ml bottle of water? | **16.7** requests | `li2025b`, Table 1 |
| The well-known "five cars" carbon footprint estimate is based on what specific and infrequently performed AI process? | **neural architecture search (NAS)** | `luccioni2025c`, `dodge2022` |
| For every medium-length GPT-3 completion, roughly how many 500 mL bottles of water does the model "drink"? | **0.02 – 0.1** bottles | `li2025b` |
| How many liters of water were used for cooling during OpenAI's GPT-4 training run? | **not in the corpus** | none |

Browse all 317 in the [live demo](https://pho416.github.io/WattBot2026/).

## How it works

```mermaid
flowchart LR
  Q([Question + expected unit]) --> P[Planner<br/>evidence plan, query repair]
  P --> R[Hybrid retrieval<br/>BM25 + BM25L + Jina v3<br/>over KohakuRAG nodes, RRF]
  R --> K[Evidence packing<br/>packer, table and source-local recovery,<br/>optional figure reading on GPU]
  K --> M[Answer model<br/>DeepSeek V4.1 Flash, scope-aware prompt]
  M --> G[Citation grounding<br/>tolerance-aware E5 selection]
  G --> V[Deterministic verifier<br/>+ citation lock]
  V --> A([value · unit · ref_ids · explanation])
```

The whole configuration is one file, [`configs/pipeline.json`](configs/pipeline.json) (profile `final`; it was called
`candidate_v2` during the competition, see [`archive/candidates/`](archive/candidates/README.md)). Each stage is
described in [`docs/research/AUTHORITATIVE_PIPELINE.md`](docs/research/AUTHORITATIVE_PIPELINE.md). Borrowed mechanisms
(KohakuRAG, EviRAG and others) are credited in [`docs/UPSTREAM.md`](docs/UPSTREAM.md), and no original contribution is
claimed for them.

The submitted file is **not** the output of a single live run. It combines the run of this pipeline with three selective
post-production steps: EviRAG-derived regeneration, two answers recovered from figures, and a rule that writes `>600` as
`600`. Live runs are also stochastic. The full lineage is in
[`frozen/submission_final_20261203/PROVENANCE.md`](frozen/submission_final_20261203/PROVENANCE.md).

## Requirements

What you need depends on what you want to run:

| Task | Python | OS | Hardware | Other |
|---|---|---|---|---|
| Check and rebuild the submitted file (`verify_final_submission.py`, `assemble_portable.py`) | ≥ 3.9, standard library only | any | any | nothing |
| Browse the answers locally (`demo/`) | ≥ 3.9, standard library only | any | any | a web browser |
| Install the package, run `wattbot finalize` and the test suite | 3.11 | Linux or macOS (CI: Ubuntu) | 4+ cores | `pip install -r requirements.txt` |
| Live pipeline (`wattbot ask`), text-only | 3.11 | Linux x86_64 | 4+ cores, ≥ 16 GB RAM, ≈ 4 GB disk | OpenRouter API key, corpus and indexes (below) |
| Live pipeline with figure reading | 3.11 | Linux x86_64 | NVIDIA GPU, ≈ 24 GB VRAM (estimate), + ≈ 25 GB disk | `bash scripts/setup_visual.sh` |

Python dependencies:

- [`requirements.txt`](requirements.txt) lists every package, with versions, for the package, the live pipeline and the
  tests: `pip install -r requirements.txt` (CPU PyTorch is fetched from the PyTorch index).
- [`requirements-linux.lock.txt`](requirements-linux.lock.txt) pins the exact Linux environment that produced the
  submission; [`scripts/setup_env.sh`](scripts/setup_env.sh) installs it into `.venv` and clones KohakuRAG at the pinned
  commit `f3d27c8d`.
- [`pyproject.toml`](pyproject.toml) declares the same dependencies as extras: `test`, `dev`, `onnx`, `live`.

The live pipeline also needs data that is not in Git: the competition files (`train_QA.csv`, `test_Q.csv`, downloaded
from Kaggle into `data/raw/`), the 122 corpus PDFs (`bash scripts/prepare_corpus.sh`), the Jina embeddings v3 model
(`bash scripts/prepare_models.sh`) and the indexes (`python scripts/build_indexes.py native` and `sidecar`). Put the API
key in `.env.openrouter` (copy `.env.example`) or export `OPENROUTER_API_KEY`. `python -m wattbot ask --check` lists
whatever is still missing. Full steps are in [`docs/USAGE.md`](docs/USAGE.md).

## Quick start

```bash
git clone https://github.com/pho416/WattBot2026.git && cd WattBot2026

# 1. Check and re-derive the submitted file: offline, free, any Python >= 3.9
python tools/verify_final_submission.py           # OK: submission_final.csv intact
python frozen/assemble_portable.py /tmp/final.csv  # sha256 ... MATCH
# after `pip install -e .`: rebuild it from the frozen per-question predictions, byte for byte
python -m wattbot finalize

# 2. Browse every answer in a local web page: no assets, no API key
python demo/build_data.py && python -m http.server -d demo 8000   # open http://127.0.0.1:8000

# 3. Ask new questions with the live pipeline: Linux, assets and an OpenRouter key (see docs/USAGE.md)
python -m wattbot ask --check
python -m wattbot ask --question "How much water does training GPT-3 consume?" --unit liters \
       --budget-usd 0.05 --visual off --yes-spend
```

A live answer costs about USD 0.003. Spending is refused unless you pass both `--budget-usd` and `--yes-spend`, and
`--dry-run` shows what would run without calling the API.

## Demo

**[pho416.github.io/WattBot2026](https://pho416.github.io/WattBot2026/)**: a static page, built from `demo/` and deployed
by GitHub Pages on every change, that explores the 317 submitted answers. You can search them, filter by answer type or cited
paper, and read each answer with its unit, explanation and links to the sources. It needs nothing beyond this repository.

<img src="docs/assets/demo-explorer.jpg" alt="Answer explorer: question list on the left, the selected answer with its explanation and source on the right" width="880">

## Documentation

| | |
|---|---|
| [`docs/USAGE.md`](docs/USAGE.md) | installation, live inference, rebuilding indexes, troubleshooting |
| [`docs/ASSET_MANIFEST.md`](docs/ASSET_MANIFEST.md) | data, indexes and models that are not in Git, with hashes |
| [`docs/RESEARCH_INDEX.md`](docs/RESEARCH_INDEX.md), [`docs/research/DECISION_LOG.md`](docs/research/DECISION_LOG.md) | every experiment, including the negative results |
| [`docs/RESTORE.md`](docs/RESTORE.md) | restoring the archived project; the 2026-12-21 history rewrite |
| [`docs/UPSTREAM.md`](docs/UPSTREAM.md), [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) | upstream projects and their licenses |
| [`CHANGELOG.md`](CHANGELOG.md) | notable changes |

Limitations: estimates on exposed development questions are small and partly design-contaminated, provider responses are
nondeterministic, and the index rebuild path has not been verified on a clean machine. The production corpus and index
bundle stays private because it contains the papers' full text, but `docs/asset_sha256.txt` lets you check a rebuild
against it.

## Repository layout

| Path | Content |
|---|---|
| `src/wattbot/` | the final pipeline, one package per stage (below) |
| `configs/pipeline.json` | the final configuration; `configs/inference/` holds the KohakuRAG answer-head profiles it builds on |
| `frozen/` | submitted CSV and its lineage, corpus metadata |
| `tests/` | tests of the final pipeline. `python -m pytest` runs what CI runs; `--assets` adds tests that need local data. Linux/macOS |
| `demo/` | static answer explorer (GitHub Pages) |
| `demo_evidence/` | local replay from a question to the highlighted evidence in the cited PDF |
| `scripts/`, `tools/` | environment setup, index building, the offline submission check |
| `archive/` | everything that is not the final pipeline: earlier candidates, research stages, experiments, their tests ([README](archive/README.md)) |
| `docs/` | documentation; `docs/history/` holds earlier phase notes |

Inside `src/wattbot/`, in pipeline order:

| Package | Stage |
|---|---|
| `corpus/` | PDF download and parsing, chunking, BM25 index, table extraction |
| `retrieval/` | BM25/BM25L/Jina hybrid retrieval, fusion, query expansion, role-based retrieval; `packing/` builds the context |
| `evidence/` | evidence selection and recovery (tables, units, same document); `post_packer/` orders it and places it in the prompt |
| `visual/` | optional figure reading: figure inventory, RAFR reranker, Qwen figure extraction (GPU) |
| `generation/` | planner, prompts, LLM transport with a budget ledger, the answer stage |
| `grounding/` | citation validation and lock, tolerance-aware E5 vote, deterministic verifier, numeric checks |
| `submission/` | CSV export, numeric serialization, `finalize` and `verify` |
| `pipeline/` | the run itself: configuration, per-question runner, sharded submission run, recovery passes |
| `native/` | the KohakuRAG/PaperQA backbone runners that the pipeline's request builder is built on |

## Citation

```bibtex
@software{wattbot2026,
  author = {Bùi Cao, Trí},
  title  = {EviWatt: An Evidence-Centric RAG System for Cited Question Answering on the Environmental Impact of AI},
  year   = {2026},
  url    = {https://github.com/pho416/WattBot2026}
}
```

Metadata for GitHub's "Cite this repository" button is in [`CITATION.cff`](CITATION.cff).

## License

The code is released under the [MIT License](LICENSE). `Score.py`, the competition data, the corpus papers, model weights
and third-party code keep their own terms; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
