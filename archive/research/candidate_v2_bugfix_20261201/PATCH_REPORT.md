# Candidate v2 hardening report

The four authorized experimental files were patched. No API calls, live network traffic, or local inference were used. Committed expenditure remains **$0.647068157**, including q057 once.

## Changes by file

- `experiments/model_probe_v1/consensus_policy.py:41–58,76–112,212–253`: shared finite, nonnegative numeric tolerance validation at public entry points; embedded and explicit grounding resolution with explicit precedence; blank status and malformed `kept` containers fail closed; nested wrappers and deduplicated citation IDs are supported. Existing numeric, complete-link, and vote fallback behavior remains.
- `experiments/model_probe_v1/layer2_runner.py:6–31`: builds the request before invoking transport outside exception handlers, allowing transport, timeout and budget exceptions to propagate. Narrow deterministic proposal/lock errors return the original. An explicit non-citation value-invariance check fails closed.
- `experiments/m1_scope_and_citation_v1/scope_prompt_v2.py:10–21`: a present sentinel prevents duplicate append while returning a deep copy. One or two applications to the frozen baseline both have system SHA-256 `78dc922cbc51563eb921211202ba3b54fcbe5ec7ebcd27c853d45957ac5b25f9`.
- `experiments/model_probe_v1/harness.py:20–23,74–139`: updates the reconciled prior to $0.647068157. A shared authoritative budget ledger and sibling `flock` serialize runs, including different per-run ledger paths. Pending reservations persist and block subsequent runs until reconciled; settled cost is committed under the lock. A test-only prior override requires an explicit budget-ledger path. The global default must itself be reconciled if other independent runners spend money later; this patch cannot automatically account for unrelated ledgers.
- New tests: `experiments/model_probe_v1/tests/test_hardening.py`. They use saved exposed cases, mocked transport, temporary ledgers, disabled socket access, and no provider requests.

## Offline verification

- Historical 59-question replay at tolerance 0.002: **0 wins / 59 ties / 0 losses** against saved baseline selections.
- Saved q171 verifier response and reconstructed packet were replayed offline: `glc2025` removed, `agl2025` retained; `answer_value`, `answer`, and `explanation` raw JSON literals were byte-identical.
- Transport timeout, connection and budget exceptions propagate; malformed proposal and answer-invariance errors fail closed.
- Two-process and thread contention tests used one temporary shared ledger; the first call settled, the second hit the cap without invoking transport. A persisted pending reservation blocked the next run.
- During the final test run, mtimes of all existing prior research directories remained unchanged; selected historical execution-ledger and manifest SHA-256 hashes also matched their pre-test values. This check does not claim a complete hash audit of every prior file. `git status` shows the authorized experimental paths as untracked in this workspace; no tracked production changes were introduced by this work.

## Exact test command and output

```sh
PYTHONDONTWRITEBYTECODE=1 ../conda_envs/wattbot2026/bin/python -m pytest -q -p no:cacheprovider experiments/model_probe_v1/test_consensus_policy.py experiments/model_probe_v1/test_layer2_runner.py experiments/model_probe_v1/tests/test_hardening.py
```

```text
........................                                                 [100%]
24 passed in 4.50s
```
