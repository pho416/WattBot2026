# WattBot evaluation protocol — independent development comparison

13 November 2026. **Protocol only; no new model inference or architecture
evaluation was performed.** Implements the decision gates in the
[architecture](./ACCURACY_FIRST_ARCHITECTURE.md) and
[roadmap](./IMPLEMENTATION_ROADMAP.md). Preserve all historical experiments and
the 49-question frozen validation partition. Do not inspect that partition here.

## 1. Official metric and immutable evaluator

Use the local official [Score.py](../../Score.py), SHA-256
`73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`,
unchanged. This matches the recorded Phase C scorer receipt and the
[local source map](./LOCAL_SOURCE_MAP.json). The WattBot source audit HEAD is
`fc986c19a2c3853b58e331f41a86af065518977c`; individual mapped hashes identify the
working experiment files more accurately than that HEAD alone.

The authoritative metric entry is [score](../../Score.py:373). With `REF_SCORE`
left at its distributed value `f1`, the returned score is the question mean of:

`0.75 × value_correct + 0.20 × citation_F1 + 0.05 × clean_NA`.

Answer units have zero direct weight, but supplied units define the numeric value
that must be produced. Scalar numeric matching uses both relative and absolute
tolerance `1e-3`. Categorical normalization and list/range handling follow the
distributed code, not a locally invented grader. A required parenthesized pair
cannot be replaced by one operand; bracketed numeric ranges have distinct rules.
Do not exploit permissive range semantics to conceal unresolved uncertainty.

For gold-unanswerable rows, a blank answer earns value credit; an invented answer
loses it. The 5% term is true on answerable rows regardless of refusal, and tests
clean refusal on NA rows; it is not overall answerability accuracy. Keep confusion
metrics separately. Scientific abstention is a prediction; an API/schema failure
is an operational error even if eventually serialized to blank under a predeclared
release policy.

### Source-confirmed scorer diagnostic caveats

These are static source observations, not changes to the official metric:

1. [row_bits](../../Score.py:287) returns Jaccard in its `ref` field. The headline
   [aggregation](../../Score.py:537) separately computes citation F1 through
   [ref_prf](../../Score.py:175). Consequently, averaging `row_bits['ref']` is
   not an official-score reproduction.
2. The per-evidence-type diagnostic `score` uses `bits['ref']`, hence Jaccard;
   `LAST_BREAKDOWN['per_type']['ALL']['score']` uses the official headline.
   Label the supplied per-type scores as legacy diagnostics. For official F1
   subgroup scores, call unchanged `score` on copies of each subgroup and matching
   predictions, and retain denominator counts. Do not average overlapping types
   to recover the headline.
3. `row_bits` checks optional `ref_url` and `supporting_materials` if present,
   but `score` joins only answer value/unit/ref ID into its row comparison.
   Therefore the current `score` path does not actually test those optional
   fields. The submission contract must independently require them blank on
   abstention whenever present. Record this as a separate strict cleanliness
   diagnostic; do not silently patch the scorer or relabel that diagnostic as
   official credit. Its nonempty explanation requirement still applies.
4. Some comments near the false-answer diagnostic describe superseded NA weights;
   executable `row_bits` and the final weighted expression govern this protocol.

Before a future experiment, run synthetic, label-free scorer-contract checks:
solution scored against itself = 1.0; partial refs distinguish F1 from Jaccard;
correct refusal versus false answer on NA; optional evidence-field cleanliness;
relative/absolute numeric boundaries; pair/range behavior; duplicate and missing
IDs rejected. `score` tolerates extra IDs for Kaggle split handling, so our wrapper
also requires exact ID-set equality. These are future acceptance checks, not tests
claimed to have run during this documentation task. Never execute the scorer's
file-loading CLI against the full labeled bank.

## 2. Dataset boundaries and contamination accounting

The given split comprises **196 development**, **49 frozen validation**, and
**317 hidden-label test** questions. Preserve the existing split; do not redraw it
or open frozen question text, answers, flags, predictions or diagnostics. Counts
are supplied facts and existing source documentation, not a new validation audit.

The previous researcher created [LOCKED_DEV_EVAL_MANIFEST.json](./LOCKED_DEV_EVAL_MANIFEST.json)
and [LOCKED_DEV_EVAL_INPUTS.json](./LOCKED_DEV_EVAL_INPUTS.json). Keep both byte-for-
byte unchanged. The continuation verified their ID and digest consistency without
opening gold labels or frozen validation:

- 64 distinct locked development IDs, matching manifest order, with only `id`,
  `question`, `answer_unit` in the input export.
