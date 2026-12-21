# Using WattBot2026

Full instructions for live inference, index rebuilding, offline reproduction and troubleshooting. The overview is in the
[README](../README.md).

**Two different things you can do**, not to be confused:

| | What it is | Needs | Costs |
|---|---|---|---|
| **A. Live inference** (`python -m wattbot ask …`) | runs the final pipeline on any question | assets (corpus, indexes, Jina model), OpenRouter key, Linux; GPU only for the optional multimodal mode | paid API calls |
| **B. Offline reproduction of the submitted CSV** | re-derives the submitted file from frozen artifacts | nothing but Python | free |

## 1. Installation (live inference)
**Platform.** Linux x86_64, Python 3.11 (the pins in `requirements-linux.lock.txt` were resolved for 3.11; 3.12+ untested).
**Status of this section:** the scripts below were written from the repository's own pinned files and commands but have **not been executed
on a clean machine**. `ask`'s input handling, budget guards and output formatting are unit-tested offline (`tests/test_ask_cli.py`);
the full retrieval/generation path was last run on the original server before it was cleaned up.

### 1.1 Mandatory
| Step | Command | Notes |
|---|---|---|
| Python env + pinned deps + KohakuRAG@`f3d27c8d` | `bash scripts/setup_env.sh` | creates `.venv`, installs CPU torch stack, clones KohakuRAG into `outputs/research/linux_migration_20261115/upstream/kohaku` |
| OpenRouter key | `cp .env.example .env.openrouter` and fill in, or `export OPENROUTER_API_KEY=...` | never committed (git-ignored) |
| Competition files | download `train_QA.csv` and `test_Q.csv` from Kaggle into `data/raw/` | not redistributed; only needed for `--id/--ids/--all` and scoring. The official scorer `Score.py` is already at the repo root, unchanged (see `THIRD_PARTY_NOTICES.md`) |
| Corpus, parsing, BM25 | `bash scripts/prepare_corpus.sh` | downloads 122 PDFs (~320 MB) from the public sources in `frozen/corpus/metadata.csv`, parses, builds `indexes/bm25` |
| Jina embeddings v3 | `bash scripts/prepare_models.sh` | ~1.4 GB, revision `ab036b02…` |
| Native KohakuRAG index | `python scripts/build_indexes.py native` | **slow, unverified** (embeds the whole corpus on CPU; wraps `wattbot.native.kohaku_live.prepare`) |
| FTS5 lexical sidecar | `python scripts/build_indexes.py sidecar` | **unverified**; wraps the Stage 8D builder; the production lexical retrieval reads it |
| Check | `python -m wattbot ask --check` | lists every missing asset with the fix |

**Important caveat on indexes.** The original native index was built from a specific corpus snapshot and is bound by hash
(`docs/ASSET_MANIFEST.md`: chunks `190cc354…`, parse manifest `34ef6121…`, index manifest `33b17c7e…`). Re-downloaded PDFs may differ
from the originals; if the hash gates fail, the rebuilt index is not the production index and results may differ. The original index
bundle is kept private by the author and not distributed, because it contains the extracted full text of the corpus papers.
Check a rebuild against production with `sha256sum -c docs/asset_sha256.txt`. Treat the index rebuild as the least-verified step.

**Dependencies.** `pyproject.toml` is the one place that declares what the package needs (extras: `test`, `onnx`, `live`).
The exact, hash-critical Linux pins are in `requirements-linux.lock.txt`, which `scripts/setup_env.sh` installs.
The optional GPU visual mode has its own pins (`src/wattbot/visual/visual_manifest.json`, torch 2.7.1+cu118) in a separate venv.
Older requirement files are kept only as history in `archive/repro/legacy/` and `archive/repro/checkpoint_20261118/`.

### 1.2 Optional: multimodal (visual) mode
`bash scripts/setup_visual.sh` (runs `python -m wattbot visual install` and `verify`): separate venv, Qwen3.5-9B (A1-E0 figure
extraction) and Qwen3-VL-Reranker-2B (RAFR), pins in `src/wattbot/visual/visual_manifest.json`. Without it use `--visual off`.

### 1.3 Hardware (estimates; not benchmarked on a clean machine)
| | Text-only | Multimodal |
|---|---|---|
| CPU / RAM | 4+ cores (builders force CPU, 4 threads); ≥ 16 GB RAM (estimate) | same |
| GPU | none | NVIDIA, driver supporting CUDA 11.8 wheels (historical: torch 2.7.1+cu118); VRAM ≥ 24 GB is an **estimate** from the ~19 GB of weights |
| Disk | ≈ 4 GB (PDFs 0.3, Jina 1.4, native.db ≈ 0.5, indexes, venv) | + ≈ 20–25 GB (weights + venv) |
| API | OpenRouter account | same |

