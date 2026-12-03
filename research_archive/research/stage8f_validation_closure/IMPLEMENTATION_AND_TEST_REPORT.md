# Implementation and test report

## Jina recovery

The regression was an incorrect cache override, not deleted pinned model code. The evaluation runner set `HF_MODULES_CACHE` to an empty per-run temporary directory, hiding authenticated dynamic modules used by the earlier successful pilot. The pinned source and weight assets remained available in the prior run cache. The runner now adopts that cache only after validating the exact Jina model revision, dynamic-code commit, resolved asset manifest and source hashes, then enables `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, and `HF_DATASETS_OFFLINE=1`.

Verified model: `jinaai/jina-embeddings-v3` revision `ab036b023d30b4d1138c4c3bfa9f0c445ab455d6`; dynamic code `jinaai/xlm-roberta-flash-implementation` commit `bd55a5ec8e6c0fb1d6c26efb4b6a4a74ce8a88d3`. The local attestation resolves 22 assets and checks all 10 loaded inference modules against matching SHA-256 values. Config hidden size, embedding probe and KVault index dimension are 1024. Model initialization and real embedding succeeded offline.

The first corrected run then found an experiment-runner import error (`fts5_or_query` not imported); this local defect was fixed. A focused comparison correction made selector marginal scoring account for baseline groups, retained overlapping continuation pairs atomically, removed duplicate spans in flattening, and corrected F_O composition. No production profile or canonical retrieval/index code was changed.

## Validation commands and exit codes

Environment: `.step5-local-env/Scripts/python.exe` (Python 3.11.16).

- `.step5-local-env/Scripts/python.exe -m py_compile outputs/research/stage8f_validation_closure/run_evidence_evaluation.py outputs/research/stage8f_validation_closure/record_blocked_evaluation.py wattbot/structure_aware.py tests/test_stage8f_structure_aware.py` - exit 0.
- `.step5-local-env/Scripts/python.exe -m pytest -q tests/test_stage8f_structure_aware.py` - 9 passed, 0 failed, exit 0.
- `.step5-local-env/Scripts/python.exe outputs/research/stage8f_validation_closure/run_evidence_evaluation.py` - exit 0; genuine local retrieval and 150 context configurations completed in 77.304 seconds.
- Focused post-run CSV/audit integrity readback - exit 0; 150 rows, ten frozen IDs, correct split/cohort hashes, 0 provider calls, 0 answer generations, 0 proof calls, no labels/predictions read.
- `git diff --exit-code -- configs/inference/candidate.json` - exit 0.

The run used dense retrieval, FTS5 BM25, authenticated source completion, Stage 8F group selection and actual context/prompt assembly. It did not call native generation, score answers, access labels, download assets, or rebuild the canonical index. Exact native-model tokenizer was unavailable, so token counts are UNKNOWN; request bytes are preserved instead.

## Files changed for closure

- `outputs/research/stage8f_validation_closure/run_evidence_evaluation.py` - authenticated cache resolution and real offline retrieval/evaluation, plus corrected atomic-group handling.
- `outputs/research/stage8f_validation_closure/record_blocked_evaluation.py` - obsolete failure snapshot now writes separate `*_BLOCKED_INITIAL*` files and cannot overwrite the successful evaluation receipt or CSV.
- `wattbot/structure_aware.py` - marginal selection accounts for initial baseline evidence and can select an overlapping continuation group when it adds a member.
- `tests/test_stage8f_structure_aware.py` - regression coverage for the overlapping baseline/continuation case.
- Closure reports and evaluation artifacts in this directory.

No candidate config, canonical index, frozen predictions, PDFs, or historical run receipts were changed. Existing worktree changes outside this closure were left untouched.
