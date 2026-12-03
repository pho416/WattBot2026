# Adapted SuRe: implementation audit and causal analysis of the q138, q507 and q557 regressions (2026-12-04, USD 0)

Files:
- `audit_replay.py`: offline replay of saved raw responses; writes `REPLAY.json`.
- `test_adapted_selector.py`: 6 focused tests, all pass.
- Per-question traces: `worker_11/q138.json`, `worker_12/q507.json`, `worker_9/q557.json`. Full raw responses are in `worker_*/calls.jsonl`.

## Implementation audit
| Check | Result |
|---|---|
| Decision replay from saved raw responses | 30/30 records, every arm reproduced exactly (0 mismatches) |
| Candidate ID/index alignment after dedupe | pool, texts, summaries and verdicts share one index; frozen pools: texts = pool. Correct |
| Order-swapped ranking remap | f(i,j) has Passage 1 = i and f(j,i) has Passage 1 = j; `rank_vec` maps (1,2)→i, (2,1)→j, same→tie. Test passes |
| Aggregation vs official SuRe | k=2 identical to official `get_final_pred_sure`, exhaustively over messy validity and ranking strings (test). k=3 is the pairwise generalisation (Copeland-style) |
| Tie-breaking | earliest candidate = historical (official: candidate 1). Test passes |
| Response parsing and fallback | official `postprocess_rank` and `error_check_fin`. 4/231 ranking responses were empty (content `N/A`: q011, q055, q083 S3; q215 S2); the official fallback decides from the other order alone. 3 non-exact forms (`Answer: Passage n`, `[Passage 2]`). Validity forms all parse (`Answer: True` counts as True) |
| Cache keys | `kind:sha256(prompt)`, one runner ledger per worker. S2 and S3 prompts differ (different summaries), so the arms cannot share a response |
| Truncation | none on context or summaries; only logs and stored copies of ranking text (80 chars) are truncated. Parsing used the full text |
| Verbatim quotes / provenance | not verified programmatically (S3 relies on the prompt). Audit: 156/186 quoted spans are verbatim in context; most of the 30 misses are punctuation or line-break hyphenation, a few are paraphrases. [ref] tags: 148/150 visible |
| **Boolean / equivalent-value normalisation** | **DEFECT.** The historical answer had passed production `parse_native_answer` (deterministic_v2), e.g. True→1 on True/False questions. Pool candidates and the S3 selection had not |
| **Candidate citation mapping** | **DEFECT (same class).** A non-historical selection used refs taken from the summary without production `validate_and_ground_citations` |

**Fix:** every candidate passes the production normaliser before deduplication, exactly as E5 samples do, and a non-historical selection gets production citation grounding. Prompts unchanged. The fix is in `adapted.py` and is replayed offline in `audit_replay.py`.

## Fixed replay (cached responses only, USD 0)
| Set | S0 | S2 | S3 | S3 wins / regressions |
|---|---|---|---|---|
| Design (20) | 13/20, 0.7175 | 14/20, 0.7617 | **15/20, 0.7992** | q011, q291, q441 / q293 |
| Validation (20) | 20/20, 0.9583 | 18/20, 0.8867 | 17/20, 0.8458 | – / q138, q507, q557 |

All 7 boolean "regressions" plus q151 were this implementation defect.

## The three remaining regressions
### q138 (unit is_blank; gold "electricity generation")
- **Question:** "remaining water footprint … water consumed in producing what?"
- **Candidates:** [0] "electricity generation" (historical; E5 3/3); [1] "electricity" (saved candidate from earlier runs).
- **Summaries:**
  - [0] opens with an echo of the candidate, then quotes morrison2025 and guidi2026 (verbatim). It never quotes the phrase "electricity generation", which occurs 5 times in the context.
  - [1] quotes the same evidence and argues for "electricity", noting that "it does not use the longer exact label".
- **Validity:** True / True (the second response was "Answer: True").
- **Ranking:** order (0,1) → "Passage 2"; order (1,0) → "Passage 1". Both orders choose candidate 1, so the score is [0, 1].
- **Earliest loss:** the summary of the correct candidate does not show its exact phrase in the source. The pairwise judgment then prefers the noun that literally completes "producing ___".
- **Class:** summary information loss + pairwise judgment under a benchmark span convention. Both answers are semantically defensible.

### q507 (gold "data center efficiency")
- **Candidates:** [0] "data center efficiency" (historical; E5 split 3–2 between the two spellings); [1] "datacenter efficiency".
- **Summaries:** both quote mlperfpower2024 verbatim. The context uses "datacenter efficiency" twice and "data center efficiency" once.
- **Validity:** True / True.
- **Ranking:** both orders choose [1], the spelling used in the defining sentence "PUE reflects datacenter efficiency".
- **Earliest loss:** pool construction. Two spellings of the same answer stayed separate candidates, because production normalisation and scorer equivalence do not merge whitespace variants. The scorer treats them as different answers.
- **Class:** serialization / benchmark convention mismatch (equivalent-value gap). This is not a semantic or judgment error.
- **No rule added:** a whitespace-merging rule was not added, because that would be tuning on this question. Production E5 has the same gap: it split 3–2 and happened to win.

### q557 (gold "Raspberry Pi")
- **Candidates:** [0] "Raspberry Pi" (historical; E5 split 3–2); [1] "NVIDIA Jetson Nano with TensorRT".
- **Evidence in context (sobhani2025):**
  - the text states "Raspberry Pi is energy-efficient but lags in speed";
  - Fig. 6 gives inference power (RPi 46.5 W vs NJn TensorRT 52.05 W) and inference time (9.86 s vs 4.08 s).
- **Summary [0]** (conditioned on Raspberry Pi):
  - quotes the power and time rows verbatim and binds the operands correctly;
  - computes energy = power × time: 458 J vs 212 J (TinyBERT), 2044 J vs 453 J (phi-2-orange);
  - concludes that the evidence supports Jetson, not its own candidate;
  - omits the explicit sentence that supports Raspberry Pi.
- **Summary [1]** (conditioned on Jetson): argues against Jetson using the lower power figures and quotes "Raspberry Pi is energy-efficient".
- **Validity:** False / False. Each summary refutes its own candidate, so validity contributes nothing.
- **Ranking:** both orders choose candidate [1].
- **Why Jetson wins:** the ranker follows the content of the passages, not their labels. Passage [0] gives a correct power × time derivation showing Jetson uses less energy, and the question asks about energy.
- **Earliest loss:** candidate-conditioned summarisation of [0] (S3 rule 4, operand derivation) turned the explicit claim into a derived quantity that contradicts the gold.
- **Class:** evidence conflict (explicit author claim vs derived quantity) + summary information loss. The extraction and arithmetic are correct, and so is the mapping. The gold follows the author's qualitative statement, not a power × time computation.

## Conclusion
- One concrete implementation defect existed: candidates and selections skipped production normalisation and citation grounding. It caused 8 of the 11 S3 regressions (all booleans plus q151).
- After the fix:
  - design: S3 15/20 vs 13/20 (+3/−1);
  - validation: S3 17/20 vs 20/20 (0/−3).
- None of the remaining 3 is an implementation defect:
  - q507: equivalent-spelling convention;
  - q138: span convention plus summary loss;
  - q557: author claim vs derived evidence.
- Across both sets: +3 / −4 against S0.
- S3 remains undeployed. The validation set contains no historical errors, so its upside there is zero by construction.
