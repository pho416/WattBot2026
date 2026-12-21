# Unlabeled test-context risks: no hidden correctness claims

The preserved pilot impact analysis was **28 changed /285 unchanged /4 unknown**.
This is conditional on saved first-proof/recovery trajectories, not a fresh
317-question run. [TEST_CHANGED_SOURCE_REVIEW.json](./TEST_CHANGED_SOURCE_REVIEW.json)
reads actual newly added source text/doc/page identities for all28, without labels.
All28 request-bound checks pass; no original packets were removed in this fixed
append reconstruction. Presence of original packets does not guarantee an LLM
will still use them or cite the necessary sources.

## Four unknown trajectories resolved, with a restricted claim

[UNKNOWN_RESOLUTION.json](./UNKNOWN_RESOLUTION.json): q128,q129,q370,q399 each
had one accepted scientific proof, then `preserve_categorical_scope` intentionally
cleared facts while preserving rejected scientific facts/attempts. No recovery
callback was invoked. The empty final facts were not missing retrieval traces.
These four are **unchanged under that frozen trajectory**.

Updated conditional component-impact census: **28 changed /289 unchanged /0
unknown**. Preserve the original pilot CSV/counts; this is a new resolution, not
an overwritten historical result. Hidden correctness remains UNKNOWN for all317,
and fresh model/planner variability can change trajectories.

## Source-level risk review of every changed ID

| ID | Observable evidence and remaining risk, not a gold error label |
|---|---|
| q030 | GPT-3 water-related Li passage may help; aggregate Han/GLC withdrawals can mix model/site/system boundary |
| q038 | Morrison added passage states7B, not requested6.1B/household-years; model-size/metric contamination risk |
| q062 | Zhang added passage lacks OpenAI/January2024 scope; provider/date/denominator not established |
| q075 | Added text may be related; exact required entity/metric/operands not independently annotated: UNKNOWN |
| q099 | Han health-cost plot axes/scenario include2030; chart axis/year/value binding unresolved |
| q117 | Facility water passages require location/site/period and volume-unit agreement |
| q157 | Facility annual electricity comparison requires site/year/boundary alignment |
| q173 | Patterson GShard/net boundary context may help; Strubell NAS/other-model additions risk mixed workloads |
| q204 | Luccioni general task comparison is topical; task-specific mean operand not proven |
| q205 | Same task comparison context; required dispersion/statistic operands not proven |
| q207 | Same task comparison context; required task/extreme statistic not proven |
| q210 | Generic GPU draw plus mobile-training context may mismatch accelerator/workload/range |
| q265 | Cooling-water/map-adjacent prose does not establish Wisconsin project name/spatial paused status |
| q282 | Dodge method prose not necessarily the required maximum Azure-region row |
| q285 | Emissions plot context is not automatic Boolean workload-class entailment |
| q304 | Task/model prose does not prove exact72B/short-query comparison scope |
| q313 | H100 mention lacks recycled/rare-earth predicate; hardware overlap is not materials evidence |
| q325 | FLM performance table is not GPT-4 amortized training-budget operands |
| q333 | Estimator parameter counts are not total input/output workload tokens |
| q417 | General Luccioni comparison lacks verified specific statistic chain |
| q453 | Chung benchmark methods topical; exact four configuration labels not verified |
| q495 | Ebert addition lacks OLMo/first300steps/logging relation; experiment contamination risk |
| q500 | Generic inference task text may not support annual avoided emissions from training pruning/quantization |
| q503 | Flan-T5 context potentially useful; extra Patterson/other-model sources risk citation dilution |
| q532 | Amazon project needs geographic/date/status agreement not generic project mentions |
| q556 | Hardware/model context plausible; minimum GPU/compression assumptions unresolved |
| q558 | Model/hardware context plausible; fine-tuning-cost assumptions unresolved |
| q572 | Patterson AppendixC explicitly NAS/EvolvedTransformer/factor: strong topical candidate, not a verified answer gain |

Counts of improved/contaminated **answers** cannot be computed without hidden
labels or new inference. The table flags missing required predicates and plausible
topic/source support only. Unreviewed exact operands remain UNKNOWN rather than
being credited to lexical coverage. The highest-risk scope collisions reinforce
the need to retain semantic operand/source checks, not turn C on automatically.

No selective rerun or full run authorized or launched. The next proposed retrieval
experiment is not assigned the old28 affected IDs automatically: its conditional
trajectory impact would require a separate offline review.
