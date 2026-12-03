# Predeclared design, limits and acceptance criteria (written before any new scoring or dispatch)

**Cohort (frozen):** q009, q176, q052, q183, q150, q025 (q025 = strong-baseline regression control). All six are exposed, parse under the strict segmented parser, and were never evaluated downstream with Qwen-v2. q029/q004 remain separate development-screen results and are not re-evaluated; q057 (reserved liability) is excluded.

**Scoring:** unchanged Qwen3-VL-Reranker-2B snapshot 4bd860ac…, frozen generic instruction, whole-block (block + its following separator) scoring, 4 CPU threads, one resident model per process, incremental persistence. 447 main blocks total; 17 valid cached scores reused by exact question+evidence hash; 430 new inputs. Limits: at most 447 inputs, 4 h wall time, 24 GiB per process. Unscored blocks are never promoted. Policy: frozen selective_promotion_policy_v2 (threshold score > 0, stable partition to front of main region), unmodified.

**Integrity gates (hard):** exact original hash match, evidence multiset/multiplicity, fixed regions, fixed separators, default-off equivalence, score binding, no fail-closed on any cohort question. Dependency closure is unverified and is reported as a limitation; it is not tested here.

**Native evaluation design:** 3 fresh interleaved A/B pairs per question (A frozen CP, B Qwen-v2), max 36 calls, identical config. Questions whose reordered request is byte-identical to the original are not dispatched (they would be unchanged, shared); this reduces calls and is recorded.

**Acceptance criteria (official Score.py, new cohort only, q029/q004 reported separately):**
1. Mean official score of B exceeds A (positive).
2. Positive answer-correctness improvement (net matched answer flips positive) on at least two distinct questions.
3. No material regression on the control q025: mean official score drop no more than 0.05, and no negative answer flip in a majority (>=2 of 3) of its pairs.
4. False abstentions in B not greater than in A.
5. No material citation degradation: mean citation F1 of B not lower than A by more than 0.05.
6. All structural integrity checks pass.
Passing all six is a necessary, not sufficient, condition for considering a separate evaluation under unchanged Exact Adaptive E5; it does not authorize production promotion. Failing criterion 3 or 4 or 5 is REJECT-leaning; otherwise inconclusive results are HOLD.
