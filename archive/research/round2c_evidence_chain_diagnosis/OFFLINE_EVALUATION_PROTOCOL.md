# Smallest controlled follow-up experiment — plan only

## Proposed code boundary, not implemented

1. In [KohakuWattBot.__init__/refine_native](../../../wattbot/kohaku_production.py#L91),
   add an explicitly Boolean experimental `operand_query_fallback` flag, default
   false, passed to the existing recovery callback only in controlled experiments.
   Do not enable any production policy or repin prior retention receipts.
2. In [recover_incomplete](../../../wattbot/kohaku_recovery.py#L171), change only the
   **empty `recovery_queries` branch after a rejected proof**. Existing rate-guard
   override and valid proof-planned queries take priority and remain unchanged.
3. Proposed pure `operand_recovery_queries(question)` helper: question-only
   comparison clauses and named operands with owner/version/year qualifications,
   using current planning/requirements machinery as input. At most2 nonempty
   queries≤500chars; independently query the missing entity before overloading
   its query with metrics/other operand terms. No qID, gold number/doc/title,
   hidden source, or generated unsupported factual assertion.
4. Call unchanged `recover_native` once; reuse same k16/native embedder/ranking/
   parents. Record query origin, candidate IDs, parent lineage, new required-role
   coverage and bound checks. No new LLM planner, loop, model, retriever framework
   or third proof.
5. **Retention acceptance gate before paid inference:** source-pool expansion
   must not be promoted by merely appending37 packets. Test the existing C
   source-local role/parent navigation with the new candidate pool, preserving
  6 added slots/32768 additional prompt bytes and original source text. This
   reuse/wiring is not yet implemented or proven. If no unchanged local packing
   mechanism retains the complete parent/header/footnote chain under bounds,
   HOLD the candidate and document the packing gap; do not silently add a new
   selector, drop parents, increase context or spend on a doomed proof.

The replay proves retrieval access, not a general question parser or that step5
will work. First experiment is **offline retrieval/retention**, not another paid
pilot or a production deployment. A fallback-only patch that fails its context
gate must remain OFF; the actual smallest source change is this query branch plus
flag/planner fixture tests, not another mathematical/scientific head.

## Fixed comparators and protection

- Compare frozen C versus C+only the proposed operand fallback. B is a historical
  source comparator, not a simultaneously changed arm.
- Share the exact first native context, first proof response, valid query plan,
  model/decoding, PDF/index/source hashes and context bounds. Initial candidates
  from new replay are labeled NEW. Do not conflate with missing historical lists.
- q222,q243,q133 are exposed diagnostic fixtures. Add permitted broader source
  selection cases q338,q135,q213,q291 and synthetic two-entity comparisons;
  split-check IDs before reading any permitted labels.
- q338 should stay unchanged by an empty-plan/rejected-proof-only fallback when
  its first proof already succeeds; this is a negative control, not proof that
  its later semantic error is solved.
- No protected64/frozen49 labels loaded. A future independent validation service
  must remain separate from tuning after a candidate is frozen.

## Required deterministic regressions

| Case | Test / stopping condition |
|---|---|
| Missing source | Whole-question misses target, question-only entity query gets target footnote→table; log both raw and parent recall |
| Complete source already available | Accepted proof never triggers fallback; bytes/source IDs remain unchanged |
| Missing operands | Distinguish2 arbitrary numeric cells from2 correctly scoped operands; source roles unavailable→unresolved |
| Owner/model generation | Gemma2 not aliased to Gemma2B+9B; owner preserved; no q222-specific exception |
| Year/scenario | Different periods/entities legitimate for comparisons; wrong generation or explicit incompatible boundary flagged, not indiscriminate cross-paper exclusion |
| Header/footnote | Parent kept with row/header/notes and physical page; footnote-only raw hit is insufficient |
| Bound/ordering | Target at expanded rank40 survives6-slot/32KB packing via existing compatible mechanism, or fail acceptance |
| Duplicate/contradiction | No duplicate node/text inflation; conflicting quantities retained only as unresolved alternative evidence, not combined into a false chain |
| q243/q133 | Exact successful evidence and query/rate guard unchanged; do not replace planned queries or original scoped table recovery |
| No useful result | Original recovery behavior/fail-closed scientific policy; no invented operand, endless loop or placeholder answer |
| Citation/source | Every selected fact/support fact retains native doc/page/hash/quote; no critic-generated citations |
| Exposure/baseline | Original CSV/checkpoints/scorer/ledger/index hashes preserved; feature flags OFF |

## Metrics

Per question/stage: required-document All-Recall; answer-passage All-Recall;
correctly associated required-operand fraction; selected entity/version/year/
scenario/boundary correctness; explicitly annotated contamination; citation
required-source recall and used-fact provenance; packet/byte/token delta;
retrieval elapsed time and diagnostic completeness. Report UNKNOWN where stage
logs/annotations are absent, never fill them with entity-word overlap.

Current measured offline q222 result: raw doc1/passage0/operands0; parent
doc1/passage1/operands2. Current B/C answer correctness/official Score remain
2/3 and.683333, respectively; offline retrieval cannot update these metrics.

## Later paid conditional evaluation, only after explicit new approval

Smallest useful paired follow-up: the three exposed diagnostics, shared frozen
first proof, fresh second proofs for control/candidate: **6 calls +at most2 bounded
retries**, maximum8 new physical requests. This measures the conditional recovery
mechanism, not fresh end-to-end native generation or independent generalization.
Both arms reuse fixed C selection; only the fallback query branch changes.

Proposed ceiling **$0.25 total: $0.20 working +$0.05 reserve**. Pinned historical
guard bounds: input$0.038/million, output$0.500/million,8192 output tokens,
512000-byte request. Maximum reservation/request$0.023863296;
8requests≤**$0.190906368**, below working cap. These are a prospective guard bound,
not a newly verified provider quotation or authorization. Reverify routing/pricing,
canonical commitments and credit only before an explicitly authorized future run.
Existing pilot's12-call authorization is exhausted and cannot be reused.

Current full-pool q222 offline reservation$0.014851976 demonstrates affordability
under the old request bound but **not** bounded-packing suitability. Cache warming
and previously variable proof-generated plans confounded B/C cost comparisons;
future report actual tokens/cache/usage/cost/time by physical call.

Stop on cap, request ceiling, unknown liability, persistent403/429, source mismatch,
context overflow, loss of required evidence or q243/q133 regression. No purchases,
model fallback, all317 rerun, submission or further experiment without approval.