- 22 listed previously exposed IDs excluded; overlap with the locked 64 is empty.
- Manifest's `input_sha256` =
  `650158bcdadb7890e9ca2ff1d7cda14cf84306d6f83be042daec2d52d9b0bf23`.
  This is the semantic digest produced by
  [common.digest](../../wattbot/common.py:14): UTF-8 JSON with sorted keys,
  `ensure_ascii=False`, and Python's default separators. It is not a file-byte
  SHA. Actual preserved input-file SHA-256 =
  `e4e5a5aec183d76fa1124d4a939f16169e6639ae39d140eb72f1e3a3c9ca274a`.
  Both are valid different identities; do not replace the historical manifest.

Development is therefore organized as follows:

- **132 tuning questions** = 196 minus the locked 64. Includes the 22 known exposed
  cases plus 110 other eligible questions. Only a future development-only export
  should materialize these inputs/labels; no new dataset export was made here.
- **22 known exposed regressions**, a subset of those 132, include the repeatedly
  investigated 11-question Phase C pilot and other prior artifacts/tests. Report
  their results separately. Passing them establishes preservation, not independence.
- **64 locked comparison questions** are for one prespecified baseline/challenger
  decision after tuning. Their inputs already existed; they are not certified
  never seen by any earlier human/retrieval experiment. Excluding recorded exposures
  improves separation but cannot undo undocumented prior exposure.

The 64-question selection used evidence-type quotas and ID hashing. It is
**metadata-stratified**, not a simple random sample or a wholly label-blind draw:
the `is_NA` quota uses answerability metadata. The manifest contains three NA
cases among the eligible 174, and all three are in the locked set. Thus the tuning
pool's remaining NA examples come from the exposed cases, absent another approved
development source. Use source-independent synthetic impossible/scope-conflict
cases for software tests, but do not count them as official WattBot accuracy.
Do not use the three locked NA cases for threshold tuning.

Primary locked score is the raw official mean on this quota-enriched cohort. It
does not estimate the hidden-test distribution or a random sample of all 196.
Evidence strata overlap, selection probabilities are not established, and naive
inverse-frequency reweighting is not justified. Any future population estimate
requires a separate defensible sampling design. No new sample is drawn here.

## 3. Prevent gold leakage by construction

Create two future execution boundaries, with separate input files, permissions
where feasible, and manifests:

1. **Inference:** allowlist question text and supplied answer unit; ID is used only
   for joining/logging. Do not expose gold value/ref IDs, ref URLs, supporting
   materials, evidence flags, `is_NA`, split Usage, failure labels, old answers or
   scorer feedback. Do not load a label-bearing CSV into a planner/generator and
   merely promise to ignore extra fields. Do not import records containing `gold`
   from the historical experiments into new inference runs.
2. **Grading:** after predictions and inference traces are sealed, join only the
   authorized development IDs to gold in a separate process. A split-aware exporter
   must filter by preserved development IDs before accessing any answer fields.
   If a combined bank must be read mechanically, do not log, inspect, summarize or
   export any frozen rows; retain only authorized development fields. Prefer a
   custodian-supplied development-only file. No such extraction is performed here.

Question-derived author names and units are allowed. Oracle contexts built from
gold refs are diagnostic ceilings only on tuning data, after the primary run is
sealed; never an official candidate. A context flag saying the gold paper is
present belongs exclusively to the grader. Evidence-type labels support post-run
analysis, never runtime routing. ID mutation must leave all inference decisions
unchanged. Corpus PDFs are the permitted evidence source; test questions and
answer keys must never be embedded as retrieval documents.

Cache keys include question/unit, corpus/index/parser hashes, selected windows,
prompt version, provider/model revision, decoding settings, media and policy.
ID-only caches and cross-arm reuse of generated answers are prohibited. Reusing
identical precomputed embeddings is valid; replaying a response under a changed
prompt/context is a replay diagnostic, not new inference.

## 4. Experimental arms and sequence

**B0:** historical Phase C behavior, reconstructed from the preserved current
module/config fingerprints in a separate runner, with its original normalization.
The 11 saved responses remain untouched. Re-running B0 on independent inputs is
a new baseline experiment; the old 0.845454545 is not the independent baseline.
The older Phase-3 CLI has a documented missing import and must not be used as if
it were the executed Phase C path. Verify the isolated harness against exposed
saved fixtures before comparing new cases.

**B1:** enhanced Phase C, retaining lexical retrieval and adding bounded evidence
recovery plus source-grounded numeric checks. **H:** recommended hybrid, using
existing hybrid/learned retrieval, structural evidence and the same answer gate.
Full K or P reproduction is an optional future arm with separate budget/permissions.
Their mechanisms and pinned versions are identified below, not presumed locally run.

