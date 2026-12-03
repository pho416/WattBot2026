# Answered-question audit (2026-12-04). No candidate produced; 0.904 baseline frozen; nothing uploaded.

Exposed set: 75 questions whose M1 context and final prediction come from the same run (63 phase-2 cohort + 12 dev source-local);
historical value 68/75 (wrong: q011, q045, q103, q291, q432, q441 + blank q281). Gold used only in eval scripts.

## Priority 2: risk signals (risk.py, zero cost) — 74 answered, 6 wrong (base rate 0.08)
Combined signal count is no better than the base rate at any threshold. Only sample disagreement (2/6 caught, precision 0.33) and long
categorical span (q291, q441; already-known span-length errors) separate at all. Visual failure, over-citation, verifier/Layer 2 changes,
competing measurements and multi-operand cues catch 0-1 of 6.

## Priority 1: independent derivation (derive.py; structured requirements/evidence quotes/competitors/operands/operation/form/citations,
## same context, historical answer hidden, reasoning effort high) + blind adjudication on disagreements
| policy | value | official | cite F1 |
|---|---|---|---|
| historical | 68/75 | 0.9066 | 0.883 |
| derived answer | 62/75 | 0.8506 | 0.903 |
| adjudicated (replace only if adjudicator picks derived) | 63/75 | 0.8564 | 0.882 |
Disagreements 9: derived right only on q045 (and q083, both acceptable); derived wrong on q029, q052 (measurement choice) and
q138, q176, q243, q451, q507 (form/wording). Disagreement flags 1 of 7 historical errors. Adjudicator correct on 3/9; it rejected the one
real fix (q045) and accepted 5 wording regressions.

## Decision
No intervention validated -> no new candidate. Not run: test-set derivation, Priority 3 (covered by the binding experiment: no value gain
over final B), Priority 4 visual re-extraction for 59 answered questions (exposed visual-trigger set: 15/15 -> 15/15, no value change).
Spend: USD 0.150445 of the 0.30 phase limit (single hard-cap file SHARED_CAP.json). Remaining authorization 0.807314.
