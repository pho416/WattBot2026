# Step 02 — Offline Test Results

## Environment and commands

Interpreter used for every test command:

`/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python` (Python 3.11.18, pytest 9.2.0)

Commands:

```text
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest --collect-only -p no:cacheprovider
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest tests/test_evidence_chains.py tests/test_question_requirements.py tests/test_core.py tests/test_retrieval.py tests/test_scientific.py tests/test_scientific_policy.py tests/test_source_selection.py tests/test_operand_verification.py tests/test_table_geometry.py tests/test_table_structure_gate.py tests/test_evidence_selection.py -q -p no:cacheprovider
/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -m pytest -p no:cacheprovider -rs
```

## Results

| Run | Collected | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Starting Step 1 baseline | 600 | 594 | 0 | 6 |
| Focused Step 2 + Step 1 + retrieval/proof/table/operand regressions | 209 | 209 | 0 | 0 |
| Complete safe offline suite after Step 2 | 628 | 622 | 0 | 6 |

The complete suite adds 28 Step 2 tests over the reported 600-test Step 1 baseline. All original Step 1 tests remain present; `tests/test_question_requirements.py` collected 33 tests in the focused run. No existing tests were removed, skipped, or weakened. Three existing pandas deprecation warnings came from `Score.py:501` using `DataFrame.join(lsuffix=..., rsuffix=...)`; there were no test failures.

The six skips are optional PaperQA integration tests:

- Two in `tests/test_paperqa_agent.py`: `litellm` is not installed.
- Four in `tests/test_paperqa_sources.py`: `paperqa` is not installed.

These tests intentionally use `pytest.importorskip`; they are not required by the canonical Kohaku offline path. No packages were installed for this step.

## Side-effect audit

Before pytest, the test suite was searched for provider/API transports, HTTP clients, subprocess/network calls, model/dataset downloads, filesystem deletion, and writes to project artifacts. Transport tests use injected callbacks or monkeypatch `urllib.request.build_opener`; PaperQA tests use synthetic responses and optional imports. File-writing tests use `tmp_path`/temporary fixtures. The pinned-PDF and q222/q133 saved-proof regressions are read-only. No paid call, model/data download, protected-label access, reindex, or project corpus/index/checkpoint/ledger write was performed.

The saved-source demonstration loaded the existing corpus/index manifests read-only to validate document SHA-256 values. It created only the Step 2 receipts in this directory. KohakuRAG source and the original index were not modified.

## Coverage exercised

The 26 Step 2 cases cover:

- Explicit directed two-document model/benchmark/measurement chains and bridge identity.
- Wrong model, wrong benchmark, wrong study, same value under another model/source, missing benchmark bridge, reversed active relation, and passive relation direction.
- Alias/ambiguous model identity stays `UNASSESSED` and routes to semantic interpretation before recovery.
- Positive/negative source assertions and preservation of contradictory alternatives.
- Paraphrase candidates, exact-anchor fixture-assessor acceptance, forged quote/direction rejection, timeout, missing model, missing contract, and technical-failure routing.
- Assessor-request and diagnostic serialization failures invalidate assessment and route to `TECHNICAL_FAILURE`.
- Exact table row, identity column, measurement header, value cell, unit, and original offsets; wrong/missing/unfaithful headers and incompatible units.
- Cross-document operands, unit binding, reordered passages, hierarchy metadata availability, distinct node IDs with identical text, source hash/page mismatch, and context/serialization saturation.
- Canonical feature isolation: profiles remain OFF; OFF/ON source-bound requests and verifier outputs match; missing requirements under ON remain diagnostic-only.

The full suite retains the existing q222 table/geometry proof tests, q133 saved proof/citation tests, source-bound proof verification, retrieval hierarchy and context reconstruction tests, numerical operand guards, and citation/source selection tests.

## Error and semantic-runtime accounting

No collection errors or test failures remain. The current Step 1 semantic model runtime is still pending. The injected semantic assessor tests validate only request/response schema, direction, exact source IDs/quotes/offsets, and failure handling; they do not demonstrate model reasoning. The live production path has no configured semantic assessor and sends no extra request.
