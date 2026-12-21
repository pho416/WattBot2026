# Changelog

Notable changes to this repository. Research decisions and negative results are in `docs/research/DECISION_LOG.md`;
the repair-phase log is `docs/history/REPAIR_CHANGELOG.md`.

## 2026-12-21: source layout, one final version

- The final pipeline is in `src/wattbot/`, one package per stage (`corpus`, `retrieval`, `evidence`, `visual`,
  `generation`, `grounding`, `submission`, `pipeline`, `native`). Modules were renamed for what they do; the mapping is
  in `archive/RENAMES.md`.
- Everything else (research stages, experiments, research runs, unused modules, their tests) is in `archive/`.
  `pytest` collects only `tests/`; CI also runs `archive/tests` in a separate, non-blocking job.
- One configuration, `configs/pipeline.json`, with one profile, `final` (submitted as `candidate_v2`). The
  `frozen_cp` code path is removed; the 2026-12-01 registry and the earlier candidates are documented in
  `archive/candidates/`. Fingerprint `7c9078d4` became `fcd6d7be` because it covers the profile name; the resolved
  configuration is unchanged (tested).
- CLI: `ask`, `pipeline`, `submit`, `recover`, `visual`, `finalize`, `verify`, `download`, `parse`, `index`. The old
  CLI is `archive/wattbot_research/cli.py`.
- New `wattbot finalize`: rebuilds `submission_final.csv` byte for byte from the frozen per-question predictions.
- Fixes: `grounding/primary_attribution.py`, which the batch-1 cleanup archived by mistake, is back (the recovery passes
  load it by path). The oversize-context trim, which was loaded from a side branch with `git show` at run time, is
  now in `native/bd_c2_builder.py`.
- The Linux lock file is `requirements-linux.lock.txt` at the root.
- Tag `pre-restructure` marks the last commit before these changes.

## 2026-12-21: layout cleanup (batch 1)

- Moved five superseded docs and the Stage 8B README to `docs/history/`; `download_corpus.py` to `scripts/`.
- Moved eight `wattbot` modules that nothing imports to `research_archive/wattbot_unused/`. `experiments/` stays: nine
  production tests take fixtures from it and check parity against its historical implementations.
- Gathered the 2026-11-18 checkpoint manifests from the root of `repro/` into `repro/checkpoint_20261118/`; added
  `repro/README.md`.
- Version 1.0.0; `ruff` (errors only) in a `dev` extra and in CI; fixed the three undefined names it found.

## 2026-12-21: README refresh

- New README: results first (private leaderboard 0.932, top 10; public 0.904), example answers, pipeline diagram,
  quick start and demo screenshots. Detailed instructions moved to `docs/USAGE.md`.
- `archive/` removed from the tree and `*.tar.zst` ignored.

## 2026-12-21: history rewrite

- Removed `archive/research_outputs_light.tar.zst` (57 MB) from all history; the repository shrinks from 62 MB to
  about 6 MB. Tags keep their names but point to rewritten commits (old and new SHAs: `docs/RESTORE.md`).

## 2026-12-21: repository cleanup (PR #1)

- Added an MIT `LICENSE`; `THIRD_PARTY_NOTICES.md` now labels each third-party notice (the unlabelled MIT block was
  BensonAnalyst/wattbot-2026's license) and adds EviRAG, KohakuRAG and the competition scorer `Score.py`.
- Added `demo/`: a static explorer of the 317 submitted answers, built from `frozen/` with no assets or API key.
- Tests: removed three tests that imported code that no longer exists; tests that need data/, indexes/ or outputs/
  assets are skipped unless `pytest --assets` is given. Added a GitHub Actions workflow running the clean-clone suite.
- Dependencies: `pyproject.toml` is the single source (new `live` extra, `python-dotenv` declared); old root
  requirement files moved to `repro/legacy/`.
- Layout: phase notes moved from the root to `docs/history/`; files under `outputs/` that were tracked despite
  `.gitignore` moved to `research_archive/`; `.gitignore` deduplicated; added `CITATION.cff` and `.mailmap`.
- Assets: the production corpus/index bundle stays private (it holds the papers' full text); `docs/asset_sha256.txt`
  lets a rebuild be checked against it.

## 0.904: final submission (2026-12-03)

Tags `wattbot2026-final-0.904` (archival, unchanged) and `wattbot2026-final-0.904-usability` (documentation and the
`wattbot ask` CLI). Final Kaggle score 0.904: the `candidate_v2` pipeline plus EviRAG-derived selective regeneration,
two visual-recovery answers and a comparator-stripping serialization rule
(`frozen/submission_final_20261203/PROVENANCE.md`). Earlier public scores: 0.897 and 0.899 (EviRAG-derived partial
regeneration), 0.843 (early baseline).

## 0.1: baseline (2026-11-13)

Phase 1 and Phase 2 baseline: PDF parsing, BM25 and dense retrieval, first submission (`docs/history/PHASE1.md`).
