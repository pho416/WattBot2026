# Step 1 — Offline test results

Interpreter used for every pytest run:

```text
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python
```

## Side-effect audit

The new planner and its tests contain no outbound HTTP, model-loading/download, subprocess, or protected-path code. A scan of the existing `tests/` tree found only `urllib.request.build_opener` references in `tests/test_llm_io.py` and `tests/test_submission.py`; both are monkeypatched test transports. The optional PaperQA tests are import-skipped when their packages are absent. The suite uses synthetic fixtures, monkeypatched transports, and `tmp_path`; no paid/provider requests or model/dataset downloads occurred during pytest. A separate source-checkout incident is disclosed in the [upstream manifest](./UPSTREAM_SOURCE_MANIFEST.md).

## Commands and results

| Purpose | Exact command | Result |
|---|---|---|
| New planner adapter/contract/canonical integration | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest tests/test_question_requirements.py -q -p no:cacheprovider` | **33 passed** |
| Planner + existing question-plan, retrieval, source-proof, numerical/table regressions | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest tests/test_question_requirements.py tests/test_core.py tests/test_retrieval.py tests/test_scientific.py tests/test_scientific_policy.py tests/test_source_selection.py tests/test_operand_verification.py tests/test_table_geometry.py tests/test_table_structure_gate.py tests/test_evidence_selection.py -q -p no:cacheprovider` | **181 passed**, 3 existing pandas scorer warnings |
| Full safe collection | `set -o pipefail; /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest --collect-only -q -p no:cacheprovider | tail -1` | **600 tests collected**, no collection errors |
| Complete safe offline suite | `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -q -rs -p no:cacheprovider` | **594 passed, 6 skipped, 0 failed**, 3 warnings, 26.21 seconds |

All six skips are optional integrations: two `tests/test_paperqa_agent.py` cases skip because `litellm` is absent; four `tests/test_paperqa_sources.py` cases skip because `paperqa` is absent. Neither package is required by the canonical WattBot offline path. No skip was added or modified for this work.

## Baseline comparison

The user-validated baseline was **567 collected / 561 passed / 6 skipped / 0 failed**. Step 1 adds 33 collected cases; the final suite is **600 collected / 594 passed / 6 skipped / 0 failed**. Existing warnings are pandas deprecation warnings in `Score.py` scorer tests; no planner warning/failure remains.

The 33 new cases use synthetic structured model responses as contract fixtures. They verify relation direction and dependencies, role changes under counterfactual questions, units and scope fields, table row/column/value roles, ambiguity, invalid-schema rejection, fail-closed fallback, and canonical OFF/ON invocation ordering. They do not measure a real semantic model’s interpretation accuracy.
