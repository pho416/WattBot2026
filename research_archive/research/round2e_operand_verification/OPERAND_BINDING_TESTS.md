# Offline source-bound verification results

Full final suite: **448 passed,3 existing scorer deprecation warnings in16.65s**.
[frozen_tests.log](./frozen_tests.log). No paid inference or native search in this
round. Tests use synthetic completions where callback wiring is exercised.

Passing deterministic cases include:

- Two documents, both numeric operands and correct role order; value/citation/page
  provenance preserved.
- Wrong entity/model generation/size, wrong year/scenario, conflicting explicit
  aliases and rationale laundering rejected.
- Explicit cross-document embodied-versus-operational comparison accepted;
  a mixed lifecycle quantity masquerading as operational-only rejected.
- Selected column/header controls metric binding; another valid numerical column
  cannot substitute. Existing unit/header/Decimal checks remain active.
- Another quantity's unit cannot be borrowed for a non-cell operand; explicit
  negated identities/scenarios do not count as positive source bindings.
- Reversed simple noncommutative roles and ambiguous repeated numeric spans rejected.
- Linked selected-cell footnote exposes a mixed lifecycle boundary; missing or
  ambiguous definitions remain unresolved.
- Earlier unrelated table caption does not override a prose measurement.
- Actual production callback applies the guard; unresolved attempts cannot become
  completed native-fallback answers. Default-OFF and strict isolated-policy gate.
- Categorical proof is explicitly not certified by numeric verification.

## Permitted exposed source/proof experiments

[OFFLINE_REGRESSION_RESULTS.csv](./OFFLINE_REGRESSION_RESULTS.csv) records9 rows:

| Case | Baseline → candidate | Meaning |
|---|---|---|
| q243 |Accept → accept;6100000000 unchanged|Previously correct numerical proof preserved after fixing the observed caption false rejection|
| q133 |Accept → accept;H100 unchanged|Existing categorical/exact-rate proof preserved; numeric guard not applicable|
| q135/q213/q291 |Accept → accept;values/citations unchanged|No new categorical/Boolean semantic fix; old official citation/serialization issues not regraded as new gains|
| q338 |Accept → accept;TokenPowerBench unchanged|Numeric guard not applicable; historical benchmark-name error remains|
| q222 saved wrong B cells, B context |Accept → reject|Valid131/30 geometry no longer suffices; incompatible identity/unresolved scope exposed|
| q222 analytical wrong native rows, fixed A context |Accept → reject|No actual new model output; source identity/column issues reject the convenient numbers|
| q222 analytical correct Gao rows, fixed A context |Reject → reject|Old parser cannot bind50.5a; complete correct proof not demonstrated|

Only previously exposed permitted IDs were used, checked against locked64/frozen49
before examining inputs. Analytical rows are not predictions, independent
validation or accuracy measurements. Initial candidate history remains UNKNOWN;
this round adds no retrieval replay.

## False rejection and over-abstention

The initial q243 caption false rejection is fixed and retained as a generic test.
No rejection remains among the six saved accepted non-q222 proofs reviewed here.
This tiny, exposed set cannot establish zero false-rejection rate.

Footnote/citation-labeled row identities and flat tables remain conservative
unsupported cases; q222 cannot yield a valid candidate proof yet. New strict
failure behavior produces an explicit unresolved evidence error, not a fabricated
abstention answer. Its impact on completion rate and real abstention is unmeasured.
**Acceptance HOLD.**
