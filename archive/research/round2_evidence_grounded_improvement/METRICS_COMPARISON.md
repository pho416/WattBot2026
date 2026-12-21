# Measurements: source coverage is not answer accuracy

## Read-only exposed diagnostic comparison

These are preserved native/proof inputs plus experimental hierarchy complement,
not fresh production baseline/candidate generations. No oracle documents are
injected. q133 inputs may already contain prior recovery. Runtime selection sees
only the question, incomplete-proof descriptions and eligible source packets;
diagnostic target markers exist only in the measurement script.

| Diagnostic | Known source marker in initial context | Marker in new original packets | Prompt bytes before → after | Additional bytes | Source-only probe seconds |
|---|---|---|---:|---:|---:|
| q243 | No | Yes, Dodge paragraph recovered | 145573 → 163731 | 18158 | 0.2168 |
| q222 | No | No; Gao not eligible | 112303 → 124279 | 11976 | 0.1207 |
| q133 | Yes | Not duplicated | 260444 → 274042 | 13598 | 0.2529 |

Data and complete packet traces: [OFFLINE_RESULTS.json](./OFFLINE_RESULTS.json).
The probe uses SQLite mode=ro and installed native MessagePack decoding; it does
not perform dense retrieval, embedding/vector fetches or LLM generation. Timings
exclude those costs and are not production end-to-end latency. The prompt sizes
are UTF-8 bytes, **not token usage** or a USD price estimate. They demonstrate that
the fixed 32768 added-byte cap is respected, not that extra content is useful.

| Requested metric | Current evidence/status |
|---|---|
| Initial candidate evidence recall | Not logged in historical trajectories; cannot infer from final snippets. |
| Final-context passage coverage | q243 marker absent → present; q222 unresolved; q133 already present. Not a corpus-wide recall rate. |
| Operand completeness | Synthetic missing operand becomes source-bound; missing denominator still fails. No independent scored cohort. |
| Entity/scenario alignment | Existing exact-rate guard passes; synthetic general entity/year counterexamples remain. |
| Answer correctness | Real source-proof fixture succeeds with injected deterministic completion; fresh LLM correctness **unmeasured**. |
| Official WattBot Score | Historical user-reported Kaggle .843; no new paired score and no inferred hidden components. |
| Citation precision/recall/F1 | Source membership/used-source filtering tested; no fresh labeled paired metric. |
| Abstention | Deterministic insufficient/missing-operand fallback preserved; fresh false-abstention rate unmeasured. |
| Regressions | No failed final assertions; a concrete distractor-selection limitation is reproduced. No claim of zero answer regressions. |
| Extra context tokens | Actual tokenizer/API usage unavailable because no inference; full request conservative token guard remains. |
| Runtime/API cost | Probe CPU timings above; new paid calls=0, new spending=$0. No production latency estimate. |

## Prepared paired evaluation protocol — NOT AUTHORIZED OR RUN

1. Do not spend on the known insufficient version merely to get a new score.
   First review the demonstrated scope-saturation issue as the next isolated
   intervention; do not combine it silently with this ablation.
2. Before any future inference, seal a question-only cohort (suggested 12 distinct
   permitted development IDs selected without inspecting labels). Exclude all
   64 locked development and 49 frozen validation IDs, as well as exposed
   q243/q222/q133 for any independent-generalization claim. Reconcile all exposure
   manifests; if too few unexposed eligible IDs exist, disclose that fact and
   label the result development-only rather than silently changing the cohort.
3. Use separate baseline/candidate source snapshots and immutable protocol/hash
   receipts. Same exact model/provider/decoding, PDF/index, input hints, initial
   native trajectories and native recovery queries. Baseline flag off versus
   candidate flag on; no historical checkpoints overwritten or release repinning.
   Share deterministic native inputs, not answers or test-label hints.
4. Record raw per-query candidate IDs/scores, dedup/aggregation/expansion lineage,
   pre/post packet IDs and serialized prompts in the research harness. Existing
   saved selected contexts cannot stand in for initial candidate telemetry.
5. Generate both scientific heads freshly and independently from equivalent
   native controls. A deterministic recorded-response replay is a software test,
   not a valid new answer-correctness measurement after evidence changes.
6. In a separate grading-only process, join permitted labels and use unchanged
   `Score.score`, `row_bits`, `ref_prf`. Report official score, correct values,
   citation precision/recall/F1, abstention/unsupported-answer outcomes, operand
   and scope review, every per-question regression and overlapping evidence types.
   Report exact paired counts and uncertainty; small/noisy results are inconclusive.
7. Record API usage/billing, full-operation physical calls, input/output tokens,
   runtime and prompt differences for both arms. At most two common native calls
   plus two proof calls per arm gives **six successful model calls per paired
   question**, at most 72 for 12 pairs before any separately bounded transport
   attempts. Physical-attempt accounting must include every transport attempt,
   reservation and uncertainty; six logical calls is not a retry waiver.
8. **Separate explicit research budget authorization required before execution.**
   Do not consume the old submission remainder implicitly. Verify effective price
   ceilings and provider then quote a guarded worst-case bound:
   `sum(((max_request_bytes + 8192) * input_price_per_million + max_output_tokens * output_price_per_million) / 1e6)`
   across each authorized attempt, plus held liabilities and reserve. No fixed
   dollar cap is invented now from stale prices. No runnable paid command is
   launched by these documents. No PAIRED_EVALUATION.csv is produced without runs.

Acceptance requires actual paired value/official-score improvement, citation and
abstention non-regression, complete source/scope review and prespecified affordable
runtime/token overhead. Coverage gain alone, a single correct exposed diagnostic,
or green fixtures is not an acceptance criterion. ROUND 3 remains gated.
