# Next steps

1. **Evidence completeness.** Trace retrieval through reranking and the actual
   model prompt; measure when source text, page identity, units, qualifiers, or
   context is omitted. Keep retrieval changes isolated and source-hash bound.
2. **Authenticated table associations.** Preserve original headers, row labels,
   units and cell coordinates when the source extraction authenticates them.
   Keep ambiguous flattened tables explicitly unresolved.
3. **Scientific scope and units.** Keep model, region, dates, scenario, metric,
   units, and gross/net or CO2/CO2e scope attached to every value. Do not infer
   compatibility from matching numbers.
4. **Native reasoning.** Baseline A remains the preferred native-generation
   control. Any prompt/evidence treatment needs a fresh, paired development
   cohort, shared retrieval, immutable outputs, and unchanged scoring before
   consideration. Stage 8B B/C did not improve the measured cohort.
5. **Citation provenance and claim support.** Preserve exact node-to-document
   identity maps; separately review whether the cited passage supports the
   emitted claim. Document-ID validity alone is not entailment.

Do not add another generic verifier or tune rules to exposed question IDs.
Preserve the frozen candidate, semantic, proof-only and native-first policies
as isolated profiles unless a separately controlled experiment supports a
change.
