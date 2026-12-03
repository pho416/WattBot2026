# Regressions and unresolved limits

- **Fixed real offline regression:** initial C inferred generic parameter evidence
  already covered q243, so B's recovered passage disappeared. Corrected anonymous
  initial-role coverage; final C recovers the passage with one addition. Initial
  receipt preserved, not overwritten. This is exposed source coverage, not accuracy.
- **No failed final assertions:**174 tests pass. This does not imply zero real answer
  regressions. No fresh LLM outputs, scorer values or citation F1 measured.
- **q222 unresolved:** neither B nor C admits Gao because the native selected pool
  does not contain it. Unknown initial-search versus aggregation loss. No new
  retrieval/metadata/visual mechanism is automatically implemented.
- **Aliases incomplete:** only explicit original acronym declarations supported.
  Unknown abbreviations/synonyms may be missed, and an explicit declaration may
  itself be ambiguous. No gold entity alias maps or question-ID rules.
- **Scope is heuristic:** a source-local500-character view may co-locate unrelated
  values; table header/row/footnote joins do not solve merged cells or prove unit
  association. Years absent from a view remain unknown, not verified compatible.
- **Numeric role coverage is not operand correctness:** source model sizes or
  nearby numbers can satisfy presence; original scientific proof must still bind
  correct unit/value/row and evaluate Decimal operations. Not all real operands
  guaranteed. Synthetic two-arm coverage passes; q222 lacks its required chain.
- **Contradictions:** matching named-entity quantity/polarity alternatives retained
  and flagged when observed, not automatically identified as scientific contradictions.
  General unlabeled opposing evidence may still be missed. Existing fallback and
  abstention policy unchanged; no unsupported answer manufactured by the selector.
- **Original base context unchanged:** the selector addresses six **new** slots;
  wrong-scope material already in original native context is not deleted. A correct
  first proof bypasses recovery. Original question/scientific outputs not rewritten.
- **Cost/time:** fewer added bytes on the measured diagnostics, but CPU feature
  extraction costs more than old simple ordering. No measured production-token or
  latency benefit; capped hypothesis only.

Do not tune on protected64/frozen49 labels, reuse diagnostic outcomes as independent
generalization, or infer hidden-test errors. Keep both recovery/selector flags OFF
until genuine paired measurement and separately reviewed source/config receipts.
