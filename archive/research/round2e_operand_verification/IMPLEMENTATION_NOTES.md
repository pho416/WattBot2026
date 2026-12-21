# One opt-in operand-proof acceptance component

## Changes

- New [operand_verification.py](../../../wattbot/operand_verification.py):
  source-local role ledger for used numeric facts. Preserve value/unit/doc/page/SHA,
  unique numeric span, selected row/header geometry, value-bearing source context,
  explicit alias definitions and linked alphabetic footnotes when present.
- Question roles reuse `scope_selection.requirements`; **ScopeSelector C is not
  run**. Exact identity matching distinguishes generation/model-size tokens;
  explicit version aliases are allowed only without conflicting source definitions.
- Metric checks use the **selected** column/unit, not another column's attractive
  keywords. Explicit source years and requested scenario/boundary families must
  be compatible; missing/mixed cues become unresolved. Legitimate different
  lifecycle boundaries in explicitly requested cross-document comparisons remain
  supported. Broad semantic entailment is marked false.
- Non-cell numbers need an adjacent original unit or remain unresolved; another
  quantity's unit is not a valid association. Explicit negated identifiers/scope
  labels are not positive matches. More complex negation remains unverified.
- Inline-unit prose measurements are not rebound to an earlier unrelated table
  caption. Flat table rows without a trustworthy column/inline-unit association
  stay unresolved. Alphabetic footnote linkage uses original source definitions;
  attached numeric suffixes are **not** normalized by this change.
- [KohakuWattBot](../../../wattbot/kohaku_production.py#L103): explicit Boolean
  `source_operand_verification`, default OFF. Requires controlled A/source-span
  evidence with C OFF; wraps the existing evaluator after its physical checks.
- [refine](../../../wattbot/scientific.py#L335): optional default-false
  `reject_native_fallback`. When opted in, failed proofs cannot silently revert
  to a convenient native answer: typed `missing_evidence` carries original proof
  attempts, binding assessments, recovery trace and native control. No invented
  `is_blank`, no extra proof/LLM retry and no API failure reclassified as science.

Original proof response schema, A retrieval/context, model/decoding, number parser,
Decimal arithmetic, units and citation serialization remain unchanged. Accepted
proofs retain original values/citations; new diagnostics stay internal. Native
fallback behavior remains unchanged when the new flag is OFF.

## Existing source patterns

Reuse WattBot's source-coordinate/row/header proof, TAGOP-inspired exact span/cell
grouping and FinQA-inspired explicit operands/executable expressions. No pretrained
TAGOP/FinQA model was integrated. Previously verified reference revisions/licenses
remain in [ROUND2C mapping](../round2c_evidence_chain_diagnosis/REFERENCE_MECHANISM_MAPPING.md).
No new repository, reranker, semantic critic, parsing stack or weights.

## Important limitations

This verifies explicit source constraints, not complete semantics. Existing role
parsing may not resolve aliases, month-level periods, statistical populations or
complex expressions. Simple positional noncommutative operations are checked;
general nested-program intent is not proven. An unnamed model in q243 remains
subject to the existing semantic proof rather than a new certified identity.

The correct Gao chain still fails the old50.5a numeric token and lacks reliable
flat-table column association. Citation-suffixed row labels can be conservatively
rejected. No data/value/source-specific exception was added to make these pass.

## Preservation and rollback

All experimental flags remain OFF in actual production; original317 checkpoints,
CSV,122-PDF corpus/index, Score.py and ledger bytes verified unchanged. Do not
repin historical acceptance receipts. Source before/after hashes are in
[SOURCE_CHANGE_MANIFEST.json](./SOURCE_CHANGE_MANIFEST.json). Rollback only the new
guard/opt-in wrapper/fallback policy; leave A and historical source artifacts intact.