Sequence:

1. On tuning data and synthetic fixtures, establish strict schema, scorer contract,
   exact source anchors, numeric/scope checks and operational failure handling.
2. Evaluate retrieval-only BM25, hybrid D, hybrid E and expansion with the same
   corpus. Annotate actual supporting spans/operands on a predeclared tuning subset;
   paper recall alone cannot select the winner.
3. In a separately authorized live run, compare B0/B1/H on identical tuning IDs.
   Hold generator, decoding and raw-input fields fixed initially; record context
   and token changes as the treatment. Use original spans versus model summaries
   as a separate ablation, then targeted table/media rescue, then bounded recovery.
   Do not attribute a bundled before/after result to every component.
4. Test optional second model, stronger reranker or vision only after the simpler
   comparison; reserve budget and predeclare the relevant tuning subsets. A weaker
   summarizer is explicitly a risk arm, not an automatic cost saving.
5. Select **one challenger versus B0** before unsealing the locked 64. Freeze its
   source, indexes, prompts, provider/model/decoding, context budgets, operation
   policy, error policy, analysis plan and a practical effect margin.
6. Generate both arms' locked predictions without gold access and seal all outputs
   before grading. Use a single paired comparison. If stochastic repeats are
   budgeted, predeclare all seeds/repeats and finish all outputs before inspecting
   results. No result-driven extra run or replacement of poor seeds.
7. Release one complete comparison report. Any result-guided modification retires
   this locked cohort into tuning. Do not relabel a reused cohort as independent.

The 49 frozen questions remain uninspected throughout these steps. Only after a
separate final release review may a custodian run one frozen evaluation on a fixed
release, without feeding question-level results back into this tuning process.
That action is outside this research task. The 317 hidden-label test questions
are final inference/submission inputs only; no leaderboard-driven model selection.

## 5. Primary endpoint and diagnostics

Primary endpoint: unchanged `Score.score(solution.copy(), prediction.copy(),
'id', verbose=False)` returned float for exactly the selected IDs. Make copies
because the scorer normalizes frames. Save scorer hash, `REF_SCORE`, input/output
hashes, run manifest and grading timestamp. Copy `LAST_BREAKDOWN` immediately
because later subgroup calls replace it.

For paired analysis, reconstruct per-question official contributions using
unchanged `row_bits` for value/NA and unchanged `ref_prf` for citation F1, then
assert their mean equals the actual `score` return within floating-point error.
Never reuse the Jaccard `ref` bit as F1. Optional evidence-field cleanliness is
reported separately as explained above.

Report these with counts/denominators and baseline-to-candidate changes:

- Official overall score; value accuracy; mean citation precision, recall and F1;
  NA cleanliness; false answers among gold NA and false abstentions among answerable.
  NA-empty subgroups are undefined, not zero error. Use exact binomial intervals
  for rare NA rates; three locked NA cases cannot establish strong calibration.
- Official subgroup score via subgroup `score` calls for Quote/Table/Figure/Math/
  CrossPaper/Reconcile/NA where authorized labels exist. Multi-label counts overlap.
  Also split known exposed versus other tuning cases. Do not headline only favorable
  types or omit failures/timeouts.
- Gold-paper any/all recall, supporting-span recall, all-required-slot coverage,
  correct row/column/header selection, figure read precision, correct scope joins,
  citation-claim support and unnecessary citation rate. Gold-paper recall is only
  a retrieval diagnostic; a paper may contain an answer outside the sent context.
- Numeric failure categories: lost magnitude, wrong dimension, wrong denominator,
  percent/percentage-point confusion, scope/year/population mismatch, rounding,
  wrong pair/range shape, parser/media omission, contradictory evidence.
- Operational outcomes: parse/schema/transport errors, retries, abstentions by
  reason, calls and tokens by stage, provider-reported cost, CPU/GPU model loading,
  peak RSS/VRAM, cold/warm p50/p95 latency and wall time. Report resource caps and
  skipped treatments explicitly. There are no current live cost/latency forecasts.

On tuning data, create independent evidence annotations before exposing model
answers where feasible: one annotator identifies required facts and source spans,
another checks difficult numeric/media/scope cases; disagreements are adjudicated
and logged. Keep the official answer key unchanged if an annotation disputes it.
Annotators for locked diagnostics see gold only after the primary comparison is
sealed. Manual evidence labels are supplemental diagnostics, never fed back into
locked inference.

