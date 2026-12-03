# Evidence-completion candidate (2026-12-03). Not uploaded.

`submission_evidence_completion.csv` (sha256 15a974904b37573d…)

- **Base:** the submitted 0.899 candidate (partial B, `partial_0899_preserved/FINAL_PREDICTIONS.jsonl`). It is unchanged except for 2 abstentions.
- **Changes:**
  - q379: is_blank → 2 (schwartz2019, Figure 2).
  - q412: is_blank → 109 (wpf2026, Figure 4).
- **Validation:** 317 rows in test order, no duplicates or empty values, strict citation grounding, numeric normalization.

## Policy (gold-free, no question IDs; fixed from the exposed calibration before assembly)
Only abstentions in the base can change. A recovered answer replaces a blank if it:
- won the 2-of-3 sample vote (minority samples are never used);
- is non-blank;
- is verified by the type-aware evidence check (`verify_answer`) as direct numeric, computed, visual, or a fully verified list.

| Verified type (exposed precision) | Correct / total |
|---|---|
| Direct numeric | 57/57 |
| Computed | 4/4 |
| Visual | 1/1 |
| List | 3/4 |
| Categorical (excluded) | 18/30 |

## Recovery passes over the 31 abstentions
1. Text: query repair, byte-limit recovery, role-aware admission, source-local recovery. Result: 0 answers.
2. RAFR visual with the API A1-E0 backend (qwen/qwen3.5-9b, same prompt and receipt schema, authenticated by RAFR's unchanged checks). Result: q379.
3. Question-specific API extraction where receipts cached for other questions blocked admission. Result: q412.

## Validation of the visual backend
- **Fidelity vs production receipts:** 12/13 admissions, the same figure in 8/13.
- **Exposed visual-trigger set (n=15):** value accuracy 15/15 → 15/15; one citation-only change (0.9956 → 0.9911).
- **Exposed question-specific extraction:** q434 and q489 correct.

## Cost
- This phase: USD 0.112024 (cap 0.30).
- Campaign total: 0.282686.
- Authorization remaining: 1.457792.
