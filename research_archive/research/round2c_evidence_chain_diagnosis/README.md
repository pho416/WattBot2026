# Persistent evidence/operand failures: research-to-code decision

**EXISTING REPOS SUFFICIENT for the next controlled experiment.** Recommend
**A: bounded, question-derived operand follow-up retrieval**, not a graph-index
replacement or another new selector. No candidate implemented or promoted here.

q222's correct table is in the frozen corpus/index but absent from saved final
contexts. Historical initial candidates remain UNKNOWN. A new offline replay
recovers a Gemma2 footnote and, through the existing native parent expansion, the
complete Gao table. Valid cells from the wrong Luccioni model/scope explain the
wrong answer; the division and citation serialization themselves work.

Important qualification: retrieval success is not packing or answer success.
Gao is expanded position **40**; naïve first-six packing loses it. Appending the
whole replay adds **37 packets / 112,083 prompt bytes**. A bounded retention test
must pass before any further paid experiment. Existing C recognizes the Gao
parent's two roles, but no new bounded-packing or answer gain was measured.

## Decision and evidence

- [Q222_EVIDENCE_CHAIN.md](./Q222_EVIDENCE_CHAIN.md): verified source cells, model
  generation, reporting boundaries, and historical/new-replay separation.
- [PIPELINE_STAGE_TRACE.md](./PIPELINE_STAGE_TRACE.md): actual production functions
  and telemetry limitations.
- [DEVELOPMENT_FAILURE_GENERALIZATION.md](./DEVELOPMENT_FAILURE_GENERALIZATION.md)
  and [EVIDENCE_STAGE_METRICS.csv](./EVIDENCE_STAGE_METRICS.csv): seven exposed
  eligible diagnostics, not independent validation.
- [REFERENCE_MECHANISM_MAPPING.md](./REFERENCE_MECHANISM_MAPPING.md),
  [SOURCE_FUNCTION_MAPPING.csv](./SOURCE_FUNCTION_MAPPING.csv),
  [COMPARISON_MATRIX.md](./COMPARISON_MATRIX.md): precise local/public algorithms.
- [TEST_IMPACT_RISK_REVIEW.md](./TEST_IMPACT_RISK_REVIEW.md): 28 changed contexts;
  four prior unknown trajectories resolved, no hidden answer claims.
- [OFFLINE_EVALUATION_PROTOCOL.md](./OFFLINE_EVALUATION_PROTOCOL.md) and
  [NEXT_EXPERIMENT_DECISION.md](./NEXT_EXPERIMENT_DECISION.md): smallest next change,
  fixed comparators, regression gates, and conditional cost ceiling.
- [PUBLIC_SOURCE_REVIEW_MANIFEST.json](./PUBLIC_SOURCE_REVIEW_MANIFEST.json):
  pinned IRCoT/HippoRAG source and licenses; **no new clones**, installs or weights.
- [PRESERVATION_VALIDATION.json](./PRESERVATION_VALIDATION.json): submitted CSV,
  all317 checkpoints,130 pinned data/source/index files, scorer, protocol and
  historical ledger checks PASS.

## Task boundary

No paid inference, full rerun, model change, Kaggle access, reindexing or baseline
overwrite. C and page recovery remain OFF in active production. Opt-in diagnostic
logging was completed under the preceding ROUND2C instruction, not a new retrieval
or selection mechanism; its focused suite passed **176 tests in1.77s**. Do not
repin historical release receipts to experimental files. The .843 composite score
is unchanged; no new answer-correctness gain is established.