## 6. Uncertainty, selection and acceptance rules

Use paired differences on the same questions. Predeclare a bootstrap seed and
10,000 question-level paired resamples for a descriptive 95% interval on score
delta; on the quota cohort retain the selected cohort interpretation. A paired
value-correctness discordance/McNemar analysis is secondary, not a replacement
for weighted score. Questions share papers and may be correlated: show a sensitivity
analysis over predeclared paper/evidence bundles where feasible, and disclose when
cross-paper dependencies prevent enough independent clusters. Neither bootstrap
nor a nominal p-value removes selection or prior-exposure bias.

Predeclare a practical margin before locked grading. Suggested engineering rule:
use 0.02 absolute official score as a practical-improvement target, explicitly a
decision threshold rather than a forecast. Call evidence strong only when the
observed delta reaches that margin, its paired interval excludes zero, all safety/
provenance acceptance checks pass, and resource limits hold. With 64 quota-selected
questions this may be underpowered; failure to clear the rule is inconclusive,
not evidence of no benefit. Do not move the threshold after seeing results.

Predeclare an error budget on tuning data for false answers, false abstention,
citation degradation and operational failures. The rare-NA lock cannot support a
precise noninferiority claim: inspect every locked false-answer case after grading
and report it as a release risk. A higher weighted score does not authorize hiding
new unsupported calculations or failed source checks. Keep a simpler candidate
when complex additions show no defensible benefit; report measured tradeoffs.

Tuning ablations are exploratory and selected; report their experiment count and
selection history. The primary locked decision has one comparator. If multiple
locked challengers are ever unavoidable, predeclare multiplicity correction and
all challengers before any grading, rather than choosing the best afterward.
Additional independent evidence needs a genuinely new authorized evaluation source;
repartitioning the same exposed questions does not restore independence.

## 7. Failures, budgets and artifact requirements

Before any later paid run, predeclare per-question and whole-run calls, input/
output/media tokens, wall-clock deadline, retry count, and monetary cap. Use durable
reservations and real provider usage from the existing
[live runner](../../experiments/phase_b/live.py) and
[bounded transport](../../experiments/phase_b/transport.py) as references. All
fallback calls count. Same budget ceiling across arms; report actual usage and
do not imply cost matching if consumption differs.

Keep errors in the full denominator. Retry only under the frozen policy; do not
hand-edit malformed answers after seeing gold. A run with unresolved inference
errors is incomplete for promotion. If a valid CSV is operationally necessary,
predeclare error-to-blank serialization, still label those rows as errors, and
report the all-row official score alongside error-free coverage. Never present
technical blanks as evidence that scientific abstention is calibrated.

Use a new versioned output directory per future run with create-if-absent behavior:
manifest and environment lock; inference-only input hash; corpus/parser/index/model
identities; prompts and packet/proof traces; raw responses/errors/usage; immutable
predictions; grader-only labels and score outputs in a separate directory; sealed
comparison and limitations. Do not overwrite any historical run or amend its hashes.

## 8. What has and has not been established

The [historical Phase C result](../phase_b/phase_c_live_v1/official_result.json)
is **0.845454545 on 11 repeatedly examined development questions**. The later
[Phase D report](../../experiments/phase_d/REPORT.md) records 0.913636364 on saved-
response replay. Neither is an independent generalization estimate, a new paid
run, a Kaggle result or evidence of expected score for this design.

Source-confirmed mechanisms motivating the arms are pinned in the
[capability matrix](./RAG_CAPABILITY_MATRIX.md): KohakuRAG
`f3d27c8d24616b75508795766355632640979e5b` hierarchy/images with aggregation rather
than cross-encoder; PaperQA `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`
[model-based evidence extraction](https://github.com/Future-House/paper-qa/blob/c692d0dfeac4a0296599f7fe21a253a58b7ac12a/src/paperqa/core.py#L178);
OpenScholar `0e9b8fb912273d3dae39e593da86e4f6d3bf8de1`
[learned ranking and partially disabled feedback retrieval](https://github.com/AkariAsai/OpenScholar/blob/0e9b8fb912273d3dae39e593da86e4f6d3bf8de1/src/open_scholar.py#L639);
Benson `78d552437c33b8ee351b2e1e5cc06a67e02849d4` weighted RRF/type utilities;
APEX `df3fea49e365520124453de85b70063a634c4b4d` cascade, with no established reuse
license. ElectricSheep implementation remains unverified. Published results for
these systems are motivation for ablations only; no cross-benchmark gains are
projected onto WattBot and no upstream tests/inference were reproduced here.
