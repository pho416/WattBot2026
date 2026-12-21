# Targeted evidence completion for B (2026-12-02/03)

No paid calls beyond this campaign. Frozen A, B and C are unchanged. The 0.899 and 0.897 submissions are unchanged.

## Diagnosis (zero cost, 315 full-B test records)
- 261 records had new documents in context, but only 1 answer cited one.
- 28 B abstentions; 31 abstentions in the submissions (both candidates have the same set).
- 10 builder byte-limit failures and 12 records with no new evidence.
- Visual (RAFR + cached A1-E0): 13 questions admit a figure on the enriched context, all already admitted on the original A context. No question gains a visual admission from new documents. 11 questions have new, uncached figure candidates.

## Live visual recovery
- Live A1-E0 (Qwen3.5-9B, fp16, about 19 GB) needs 2 idle GPUs. Only one 11 GB GPU is idle; the rest are used by other users.
- A single-GPU CPU-offload port (`repro/cp_runtime/a1e0_single_gpu.py`) ran out of memory after about 20 minutes on one figure.
- Status: blocked by resources. Cached receipts only.

## Exposed evaluation (allowlist gold, n=20, recovery forced on every question)
- Unconditional recovered answers: official 0.830 -> 0.791, value accuracy 16 -> 15. Regressions: q045 ([365,1825]) and q083 (12.4 -> 12.5).
- Value + unit support check: supported numeric answers 11/11 correct, supported categorical 0/4, unsupported 4/5 correct. The check cannot be used to override answers.
- On the 15 exposed visual-trigger questions, A is already 15/15 correct, so there is no upside on non-blank answers.
- Frozen acceptance rule (abstentions only; numeric; value + unit in a cited block that passes the precision gate): 8/8 correct on exposed.

## Test deployment (31 abstentions)
Steps applied: requirement-targeted query repair, byte-limit recovery (q062 and q304 now build), role-aware admission, source-local recovery on new sources (15 applied), cached visual (q263 enriched).

- Result: 31/31 still abstain.
- Only q305 (0.0055) and q411 (133) produced a single non-blank sample, and the 2-of-3 quorum rejected both.
- Candidate = base, unchanged.

Cost: 0.170662 USD (exposed 0.074310 incl. smoke; test 0.096352). Authorization remaining: 1.569816.
