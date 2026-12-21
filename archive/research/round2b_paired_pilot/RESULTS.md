# ROUND2B paid paired pilot — real inference, no demonstrated accuracy gain

## Experiment and limits

Explicit user approval: $0.35 total, $0.30 working, $0.05 reserve, at most12new
physical requests. Enforced by a narrow pilot scope on the **canonical** shared
OpenRouter ledger; historical entries retained as an immutable prefix, existing
$2/$1.80 research ceilings unchanged. No subtraction from the submission allocation,
reset of unknown liabilities or reserve release. Two guard tests passed before calls.

Three exposed eligible development diagnostics: q243, q133, q222. Source/input
freeze and protected64/frozen49 exclusion verified before any label grading.
Both arms use the same genuine historical native outputs, frozen index/source,
scientific proof, serializer, exact model and decoding. B/C differ only in the
scope selector flag. This is fresh **answer-head/recovery** inference, not fresh
end-to-end native generation and not independent generalization.

Current route verified by free GET: exact OpenRouter model
`deepseek/deepseek-v4.1-flash-1017`, Wafer, eligible prompt price$0.036/million and
completion$0.500/million; enforced ceilings$0.038/$0.500, request fee0, no fallback.
Source snapshot and separate experimental policies retained. Original policies
remain unchanged/default-off; inherited scientific-head receipts are not promoted
as a new selector-retention measurement.

## Official permitted-development metrics

| Metric | B: bounded recovery | C: recovery + selector |
|---|---:|---:|
| Answer correctness | 2/3 | 2/3 |
| Unchanged official Score.score | 0.6833333333 | 0.6833333333 |
| Citation F1 | 0.6666666667 | 0.6666666667 |
| Abstentions | 0 | 0 |
| New physical requests | 6 | 6 |
| Input tokens | 316324 | 307096 |
| Completion tokens | 1074 | 1091 |
| Provider-billed dollars | 0.009535160 | 0.004944956 |
| Actual HTTP seconds (sum) | 14.8864 | 11.4613 |

Correctness wins/losses: **0 wins,0 losses,3 unchanged**. Values and citation sets
are identical for each paired question. q243=6100000000/dodge2022; q133=H100/
griggs2024, both correct. q222=4.366666.../luccioni2025c, both wrong; operands131/30
tCO2e on page11 are the wrong scientific model/scope. The correct Gao source did
not enter current recovery contexts. C records an unresolved role but this trace
is not a semantic proof gate, so the model can still select an unsupported scope.

Data: [PAIRED_EVALUATION.csv](./PAIRED_EVALUATION.csv),
[PILOT_RESULTS.json](./PILOT_RESULTS.json), predictions/B and predictions/C,
exact requests/responses in the canonical ledger, snapshot/config/input receipts.
Only these three permitted gold rows were joined in the grading-only process;
Score.py is unchanged. The user-reported Kaggle .843 is not compared as a score on
this different three-question exposed cohort.

## Interpretation and confounds

All paired first requests have identical hashes. Nevertheless the first real
responses generated different proof-planned recovery queries for q243/q133.
q222 recovery queries match. Second-proof pools therefore differ for both the
selector and generated-query variability; token/cost differences cannot be assigned
causally to C alone. B cached91904 input tokens; C cached256000. Warmer provider
cache is a major confound in C's lower observed bill. No claimed general cost,
latency or accuracy improvement from this tiny pilot.

q243 B added6paragraph/parent packets; C added1. q133 B added6; C added1.
q222 B added6 irrelevant complement packets; C added0, but neither retrieved the
required source and both answered wrongly. More or fewer packets do not establish
scientific completeness. Initial vector candidate recall remains unavailable;
current recovery context still omits Gao, not proof the old initial retrieval failed.

## Spend, recovery and integrity

12actual new requests, all completed. Total input623420/output2165tokens.
Actual new charge **$0.014480116**; sum of all fresh conservative reservations
**$0.138994944**. Working conservative remainder$0.161005056, plus untouched$0.05
reserve. Total unused conservative allowance$0.211005056, but **physical ceiling is
exhausted: no additional request is authorized**.

First q243/B save failed because checkpoint directories were absent after two
successful requests. Directories were created, then both exact responses replayed
from journal; no duplicate paid calls. The initial failure log and resumed log are
preserved. Native Jina tokenizer/deprecation warnings were not “fixed” midexperiment;
upstream semantics/weights remained frozen. Replayed checkpoint wall time is not
the first-run wall time; use actual HTTP seconds and original request records.

Canonical research charged exposure after pilot$0.775000200, remaining working
$1.024999800; unchanged research reserve$0.20. Original submission ledger remains
byte-identical, with$1.214340114 conservative exposure and$0.40 reserve unchanged.
Authenticated account after pilot: total usage$1.641179545, credit$3.358820455.
Account usage includes all activity on the key, not only this experiment. Current
unused authorizations are not treated as newly billed liabilities.

Original submission.csv,317checkpoints, source index, Score.py and old submission
ledger hashes verified. Pilot worked on a byte-identical index copy to avoid native
store side effects on production; no index was rebuilt. Historical global entries
are unchanged; only12new completed research entries appended. No Kaggle, purchase,
model switch, further inference or original-prediction overwrite.
