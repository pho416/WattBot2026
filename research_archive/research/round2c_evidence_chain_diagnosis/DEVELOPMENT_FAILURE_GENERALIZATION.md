# Exposed development mechanisms: do not fit only q222

Allowed IDs were checked before examining labels. No locked64/frozen49 answers
used. Sources: [EXPOSED_DEVELOPMENT_TRACES.json](./EXPOSED_DEVELOPMENT_TRACES.json),
the preserved B/C pilot, and [EVIDENCE_STAGE_METRICS.csv](./EVIDENCE_STAGE_METRICS.csv).
These are seven exposed diagnostic IDs and multiple historical versions, not an
independent evaluation cohort. q133 here uses the pilot's exact historical native
control, not every earlier/later q133 recovery artifact.

## Measurements and definitions

Document All-Recall =1 only when **all** required permitted reference documents are
present at a named stage. Passage All-Recall =1 when a reviewed sufficient original
passage or equivalent appears; raw footnote retrieval alone is0 for the full q222
table. Current annotated numeric examples each require one document; these data
do not validate multi-document All-Recall generally.

Operand completeness counts correct **question-bound** required quantities, not
two arbitrary numbers with matching units. Entity/scenario alignment refers to
reviewed selected facts, not every token in a large context. Used-fact citation
provenance means selected doc/page/hash sources are carried into citations; it is
separate from required-source recall and official reference F1. No independent
model-based semantic evaluator was called.

| Observation | Required docs all | Required passage all | Required numeric operands available | Selected scope | Required-source citation all |
|---|---:|---:|---|---|---:|
| q222 saved native context |0|0|0/2|Not generated in this measurement|NA|
| q222 paid B / C final proof |0 /0|0 /0|0/2 in both|Wrong generation/boundary operands|0 /0|
| q222 new dense decomposition candidates |1|0|0/2|Footnote, not bound quantities|Not generated|
| q222 new parent expansion |1|1|2/2 available|Correct table association available, not model-selected|Not generated|
| q243 paid B / C final proof |1 /1|1 /1|1/1 in both|Correct6.1-billion passage|1 /1|
| q133 paid B / C final proof |1 /1|1 /1|Exact rate/scenario anchor present|Correct H100 at1–2req/s|1 /1|
| q338 historical final proof |1|1|NA categorical|Wrong benchmark selected|0|
| q135 historical final proof |1|UNKNOWN for full required Li passage|NA categorical|Correct site/source water distinction via alternate source|0|
| q213 / q291 historical final proof |1 /1|1 /1|NA categorical|Correct Foxconn/Microsoft predicates|1 /1|

q133's “operand” inventory is a rate/scenario anchor, not a new arithmetic operand.
None of these questions demands an explicit numeric year; year agreement is
NA, not100% year-performance. Gao dates/generations remain significant source
disambiguators. q222 B/C each contain3 packets with the competing Gemma2B+9B
phrase and2 selected wrong-scope operands. This is a narrow **observed collision**
count, not a fully annotated contamination percentage. Other packet-level
contamination is explicitly UNKNOWN where not exhaustively reviewed.

## Mechanism distinctions

- **q243:** answer passage absent by saved native context despite source presence;
  current B/C recover a correct6.1-billion statement on Dodge page7. The prior
  page1 oracle remains valid but is not the only acceptable source passage. Both
  paid answers correct. Preserve existing queries/page recovery.
- **q133:** historical A100 low-rate mismatch was addressed by explicit rate
  requirements/hierarchy recovery. Both paid variants correctly use H100/page10.
  Additional generic retrieval must not undo the exact-rate guard.
- **q338:** final proof context explicitly contains Chung page1: “We present the
  ML.ENERGY Benchmark, a benchmark suite and tool for measuring inference energy
  consumption under realistic service environments.” The model selects
  TokenPowerBench instead. This is a **later semantic selection/disambiguation**
  case; more retrieval is not established as the remedy. The inspected record
  does not directly save `native_evidence`; initial candidates are UNKNOWN.
  Prior native-document-recall1 is an indirect audit metric, not raw telemetry.
- **q135:** Li gold document present; selected Shehabi source supports the same
  site/source-water distinction and value0. Official citation mismatch does not
  automatically prove invalid scientific support or dropped provenance.
- **q213/q291:** AGL passages and exact entity predicates already present;
  historical surplus categorical phrasing was rejected by scorer. Serialization
  repairs already exist. Do not revive another retrieval/serializer fix.

## Conclusion

Missing source coverage and wrong semantic binding are **different** bottlenecks.
q222 supports A as a small retrieval experiment. q338 supports B as a separate
later semantic verifier experiment. Correct arithmetic with wrong inputs does not
justify replacing Decimal/program execution. No dataset-wide error rate or fresh
answer-correctness gain has been measured in this task.
