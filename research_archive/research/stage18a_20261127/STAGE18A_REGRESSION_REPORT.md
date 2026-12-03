# Stage 18A — Regression Report

Method: `repro/stage18a/replay_historical.py` re-parses each historical raw M1 `raw_content` with `deterministic_v2=True`, *before* (normalizer = identity) vs *after*, scores `answer_value` with official `data/raw/Score.py::row_bits` against `train_QA.csv`. Offline; no checkpoint modified. Raw output: `replay_summary.json`.

| Checkpoint | Records | answer_value changed | val improved | val regressed |
|---|---|---|---|---|
| stage15 dev M1 | 24 | 0 | 0 | 0 |
| stage15 independent_validation M1 | 15 | 0 | 0 | 0 |
| stage15 multimodal_compat M1 | 6 | 0 | 0 | 0 |
| stage16 arm_A M1 (77q) | 77 | 0 | 0 | 0 |
| stage16 arm_D M1 (77q) | 77 | 0 | 0 | 0 |
| stage17 gate1 contract-v2 | 24 | 0 | 0 | 0 |
| stage17 gate2 visual | 10 | 0 | 0 | 0 |
| stage17 gate3 60q | 60 | **2 (q171, q515)** | 2 | 0 |

Changed rows: q171 `100,000`→`100000` (gold `100000`), q515 `15,14.6`→`(15,14.6)` (gold `(15,14.6)`); both `val_ok` False→True.

Unit/contract tests: `tests/test_stage18a_serializer_lineage.py` 36 pass (28 serializer cases + idempotence, non-v2 untouched, official-scorer q171/q515, 5 lineage/checkpoint tests); existing `test_stage15_reasoning`, `test_stage17_unified`, `test_stage16_fusion_packer` pass (60 total across the four files).

Lineage no-behavior-change check (offline dry-run, q171/q515): `receipt.input_sha256` equals the historical Gate 3 value for both.

Limitation: historical replay covers only questions present in the checkpoints; ambiguous `15,100`-style answers with no multi-value cue would be read as thousands (no such case occurred in 293 replayed records).
