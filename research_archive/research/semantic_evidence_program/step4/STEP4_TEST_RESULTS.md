# Step 04 current offline test results

## Final focused run on 2026-11-18

```bash
timeout 60s /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -B outputs/research/semantic_evidence_program/step4/test_receipts/offline_pytest_runner.py -p no:cacheprovider -q tests/test_semantic_proof_integration.py tests/test_semantic_proof_integration_hardening.py tests/test_evidence_chains.py tests/test_source_selection.py --junitxml=outputs/research/semantic_evidence_program/step4/test_receipts/current_focused.xml
```

Exit 0. **142 passed, zero failed, zero skipped, in 4.51 seconds.** The Step 04-specific files account for 106 cases, including 77 new defensive cases. The remaining focused cases exercise shared evidence-chain and source-selection logic.

Raw output is [current_focused.txt](test_receipts/current_focused.txt). Per-case results are [current_focused.xml](test_receipts/current_focused.xml).

## Final full safe regression

```bash
timeout 120s /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -B outputs/research/semantic_evidence_program/step4/test_receipts/offline_pytest_runner.py -p no:cacheprovider -rs --junitxml=outputs/research/semantic_evidence_program/step4/test_receipts/current_full.xml
```

Exit 0. **771 collected, 765 passed, six skipped, zero failed, three warnings, in 32.28 seconds.**

Two skips require optional litellm and four require optional paperqa. The three existing Pandas4Warning occurrences come from the official scorer synthetic contract test. Its labels are synthetic fixtures.

Raw output is [current_full.txt](test_receipts/current_full.txt). Per-case results are [current_full.xml](test_receipts/current_full.xml). The machine summary is [current_regression_summary.json](test_receipts/current_regression_summary.json).

## Safety and execution history

Selected tests/imports and the complete test effects were inspected before their respective runs. Provider-facing tests use injected transports and synthetic credentials. Canonical orchestration tests operate on temporary fixture roots with injected bots. Model-loading/network references were checked. The harness sets offline model environment variables and rejects real IPv4/IPv6 socket connections, including in spawned children. The final guard event count is zero. Real native/model/provider dispatch count is zero.

The reproducible harness is [offline_pytest_runner.py](test_receipts/offline_pytest_runner.py). It bounds selector waits to 0.1 seconds and guards its pytest entry under __main__. Temporary files use the sandbox temporary directory when configured, otherwise the Step 04 receipt directory. Pytest cacheprovider is disabled.

The ordinary expanded focused run reached 129 completed cases and then timed out at an existing asynchronous evidence-chain test, exit 124. Concurrent bounded source stat/read checks returned immediately. The same asynchronous cases complete with bounded selector waits. This matched the saved selector-wakeup issue from the previous session. The timeout record is [current_focused_selector_timeout.txt](test_receipts/current_focused_selector_timeout.txt).

Earlier failing runs were retained. Attempt one had 73 passes and two failures, including an introduced evaluator-closure recursion that was corrected. Attempt two had 86 passes and ten failures. They exposed the removed-source replay defect and modal relation support defect, and identified fixture/schema expectations requiring correction. Attempt three had 99 passes and one failure because its passive wording lay outside the reviewed frame. The final passive fixture uses the existing reviewed “was evaluated on” form. The exact requested model-version negative now specifies version 1 in the contract and version 2 in the source. Parser failure is asserted as the existing ModelResponseError type. Assertions for source, numeric, table, operand and fallback rejection remain active.

The full run before the diagnostic-trace repair had 763 passes and six skips in 36.21 seconds. The final counts above include the two added trace-equality cases. Source writes finished before the final focused and full runs.

## Four-mode receipt regeneration

```bash
timeout 30s /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python -B outputs/research/semantic_evidence_program/step4/test_receipts/generate_current_receipts.py
```

Exit 0. [current_receipt_generation.txt](test_receipts/current_receipt_generation.txt) records exact historical hash agreement, canonical evaluator captures, reproduced before/after trust defects and protected-file checks. These are injected offline software observations. Live accuracy remains unmeasured.

The repository-wide git diff --check returned exit 2 from preexisting tracked whitespace/CRLF changes. This session changed preexisting untracked production/test files and added one test file. The session diff receives its own added-line whitespace check in the final artifact validation.

## Preserved historical record from 2026-11-17

# Step 04 observed tests

Dedicated interpreter: `/mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python`.

## Final focused run

`python -m pytest -p no:cacheprovider -q tests/test_semantic_proof_integration.py --junitxml=outputs/research/semantic_evidence_program/step4/test_receipts/step4_focused.xml`

**29 passed in 1.55 s.** Raw output: [step4_focused.txt](test_receipts/step4_focused.txt); per-case XML: [step4_focused.xml](test_receipts/step4_focused.xml). No native/model/provider effect was invoked. The canonical `kohaku_live.pipeline`/`answer`, recovery adapter and proof completion were injected.

## Final full safe regression

`python /tmp/step4_pytest_runner.py -p no:cacheprovider -rs`

The temporary runner only bounds the Python selector wait to 0.1 s and guards `pytest.main` under `__main__`; it does not alter application code or network adapters. The ordinary run was interrupted after a worker callback stalled at the existing Step 2 async test. The first bounded runner incorrectly re-entered pytest in a multiprocessing transport child, giving one timeout; its entry guard was corrected and that test passed alone before the final run.

**694 collected: 688 passed, 6 skipped, 0 failed, 3 warnings in 33.42 s.** Raw final output: [full_safe_pytest_final.txt](test_receipts/full_safe_pytest_final.txt). The six skips are optional `litellm` (2) and `paperqa` (4) imports. The three warnings are existing pandas deprecation warnings from `tests/test_core.py::test_official_scorer_contracts`. The test uses a scorer contract fixture; no label optimization was done.

Before execution, collection and transport/search references in selected tests were checked. Provider-facing tests use synthetic credentials, injected transports and temporary paths. No actual provider request, native `run_qa`, model download, index rebuild, campaign, or submission was run. Machine-readable observed case and regression summary: [step4_observed_summary.json](test_receipts/step4_observed_summary.json).

The four-mode request capture was run separately with assertions and saved as [four_mode_observed.json](test_receipts/four_mode_observed.json). It contains exact system/user strings, full body hashes, packet maps, verifier outcomes and zero physical model calls. The result is an injected fixture, not a live accuracy measurement.
