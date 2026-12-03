# WattBot2026 — final project archive

**Final Kaggle score: 0.904** (confirmed). Development is closed; this repository is preserved for coursework, presentation,
demonstration and future research. Release tag: `wattbot2026-final-0.904`.

Final submission: `frozen/submission_final_20261203/submission_final.csv`, SHA256
`d7673bcdd9ffc4474a2c924678097ae1a99fcc73ae6b0847e299fc322ec66e28` (317 rows, `test_Q.csv` order). Do not regenerate it.

## 1. Task
WattBot 2026 (Kaggle): answer questions about the energy / water / carbon footprint of AI from a fixed corpus of 122 scientific
papers and reports. Each row needs `answer_value`, `answer_unit`, `ref_id` (supporting documents) and an explanation; scoring
(`Score.py`) combines value correctness, citation F1 and abstention handling.

## 2. Final production architecture (used in the 0.904 submission)
Profile `candidate_v2`, effective-config fingerprint `7c9078d4` (`configs/authoritative_pipeline.json`,
`repro/cp_runtime/pipeline_config.py`, `docs/research/AUTHORITATIVE_PIPELINE.md`):

planner (P0) → guarded query repair → B5 retrieval (depth-192 BM25 + BM25L fusion over KohakuRAG nodes, RRF) → Packer V2 with query
top-1 protection → BD_C2 evidence recovery → source-local query recovery → conditional RAFR / A1-E0 visual evidence → R-v2 table +
child recovery → placement → pinned M1 request (DeepSeek V4.1 Flash) with Scope v2 prompt → parse + citation grounding → tolerance-E5
answer selection → deterministic contrastive verifier → Layer 2 answer-locked citation → export / numeric serialization.

Post-production stages that produced the final CSV (`frozen/submission_final_20261203/PROVENANCE.md`, `CHANGES.json`, `assemble.py`):
1. EviRAG-derived strategy-diverse E5 regeneration and role-based retrieval (selective regeneration) → 0.897 / 0.899 partial-B submissions
   (`frozen/submission_lineage/`).
2. Two question-specific visual-recovery answers (q379, q412) → `frozen/submission_evidence_completion_20261203/`.
3. One gold-independent serialization rule (strip `>`/`<` comparators when the unit is a measurement) on q077 and q495 → final CSV.

Everything else listed in `docs/research/DECISION_LOG.md` as REJECTED / HOLD / opt-in (slot verifier, answerability verifier,
Scope v2.1/v3, claim graph, alternative generators, …) is **research-only** and not part of the submission.

**Reproducibility caveat.** The model calls went to a third-party provider (OpenRouter, `wafer/us` pinned). Live re-runs are stochastic and
provider behaviour may change; the submission is reproduced from the frozen CSVs, not from live calls. `assemble.py` re-derives the final
CSV from the frozen evidence-completion CSV with zero paid calls.

## 3. Credit
KohakuRAG (retrieval substrate, WattBot 2025), EviRAG (E5/graph/roles ideas), PaperQA2, IRCoT, HippoRAG, SuRE and others are upstream
research; see `docs/UPSTREAM.md` for URLs, SHAs, licenses. No original contribution is claimed for those mechanisms. The original work
here is the integration, evaluation harness, and the experiments catalogued in `docs/RESEARCH_INDEX.md`.

## 4. Repository layout
| Path | Content |
|---|---|
| `wattbot/` | core library (parsing, indexing, retrieval, grounding, serialization, scoring glue, CP/E5/verifier modules) |
| `repro/cp_runtime/` | production runner (`run_profile`, `submission`, `pipeline_config`, `profiles`, regen modules) |
| `repro/stage*/` | stage implementations used by production (stage13 builder, stage14 RAFR/GAVE visual, stage16 packer, stage17 pipeline, stage18a lineage) and research stages |
| `repro/post_oracle`, `repro/m1_scn`, `experiments/`, … | research-only experiment code |
| `configs/` | frozen production configurations |
| `tests/` | pytest suite (offline) |
| `frozen/` | final submission, lineage CSVs, corpus manifest (`corpus/metadata.csv`) |
| `archive/` | `research_outputs_light.tar.zst` (all small receipts/reports/ledgers under the former `outputs/`, 28,659 files) |
| `research_archive/` | Markdown reports and Python scripts of every research run (same relative layout as the former `outputs/`) |
| `docs/` | architecture, research index, decision log, upstream, restore guide |

## 5. Environment
Python ≥ 3.11. `pip install -e '.[test,onnx]'` (see `pyproject.toml`, `requirements*.txt`). Heavy optional visual stack
(`repro/cp_runtime/VISUAL_RUNTIME.md`, `.venv-vlm` / `.venv-paddle` recipes in `repro/migration/`). Set `WATTBOT_ASSET_ROOT`
and `WATTBOT_EXTERNAL` to the locations of restored assets (defaults: repo root, `~/wattbot_external`). API key only via the
`OPENROUTER_API_KEY` environment variable — never committed.

## 6. Corpus, preprocessing, index
`python download_corpus.py` fetches the 122 documents listed in `frozen/corpus/metadata.csv` (copy to `data/raw/`); competition
question files (`train_QA.csv`, `test_Q.csv`) come from Kaggle. Then `python -m wattbot parse`, `python -m wattbot index …` and the
KohakuRAG native index build (checked against the hashes in `docs/ASSET_MANIFEST.md`; upstream commit `f3d27c8d`). Index and models are
rebuildable and are not stored in Git.

## 7. Inference / demo
```
python -m repro.cp_runtime.run_profile --help          # candidate_v2 runner (needs API key + restored index)
python -m repro.cp_runtime.submission --help           # sharded 317-question run
python -m wattbot --help
```
Offline demo (no API, no index): `python frozen/assemble_portable.py /tmp/out.csv` (re-derives the final CSV from the frozen base, checks SHA256), or
`pytest tests/test_final_submission_integrity.py`.

## 8. Final submission verification
`python tools/verify_final_submission.py` (checks SHA256, 317 rows, columns, no duplicate ids, diff vs the evidence-completion base is exactly q077, q495).

## 9. Key experimental comparisons / negative results
See `docs/RESEARCH_INDEX.md` and `docs/research/DECISION_LOG.md`. Headlines: candidate_v2 pipeline ≈0.94 on a 60-question exposed cohort;
alternative generators (DeepSeek V4 Pro, gpt-oss-120b, Claude Haiku 5.5, GLM, Qwen) did not beat the production generator; answerability
verifier, slot verifier, Scope v2.1/v3, representative selection, claim-graph and measurement-binding variants were rejected or held;
visual features changed few answers; BM25 vs BM25L vs dense vs RRF differences were small.

## 10. Limitations
Exposed-cohort estimates are small and partly design-contaminated; one protected-cohort incident is recorded in the decision log;
provider nondeterminism; heavy raw API evidence (≈ GBs) is not in Git (see `docs/RESTORE.md`).
