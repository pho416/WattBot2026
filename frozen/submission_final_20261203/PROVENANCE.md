# Final candidate (2026-12-03). Not uploaded.

`submission_final.csv`, sha256 `d7673bcdd9ffc447…` (full hash in `CHANGES.json`). Reproduce with `assemble.py` (no paid calls).

## Lineage
1. **0.899 submission** (partial B, sha `dfa69a78e3b65f4d`). Preserved.
2. **Two-answer visual-recovery candidate** (`submission_evidence_completion_20261203`, sha `15a974904b37573d`):
   - q379: is_blank → 2;
   - q412: is_blank → 109.
   - Both come from receipts extracted for their own question, and their figure binding was checked: q379 reads series "Both", ACL 2018 = 2; q412 reads Municipally Owned Utility, 2005 = $109 in 2025 dollars.
3. **This candidate:** (2) plus one gold-independent serialization rule applied to every row (`assemble.py`):
   - Rule: when the requested unit is a measurement unit and `answer_value` is `<comparator><number>`, write the bare number.
   - q077: `>10000` → `10000` (round trips).
   - q495: `>600` → `600` (Watts).
   - Basis:
     - all 119 exposed gold numeric answers are bare numbers;
     - for example, the source says "more than 365 million gallons" and gold is 365;
     - the official scorer compares a comparator-prefixed value as text, so it can never match a numeric gold value.
   - No other field and no other row changed (asserted).

## Validation
- 317 rows in `test_Q.csv` order, no duplicates, no empty `answer_value` or `ref_id`.
- The diff from the base candidate is exactly the two `answer_value` cells listed above.

## Visual cache audit (zero cost)
- **Cross-question receipt reuse** (historical cache keyed by document and page): 4 records saw a receipt made for another question.
  - q195, q346, q373: wu2021a Figure 2, made for training question q504. Their answers come from text: q195's 20× is stated in text, and q346 and q373 cite other sources. No answer changes.
  - q263: blank. It had already received question-specific fresh extractions; still blank.
- **Code fix** (sprint commit): `a1e0_api.make_provider` reuses a historical receipt only when its prompt hash matches the current question.
- **Figure misreads in admitted receipts:** q111 and q158 (PUE read as 0.5), q121 (gallium 11%), q229 (series). None is used by its final answer, which is text-derived.
- **Not re-extracted:** 59 answered questions whose live visual extraction failed at run time (no GPU). On the exposed visual-trigger set, API visual changed no value (15/15 → 15/15), and there is no gold-free criterion for changing answered rows.

## Not changed (no gold-independent correction)
- Range vs scalar form (q045 type) and multi-item list form (q432 type): gold conventions are inconsistent (`(a,b)` vs "a and b").
- Span length (q291, q441, q293 type).
- Verifier overrides (q070, q080, q481): an existing, already-evaluated production intervention.

## Budget
- This phase: USD 0 (no paid calls).
- Campaign spend since the 1.740478 authorization: 0.782719 (round 1 0.170662, phase 2 0.269215, model comparison 0.342842).
- Remaining: **0.957759**.

## Preserved and unchanged
- 0.899: `dfa69a78e3b65f4d`.
- 0.897: `91cca9eea975af05`.
- Two-answer visual-recovery candidate: `15a974904b37573d`.
