# Local candidate promotion

## Decision basis

The frozen promotion gates passed on the fresh 20-question paired cohort: B completed with valid paired outputs; Official Score rose from 0.8000 to 0.8475; answer accuracy rose from 0.80 to 0.85; Citation F1 rose from 0.75 to 0.80; incorrect nonblank answers remained zero; and there were no A-correct/B-incorrect regressions. The scorer, retrieval, evidence, and citation provenance remained unchanged. Labels were read only after all predictions were frozen.

The improvement is limited: one paired recovery and 19 ties. It supports the pre-authorized local promotion but does not establish broad generalization or authorize external deployment.

## Promoted configuration

The local `configs/inference/candidate.json` now opts into only the frozen Stage 9 answer contract:

- `native_question_prompt_version`: `answer_contract_clarity_v1`
- `native_answer_contract_version`: `clarity_boolean_v1`
- Stage 9 manifest SHA-256: `28988d295d48b1adb2358ed819706ddde9bd84734359666c0f6d07c4304b07a5`

Candidate SHA-256 before promotion: `e4f9ad7396c309e2f86898259d85753b6bf5fa2333966669b4c43338274e0749`.  
Backup: `CANDIDATE_PRE_STAGE9_PROMOTION.json` (same SHA-256).  
Candidate SHA-256 after promotion: `2b3271a52aa9f9b8d5c9823bce4b6a010c65cd019d3ebf5624ae2826c0a51724`.

All pre-existing retrieval, feature, proof, and other candidate settings were preserved. The promoted profile is bound to the frozen manifest by validation in `wattbot/submission_run.py` and `wattbot/kohaku_production.py`; a focused test covers the manifest binding. No remote push, deployment, or Kaggle submission occurred.

## Verification and rollback

Focused test suite result: **90 passed, 1 deselected, exit code 0**. A no-provider candidate submission-path dry run passed after explicitly configuring the already authenticated local Jina module cache: `outputs/runs/stage9_candidate_promotion_smoke_20261122_v2/offline_validation.json` reports `passed: true`, `paid_calls: 0`, and `index_rebuilt: false`. The first unwrapped local smoke attempt hit a broken machine-local Hugging Face cache pointer; it was preserved in `outputs/runs/stage9_candidate_promotion_smoke_20261122/` and was resolved for the successful offline smoke by selecting the previously verified cache. No model downloads or index rebuilds occurred.

To restore the prior local candidate configuration from the immutable backup:

```powershell
Copy-Item -LiteralPath 'outputs/research/stage9_native_ab/stage9_native_ab_20261122T021512Z_4e7622ab/CANDIDATE_PRE_STAGE9_PROMOTION.json' -Destination 'configs/inference/candidate.json' -Force
```

Promotion source changes were limited to the Stage 9 candidate binding and propagation in `wattbot/submission_run.py`, `wattbot/kohaku_production.py`, and the corresponding focused test. The candidate configuration itself remains local and reviewable.
