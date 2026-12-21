# Conditional Live P1 Repair: six-question paired pilot (2026-12-01)
Scope: P1 generation + local context construction only. No P0 regenerated (authenticated recorded failures replayed), no M1, no answer scoring. Gold was used only offline, to score evidence. Code at f2d237d/dc08bd7; the guard, prompts, retrieval, packing, recovery and visual stages were untouched.

## Execution
- Exactly 6 live P1 calls (q221 q056 q324 q415 q529 q191), each a NEW live response (execution_source=live_p1_candidate; 0 historical receipt reuse, 0 retries). All finish_reason=stop, status success, 0 reasoning tokens, 12-41 completion tokens, served by the pinned Wafer route.
- Guard: 6/6 candidate sets fully accepted (0 rejections, 0 leakage flags); P1 added 1-3 queries each (q324's candidate repeats "770 million", a number already in the question, which the guard allows).
- Spend: USD 0.000093412 (per call 0.000008376-0.000023236); cumulative committed USD 0.816917037; headroom 0.183083; 0 unresolved reservations; max outstanding reservation 0.037876736.
- Persisted: raw P1 responses and usage in `pilot_run/mock_responses.json`, ledger `PILOT_EXECUTION_LEDGER.json`, per-question receipts `pilot_<qid>.json`, arm contexts `build_IN_<qid>_{A,B,H}/`, `PILOT_EVAL2.json`.

## Paired results, same recorded P0 failure (A deterministic fallback vs B live P1 + guard; H historical reference only)
| qid | gold-source recall A/B/H | required evidence in context A / B / H | context bytes A -> B | gold-ref blocks A -> B | distractor blocks added (non-gold, no hit) |
|---|---|---|---|---|---|
| q221 | 0.5 / **1.0** / 1.0 | A: neither operand. **B: luccioni2025c Appendix Table BLOOM 520 MWh AND gao2025 table BLOOM 433.2 MWh (both operands for 86.8)**. H: 520 only | 72,338 -> 151,273 (+109%) | recovered | 27 of 51 added |
| q056 | 1.0 / 1.0 / 1.0 | tokenpowerbench2025 quote "GPU-, node-, and system-level" absent in A and B, present in H | 141,434 -> 153,756 | 26 -> 28 | 34 of 39 |
| q324 | 1.0 / 1.0 / 1.0 | "770 million people" present in A and B | 135,708 -> 113,206 | wu2021b blocks 14 -> 7 (7 displaced, evidence sentence kept) | 36 of 36 |
| q415 | 1.0 / 1.0 / 1.0 | "75 MW" present in both | 116,078 -> 141,869 | +13 gold blocks, 4 removed | 25 of 39 |
| q529 | 1.0 / 1.0 / 1.0 | key sentence present in both (span 0.75 both) | 113,648 -> 192,038 (+69%) | 2 added, 1 removed | 65 of 67 |
| q191 | 1.0 / 1.0 | Markey sentence present in both | 84,866 -> 78,299 | ebert2024 21 -> 20 | 9 of 10 |
Query decomposition (gold-blind structure): A keeps the verbatim question plus truncated clause fragments (11-12 tokens, mutual Jaccard 0.8-0.9: near-duplicates). B adds 2-3 short keyword queries (5-9 tokens, Jaccard 0.08-0.69) that name the entities and the unit. Both cover all question terms (A trivially through the verbatim question). H's plans cover fewer question terms (0.54-0.82) yet its contexts were the best for q221/q056, so lexical coverage alone does not predict evidence recovery.

## What the measurements do and do not show
- **q221 recovers the specific evidence**, not just the source: both operand rows needed for the subtraction appear (B even adds the gao2025 433.2 row that the historical H context lacked). Retrieved context changed substantially (+87 KB).
- **q056 is not recovered by P1** (the needed quote present in H is absent in A and B).
- **No coverage regression** on any question (source recall and key evidence equal or better in B); 4 of 6 were already adequate in A, so a benefit cannot appear there.
- **Costs of B:** larger contexts (up to +109%, median +20%) and many added non-gold blocks (distractors), and displacement of some gold-source blocks (q324: 7 removed). The effect of that on M1 is unmeasured; no answer-quality claim is made.
- Automated operand/span checks have artifacts (e.g. "176" from BLOOM 176B and "3.4" from "Section 3.4" counted as operands; qualifier windows produce false negatives); the findings above were verified directly in the context text. n=6, 1 clear improvement, 1 unrecovered, 4 non-informative.

## Decision: **GO, limited** (not a broad rollout)
Evidence: the intended failure (q221) is fixed at the evidence level for USD 0.0000177; the other five show no evidence loss; the guard behaved as designed; cost is negligible. Next, bounded step (needs your authorization, NOT run): a paired M1 answer evaluation of arm B on the same six questions. Arm A's answers already exist from the 59-question run (same contexts), so only B needs inference: ~3-5 M1 samples per question at about USD 0.0006-0.003 each, estimate USD 0.02-0.04 total; per-call reservation USD 0.041844736, strictly sequential; headroom USD 0.183. Pre-registered STOP triggers: any question whose B answer is wrong where A's was right, or B-contexts that exceed the wire limit. Then, only if clean, extend to every repair-eligible question (about 15 per 59).
