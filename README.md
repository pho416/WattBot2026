# WattBot2026 — scientific QA over 122 AI-sustainability papers

Final Kaggle score **0.904** (confirmed). Development is closed; the repository is kept for coursework, demos and research.
Tags: `wattbot2026-final-0.904` (archival, unchanged) and `wattbot2026-final-0.904-usability` (this documentation/CLI).

**Two different things you can do** — do not confuse them:

| | What it is | Needs | Costs |
|---|---|---|---|
| **A. Live inference** (`python -m wattbot ask …`) | runs the frozen `candidate_v2` pipeline on any question | assets (corpus, indexes, Jina model), OpenRouter key; GPU only for the optional multimodal mode | paid API calls |
| **B. Offline reproduction of the 0.904 CSV** | re-derives the submitted file from frozen artifacts | nothing but Python | free |

The submitted 0.904 file is **not** the output of one live run: it combines the `candidate_v2` run with selective post-production
interventions (EviRAG-derived regeneration, two visual-recovery answers, a serialization rule) and provider responses that cannot be
re-obtained exactly. Live runs are stochastic. See `frozen/submission_final_20261203/PROVENANCE.md`.

## 1. Task
WattBot 2026 (Kaggle): answer questions about the energy, water and carbon footprint of AI using a fixed corpus of 122 papers/reports.
Each answer has `answer_value`, `answer_unit`, supporting `ref_id`s and an explanation; scoring (`Score.py`) combines value
correctness, citation F1 and abstention handling.

## 2. Architecture (what the live pipeline runs)
Profile `candidate_v2`, config fingerprint `7c9078d4` (`configs/authoritative_pipeline.json`):
planner → guarded query repair → B5 retrieval (BM25 + BM25L + Jina-dense over KohakuRAG nodes, RRF, depth 192) → Packer V2 →
evidence recovery (BD_C2, source-local, table/child recovery) → *conditional RAFR visual evidence (optional, GPU)* → pinned M1 prompt
(DeepSeek V4.1 Flash via OpenRouter, Scope v2) → citation grounding → tolerance-E5 selection → deterministic verifier → Layer-2
citation lock → serialization. Details: `docs/research/AUTHORITATIVE_PIPELINE.md`. Borrowed mechanisms (KohakuRAG, EviRAG, …) are
credited in `docs/UPSTREAM.md`; no original contribution is claimed for them.

## 3. Quick start
```bash
git clone https://github.com/pho416/WattBot2026.git && cd WattBot2026
# B. offline, free, no assets needed (any Python >= 3.9):
python tools/verify_final_submission.py
python frozen/assemble_portable.py /tmp/final.csv        # prints sha256 ... MATCH
# browse all 317 answers in a static web page (no assets, no key):
python demo/build_data.py && python -m http.server -d demo 8000
# A. live inference (after section 4):
python -m wattbot ask --check
python -m wattbot ask --question "How much water does training GPT-3 consume?" --unit liters --budget-usd 0.05 --visual off --dry-run
python -m wattbot ask --question "How much water does training GPT-3 consume?" --unit liters --budget-usd 0.05 --visual off --yes-spend
```

## 4. Installation (live inference)
**Platform.** Linux x86_64, Python 3.11 (the pins in `repro/migration/requirements-core-linux.txt` were resolved for 3.11; 3.12+ untested).
**Status of this section:** the scripts below were written from the repository's own pinned files and commands but have **not been executed
on a clean machine**. `ask`'s input handling, budget guards and output formatting are unit-tested offline (`tests/test_ask_cli.py`);
the full retrieval/generation path was last run on the original server before it was cleaned up.

### 4.1 Mandatory
| Step | Command | Notes |
|---|---|---|
| Python env + pinned deps + KohakuRAG@`f3d27c8d` | `bash scripts/setup_env.sh` | creates `.venv`, installs CPU torch stack, clones KohakuRAG into `outputs/research/linux_migration_20261115/upstream/kohaku` |
| OpenRouter key | `cp .env.example .env.openrouter` and fill in, or `export OPENROUTER_API_KEY=...` | never committed (git-ignored) |
| Competition files | download `train_QA.csv` and `test_Q.csv` from Kaggle into `data/raw/` | not redistributed; only needed for `--id/--ids/--all` and scoring. The official scorer `Score.py` is already at the repo root, unchanged (see `THIRD_PARTY_NOTICES.md`) |
| Corpus, parsing, BM25 | `bash scripts/prepare_corpus.sh` | downloads 122 PDFs (~320 MB) from the public sources in `frozen/corpus/metadata.csv`, parses, builds `indexes/bm25` |
| Jina embeddings v3 | `bash scripts/prepare_models.sh` | ~1.4 GB, revision `ab036b02…` |
| Native KohakuRAG index | `python scripts/build_indexes.py native` | **slow, unverified** (embeds the whole corpus on CPU; wraps `wattbot.kohaku_live.prepare`) |
| FTS5 lexical sidecar | `python scripts/build_indexes.py sidecar` | **unverified**; wraps the Stage 8D builder; the production lexical retrieval reads it |
| Check | `python -m wattbot ask --check` | lists every missing asset with the fix |

**Important caveat on indexes.** The original native index was built from a specific corpus snapshot and is bound by hash
(`docs/ASSET_MANIFEST.md`: chunks `190cc354…`, parse manifest `34ef6121…`, index manifest `33b17c7e…`). Re-downloaded PDFs may differ
from the originals; if the hash gates fail, the rebuilt index is not the production index and results may differ. The original index
bundle is kept private by the author and not distributed, because it contains the extracted full text of the corpus papers.
Check a rebuild against production with `sha256sum -c docs/asset_sha256.txt`. Treat the index rebuild as the least-verified step.

