# Regression results and gate status

Final frozen-source command: credentials cleared, HF/Transformers offline,
`python -m pytest -q`. **425 passed,3 warnings in16.06s**.
[frozen_source_tests.log](./frozen_source_tests.log) preserves the output. Warnings
are existing Pandas join deprecations from unchanged Score.py; not fixed here.
Earlier focused suite passed142 tests; full earlier iterations passed422/424
before the final added safety/multi-role cases. Do not confuse these with new
answer correctness or scorer improvements.

## Passing software checks

- Default-OFF and strict Boolean/controlled-policy gate; disabled paths unchanged.
- Valid proof queries and exact-rate overrides preserved; no third proof/planner.
- Generic question-derived queries, two-entity/multi-role bounds, ID invariance.
- Late native parent enters reused lexical packer with C OFF in fixtures and q222.
- Six-packet/32768-byte checks, whole-request caps, duplicate ID/text suppression,
  oversized evidence skip without source-text truncation.
- Original node/doc/page/hash/text provenance checks; multi-document fixture
  retains both source identities; incorrect source references fail closed.
- Native failure/retention timeout no-change fallback; no unbounded search loop.
- Actual scientific callback consumes recovered evidence before its second
  **synthetic** proof; existing evaluator/Decimal/citation serializer succeeds.
- Entire existing offline test suite remains passing, including scientific,
  citation, table, selector, budget and serialization tests.

## Observed exposed-case non-regression

[OFFLINE_VARIANT_COMPARISON.csv](./OFFLINE_VARIANT_COMPARISON.csv) has21 comparisons.
A versus B: **6/7 exact evidence-structure unchanged**, only q222 changed.
q243/q133 retain their previously correct evidence and valid query plans.
q338/q135/q213/q291 accepted-proof trajectories perform no recovery and stay
unchanged. q338's historical wrong answer and q135's official citation mismatch
are **not repaired** by this intervention.

## Mandatory gate matrix

| Gate | Result |
|---|---|
| Generic implemented mechanism / callback / default OFF |PASS|
| q222 source found and complete operands retained under added budget |PASS without C|
| q243/q133 required evidence retained; other exposed trajectories unchanged |PASS offline|
| Packet/byte/request/source integrity |PASS|
| Globally scope-clean final context / no wrong-model evidence ahead of target |**HOLD**: old wrong-model packets11/12 still precede Gao45|
| No unnecessary search for every source-sufficient but malformed proof |**UNPROVEN** beyond accepted-proof skip|
| No off-scope tail additions |**FAIL**: A retains2 unrelated paragraph tails; A+C retains4|
| Real answer correctness / citation F1 / WattBot Score gain |NOT MEASURED|

No test execution failed on the final source. Passing tests deliberately do not
hide observed scope limitations: no model/semantic critic was added to force these
gates green. **Overall HOLD; no paid pilot execution or approval request now.**

## Preservation

Original submission checksum, all317 checkpoints,130 pinned data/PDF/index/scorer
hashes and actual production policy verified unchanged. Canonical research and
submission ledger byte hashes match task-start receipts; historical uncertain,
incomplete and rate-limited entries/reserves retained. No index rebuild, paid call,
model switch, protected-label use, Git reset/clean/commit/push or Kaggle access.