## 2. Inference
`python -m wattbot ask` is a thin wrapper: it writes per-question input files and runs the existing
`python -m wattbot pipeline run` (configuration: `configs/pipeline.json`) once per question in one run directory with a shared spend ledger. It reimplements nothing.
Spending is refused unless you pass **both** `--budget-usd B` and `--yes-spend`; `--dry-run` shows exactly what would run with no API call.
Cost reference: the 59-question dev evaluation of an earlier configuration of this pipeline cost USD 0.165 (≈ 0.003 per question, 257 calls); per-question latency was not recorded.
Always set a cap with headroom.

| Goal | Command |
|---|---|
| One free-text question | `python -m wattbot ask --question "…" --unit kWh --budget-usd 0.05 --yes-spend` |
| One dataset id | `python -m wattbot ask --id q003 --budget-usd 0.05 --yes-spend` |
| Several ids | `python -m wattbot ask --ids q003,q009,q045 --budget-usd 0.20 --yes-spend` |
| A file (CSV `question[,id,answer_unit]` or JSON list) | `python -m wattbot ask --file my_questions.csv --budget-usd 0.50 --yes-spend --out runs/mine` |
| Whole test set (317) | `python -m wattbot ask --all --budget-usd 2.00 --yes-spend --out runs/full` |
| Text-only (no visual stage) | add `--visual off` (output is labelled `text-only`; it is **not** the full pipeline) |
| Full multimodal | default (`--visual auto`); refuses to start if the GPU/VLM runtime is missing — it never silently downgrades |
| Resume after a stop | same command with `--resume --out <dir>` (completed answers and the ledger are kept; no automatic paid retry) |

`--unit` matters for numeric questions (the pipeline conditions on the expected unit; default `is_blank`).
`--all` reproduces the *procedure*, not the 0.904 file (see Section 4).

**Example output**
```
[adhoc-001] How much water does training GPT-3 consume?
  answer      : <value>
  unit        : <unit>
  reference   : <ref_id> - <document title>
  explanation : <one-to-two sentence justification citing the sources>
  mode        : final pipeline, text-only (visual stage disabled)
```
(format only; placeholders, not output from a real run). Files written to `--out`: `answers.json`, `answers.csv` (official submission columns), `run/`
(ledger, checkpoint with raw samples, effective config), `logs/`.

## 3. Rebuilding indexes
See 1.1. Indexes, model caches, PNG caches and virtualenvs are never in Git.

## 4. Offline reproduction of the frozen 0.904 submission (free)
```bash
python -m wattbot verify                                      # SHA256, 317 rows, ids, diff vs base == {q077, q495}
python -m wattbot finalize --out /tmp/finalize                # strict export -> numeric serialization -> comparator rule,
                                                              # from the frozen per-question predictions; byte-for-byte check
python frozen/assemble_portable.py /tmp/final.csv             # last step only, standard library, any Python >= 3.9
python -m pytest -q tests/test_final_submission_integrity.py tests/test_finalize.py
```
Final SHA256 `d7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28`. The earlier lineage (0.899/0.897 partial-B CSVs, the
evidence-completion candidate) is in `frozen/`; the raw provider responses behind them were kept off-repo. Regenerating them live is not expected to give the same file.

## 5. Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `error: --budget-usd is required` | spending always needs an explicit cap |
| `cannot run: missing …` | run `python -m wattbot ask --check` and the listed script |
| `visual venv not found / no NVIDIA GPU` | use `--visual off`, or `bash scripts/setup_visual.sh` on a GPU host |
| `OPENROUTER_API_KEY is not set` | export it or fill `.env.openrouter` |
| `Original PDF fingerprint differs` | downloaded PDFs differ from the frozen corpus; use the original corpus bundle |
| `sqlite3.OperationalError: unable to open database file` | FTS5 sidecar missing: `python scripts/build_indexes.py sidecar` |
| `refusing: this output directory was started with a different effective configuration` | use a fresh `--out` |
| a run stops with exit ≠ 0 | see `<out>/logs/<id>.txt`; the shared ledger blocks further calls if a reservation is uncertain — start a fresh `--out` for the remaining ids |