**Dependencies.** `pyproject.toml` is the one place that declares what the package needs (extras: `test`, `onnx`, `live`).
The exact, hash-critical Linux pins are in `repro/migration/requirements-core-linux.txt`, which `scripts/setup_env.sh` installs.
The optional GPU visual mode has its own pins (`repro/cp_runtime/visual_manifest.json`, torch 2.7.1+cu118) in a separate venv.
Older requirement files are kept only as history in `repro/legacy/` and `repro/requirements-*.txt`.

### 4.2 Optional: multimodal (visual) mode
`bash scripts/setup_visual.sh` (delegates to `python -m repro.cp_runtime.visual_setup install/verify`): separate venv, Qwen3.5-9B (A1-E0 figure
extraction) and Qwen3-VL-Reranker-2B (RAFR), pins in `repro/cp_runtime/visual_manifest.json`. Without it use `--visual off`.

### 4.3 Hardware (estimates; not benchmarked on a clean machine)
| | Text-only | Multimodal |
|---|---|---|
| CPU / RAM | 4+ cores (builders force CPU, 4 threads); ≥ 16 GB RAM (estimate) | same |
| GPU | none | NVIDIA, driver supporting CUDA 11.8 wheels (historical: torch 2.7.1+cu118); VRAM ≥ 24 GB is an **estimate** from the ~19 GB of weights |
| Disk | ≈ 4 GB (PDFs 0.3, Jina 1.4, native.db ≈ 0.5, indexes, venv) | + ≈ 20–25 GB (weights + venv) |
| API | OpenRouter account | same |

## 5. Inference
`python -m wattbot ask` is a thin wrapper: it writes per-question input files and runs the existing
`python -m wattbot cp run --profile candidate_v2` once per question in one run directory with a shared spend ledger. It reimplements nothing.
Spending is refused unless you pass **both** `--budget-usd B` and `--yes-spend`; `--dry-run` shows exactly what would run with no API call.
Cost reference: the 59-question dev evaluation of an earlier `candidate_v2` configuration cost USD 0.165 (≈ 0.003 per question, 257 calls); per-question latency was not recorded.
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
`--all` reproduces the *procedure*, not the 0.904 file (see Section 7).

**Example output**
```
[adhoc-001] How much water does training GPT-3 consume?
  answer      : <value>
  unit        : <unit>
  reference   : <ref_id> - <document title>
  explanation : <one-to-two sentence justification citing the sources>
  mode        : candidate_v2, text-only (visual stage disabled)
```
(format only; placeholders, not output from a real run). Files written to `--out`: `answers.json`, `answers.csv` (official submission columns), `run/`
(ledger, checkpoint with raw samples, effective config), `logs/`.

## 6. Rebuilding indexes
See 4.1. Indexes, model caches, PNG caches and virtualenvs are never in Git.

## 7. Offline reproduction of the frozen 0.904 submission (free)
```bash
python tools/verify_final_submission.py                       # SHA256, 317 rows, ids, diff vs base == {q077, q495}
python frozen/assemble_portable.py /tmp/final.csv             # last step only, from the frozen evidence-completion CSV
python -m pytest -q tests/test_final_submission_integrity.py
```
Final SHA256 `d7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28`. The earlier lineage (0.899/0.897 partial-B CSVs, the
evidence-completion candidate) is in `frozen/`; the raw provider responses behind them are in the research archives
(`archive/research_outputs_light.tar.zst`; the larger raw set was kept off-repo). Regenerating them live is not expected to give the same file.

## 8. Troubleshooting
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

## 9. Results and research
Key comparisons and negative results: `docs/RESEARCH_INDEX.md`, `docs/research/DECISION_LOG.md`. Limitations: exposed-cohort estimates are small
and partly design-contaminated; provider nondeterminism; the index rebuild path is unverified; the 0.904 file includes manual-selective
post-production interventions.

## 10. Repository layout
| Path | Content |
|---|---|
| `wattbot/` | core library (parsing, indexing, retrieval, grounding, serialization, scoring glue, CP/E5/verifier modules) |
| `repro/cp_runtime/` | production runner (`run_profile`, `submission`, `pipeline_config`, `profiles`, regen modules) |
| `repro/stage*/` | stage implementations used by production (stage13 builder, stage14 RAFR/GAVE visual, stage16 packer, stage17 pipeline, stage18a lineage) and research stages |
| `repro/post_oracle`, `repro/m1_scn`, `experiments/`, … | research-only experiment code |
| `configs/` | frozen production configurations |
| `tests/` | pytest suite (offline). `python -m pytest` runs the clean-clone suite (CI); `--assets` adds tests that need local data/indexes/outputs. Linux/macOS (some modules use `fcntl`). See `tests/conftest.py` |
| `frozen/` | final submission, lineage CSVs, corpus manifest (`corpus/metadata.csv`) |
| `archive/` | `research_outputs_light.tar.zst` (all small receipts/reports/ledgers under the former `outputs/`, 28,659 files) |
| `research_archive/` | Markdown reports and Python scripts of every research run (same relative layout as the former `outputs/`) |
| `docs/` | architecture, research index, decision log, upstream, restore guide |


Restoring the archived project: `docs/RESTORE.md`. Upstreams and licenses: `docs/UPSTREAM.md`.

## License

The WattBot2026 code is released under the MIT License (`LICENSE`). `Score.py`, the competition data, the corpus papers,
model weights and third-party code keep their own terms; see `THIRD_PARTY_NOTICES.md`.
