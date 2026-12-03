# Step 05 execution and regression results

The sole authorized interpreter is /mmlab_students/storageStudents/nguyenvd/utrg-tribc/conda_envs/wattbot2026/bin/python.

## Executed commands

All commands ran from the required WattBot2026 Linux repository. Initial focused commands set PYTHONDONTWRITEBYTECODE=1, HF_HUB_OFFLINE=1 and TRANSFORMERS_OFFLINE=1 where shown in the tool history. The Step 05 harness sets those variables itself.

| Run | Actual command following the authorized interpreter | Exit | Observed result |
| --- | --- | --- | --- |
| Semantic discovery | -B -m pytest -p no:cacheprovider -q tests/test_step5_adversarial.py --tb=short, with outer timeout 35s | 1 | 23 passed, 14 failed in 0.45s |
| First semantic correction | -B -m pytest -p no:cacheprovider -q tests/test_step5_adversarial.py --tb=short --junitxml=outputs/research/semantic_evidence_program/step5/test_receipts/adversarial.xml, with outer timeout 35s | 0 | 37 passed in 0.35s |
| Scope discovery | -B -m pytest -p no:cacheprovider -q tests/test_step5_adversarial.py -k scope --tb=short, with outer timeout 20s | 1 | 2 failed, 3 passed, 36 deselected in 0.30s |
| Final focused source validation | -B outputs/research/semantic_evidence_program/step5/test_receipts/offline_runner.py -p no:cacheprovider -q tests/test_step5_adversarial.py --tb=short --junitxml=outputs/research/semantic_evidence_program/step5/test_receipts/adversarial.xml, with outer timeout 35s | 0 | 41 passed in 0.42s |
| Operational discovery | -B outputs/research/semantic_evidence_program/step5/test_receipts/offline_runner.py -p no:cacheprovider -q tests/test_step5_operations.py --tb=short, with outer timeout 35s | 124 | Empty output, no case result established |
| Bounded import diagnostic | -B -X importtime -c 'import wattbot.kohaku_production; print("IMPORT_COMPLETE")', with outer timeout 8s | 124 | Import did not complete |

The final focused source run contains zero failures, skips or warnings in its output. The operational run has no established collection count or assertion outcomes. The full safe regression, related Step 01–04 suites and canonical/four-mode validation remain unexecuted in Step 05. Historical 765 passed/six skipped is retained solely as a comparison point.

## Async harness assessment

The historical Step 04 runner monkeypatches selectors.DefaultSelector.select globally to cap waits at 0.1 seconds. This changes observable scheduler wakeup timing. It retains pytest assertions and has an external process timeout, but a finite polling interval can mask a lost wakeup. Its historical success alone cannot rule out asynchronous liveness defects.

The new [offline_runner.py](test_receipts/offline_runner.py) preserves selector methods, adds a test-only periodic event-loop timer and applies independent 15-second per-test signal deadlines. A genuinely unresolved future should still exceed the deadline. Network connect/sendto effects are blocked for IPv4/IPv6. The pytest entry is guarded for multiprocessing children. The new harness completed the 41 source tests.

Behavioral equivalence probes, assertion-failure probes and a deliberate asynchronous deadlock probe remain required. The timer policy is test instrumentation and changes wakeup timing. The operational suite stalled before producing test output, so per-test deadlines did not establish a result. Its outer 35-second process deadline returned 124. No claim of full infrastructure validation is made.

## Safety and preservation

Executed semantic tests consume synthetic text and typed fixtures. The operational test source was inspected before execution. It uses synthetic credentials, injected transports, temporary ledgers and WattBot help/argument-parser subprocesses. Its result is unverified because of the timeout. No paid provider request, model-backed run_qa, index rebuild, original PDF reprocessing or submission was invoked by this work.

Session-start source/protected manifests exist. Final hashes and worktree comparison remain pending under the NFS stop gate.
