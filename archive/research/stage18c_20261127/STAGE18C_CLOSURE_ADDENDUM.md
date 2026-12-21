# Stage 18C — Closure Addendum (Pre-18D Verification)

1. **`q469` `#1 -> #24` Rank Verification:** Both `#1` and `#24` are at the identical `aggregate_cross_query_rrf` execution stage. Under `B0_baseline_F1`, `wattgpu2026:sec1:p1:s22` had `rrf_rank=8` in Q0 and `rrf_rank=16` in Q2 (`agg_score=0.027864`, `agg_rank=1`). Under `T3b_kind_guard_tbl2`, top-14 RRF was preserved (`Q0` kept `rrf_rank=8`), but `T3b` promoted 2 table nodes into slots 15–16 of Q2 (`jegham2025:sec17:p22`, `hankendi2026:sec11:p17`), displacing `s22`'s Q2 rank-16 hit and dropping it to a 1-query match (`agg_score=0.014706`, `agg_rank=24`).
2. **Combined `T1_depth192 + R1-B + R1-C` Through Actual Packer V2 (77q Gate):**
   - `B0_PackerV2`: `docRec=0.9651`, `grpRec=0.7091 (34/49)`, `meanBytes=12,737`, `offGold=11.08`, `q469=PASS`.
   - `T1_depth192_PackerV2`: `docRec=0.9767`, `grpRec=0.7455 (36/49)`, `meanBytes=12,210`, `offGold=11.06`, `q469=PASS`.
   - `T1_depth192_R1B_PackerV2` (+ `R1-C` verified 3/3 neg controls): **`docRec=0.9884 (+0.0233)`**, **`grpRec=0.7455 (36/49, +2 judged Qs)`**, `meanBytes=13,820` (<20KB cap), **`offGold=11.01 (-0.07)`**, **`q469=PASS`**.
3. **Evidence-Unit Fairness (Dense/Table Truncation Audit):**
   - Under `B0_PackerV2`, byte-budget omissions disproportionately hit `paragraph` (`37/416 = 8.9%`) and `table_structural` (`8/160 = 5.0%`) nodes vs `sentence` nodes (`39/2,383 = 1.6%`) — a 3×–5.5× byte-truncation penalty on long paragraphs/tables. Under `T1_depth192_R1B_PackerV2`, table byte-budget omissions fell (`8 -> 1`) while stitched sentences rose slightly (`39 -> 48`), staying well within the 20KB cap.
4. **Preserved Open Items:** Canonical Packer V2 stays active; Evidence Bundle Selection stays opt-in/shadow; `q009`, `q057`, `q138`, and `q221` remain explicitly tracked.
