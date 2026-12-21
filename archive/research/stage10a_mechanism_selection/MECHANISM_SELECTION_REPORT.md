# Stage 10A final mechanism selection — blocked pending matched controls

**Status: `STAGE10A_MECHANISM_BLOCKED`**

## Decision

Provisional decision: **`INSUFFICIENT_EVIDENCE`**. Stage 10A C2 is source-authenticated and its current frozen output reproduces the two detailed recoveries, but this gate requires matched N and K runs through the exact serialized prompt pipeline. Those runs are not available. Do not accept a final mechanism or authorize native evaluation on this record.

## Integrity reconciliation

The repository was at commit `9969ad9bda5799c48049e899d2866ca1cab6e523` with one listed Git worktree and pre-existing working-tree edits. No Python/PythonW writer process was visible; this does not establish whether another editor/Codex session exists. No shared input was edited. Current Stage 10A implementation hashes match its completion receipt exactly; all current Stage 10A report/data hashes also match. We reconstructed all **24/24 C0 serialized request bodies** from the archived wire request artifacts and matched their hashes to the current Stage 10A baseline hashes. Its receipt records 24 prompts, two selected spans, 0 provider calls, 0 label reads, 24/24 exact prompt prefix/tail preservation, and five focused tests passing. The focused test suite was rerun here: **5 passed**.

The parallel audit snapshot was an earlier generated output revision. Its implementation hashes match the final implementation, but the current Stage 10A recovered request hashes differ from the parallel audit for `q244`, `q286`, `q478`, and `q568`; the other 20 match. The four mismatched rows are excluded from fair comparisons. Historical receipts were left unchanged. Current source and code hashes are frozen in `FROZEN_IMPLEMENTATION_RECEIPT.json`.

## Verified evidence findings

- **q516:** C0 prompt lacks GreenServ physical page 8 box 15, whose authenticated text contains the result comparison. The source span is in the current index corpus as a page-8 chunk and BM25 retrieves that chunk at rank 44 for planner query 1, but the frozen baseline prompt does not serialize it. Current C2 appends the original span verbatim (1,122 request bytes); its output request hash matches the historical C2 row. Historical page-parent C1 added 9,881 bytes and did not recover the fact. Direct candidate-neighbor recovery is plausible, but is not measured through the frozen serializer.
- **q482:** C0 contains 30,000 H100 GPU-hours but lacks the 96-H100 count and its study scope. The authenticated source span is Shen physical page 6 box 3. A same-document indexed chunk containing the 96-H100 passage is retrieved at BM25 rank 116 for planner query 2: it is absent at K=80 and present at K=120. That is candidate discovery only. It was not in the baseline prompt, and no result shows it passes the unchanged selector/packer at K=120. Nearby-span expansion from the visible p.2 passage cannot bridge to p.6. Current C2 appends the original source span (1,276 bytes); its request hash matches historical C2. Historical page-parent C1 added 1,996 bytes and did not recover the operand.
- **q565:** OCR/context does not expose verified bar geometry. Neither more text neighbors, deeper BM25 text retrieval, nor C2 establishes the exact chart value. Treat as upstream visual/figure extraction.
- **q220:** Preserve as an evidence-complete abstention control. Its issue is reasoning/proof policy rather than retrieval.

## Control measurements and limits

`SIMPLE_CONTROL_COMPARISON.csv` distinguishes current C0/C2 outputs, the requested N policy (not yet serialized), and K candidate discovery at K=80/100/120. `COST_AND_LATENCY_COMPARISON.csv` reports Stage 10A's measured 2,398 added bytes and 19.552267 seconds local construction time, plus the BM25 workload. The BM25-only workload covered 72 genuine planner queries, three repetitions at each K: summed median CPU time was approximately 0.35 seconds at each depth; candidate return volume rose from 5,760 at K80 to 7,200 at K100 and 8,640 at K120. These are retrieval-only values; process peak memory and serialized prompt changes were not measured. Byte counts are not token counts.

The historical all-24 page-parent comparison is not a substitute for N and its C2 artifacts have the four-row snapshot mismatch described above. It found q516/q482 recovery failures and zero baseline displacement, but is labeled historical. Evidence completeness is not verified for all 24: the earlier audit independently reviewed only four diagnostic/control cases and explicitly left physical-page verification for the other 20 pending. No full-24 CompleteEvidenceRate is claimed.

## Code and source locations

Stage 10A selection/serialization logic is in `wattbot/stage10a_evidence_recovery.py` (`select_recovery_spans`, authenticated span loading, and bounded insertion); the 24-request replay is in `repro/stage10a/run_offline.py`; receipt/report assertions are in `repro/stage10a/write_reports.py`. Generic query concept gates exist, but a static search found no q516/q482 identifiers in the selector or runner. The report writer contains diagnostic assertions for those two known source cases; these are validation/reporting code, not candidate-selection branches. The original retrieval depth API is `wattbot/retrieval.py` / `wattbot/sparse.py`, whose `HybridSearch` default depth is 80. Source references: GreenServ physical PDF p.8 box15; Shen physical PDF p.2 for the training compute figure and p.6 box3 for cluster scope; Xia et al. physical PDF p.5 Fig.5 for q565.

## Criteria assessment

| Criterion | Finding |
|---|---|
| Provenance fidelity | C2 additions are original authenticated spans with source hashes/page/bbox; focused provenance tests pass. |
| Baseline preservation | Current C2 prompt prefix/tail preserved 24/24. N/K serializer retention is unmeasured. |
| Required evidence recovered | C2 recovers q516 and q482; q565 remains unrecovered. N and K prompt-level benefit is unknown. |
| Context/retrieval cost | C2 growth and construction time measured. K candidate workload measured; token cost and packer cost unknown. |
| No answer leakage | Stage 10A receipt says zero label reads; BM25 builders use frozen planner queries only. |
| Determinism | C2 tests include bounded deterministic append; no repeated N/K prompt replay available. |
| Reproducibility | Five Stage 10A focused tests pass; exact BD builder/packer receipt and tests are missing. |

## What can be concluded

Simple page-parent expansion was insufficient on the historical q516/q482 comparisons. q516 may be solvable by a candidate-neighbor policy because its indexed source chunk exists and is retrieved under one frozen query. q482 requires cross-page, same-paper scope-aware completion, or a K+unchanged-packer pathway that demonstrably serializes the p.6 passage. Current evidence cannot choose between those routes. Do not expand Stage 10A beyond its current opt-in mechanism until N/K are measured.

The final go/no-go requires: (1) an immutable receipt and deterministic replay entry point for the campaign BD candidate-to-request builder; (2) current-snapshot N and K runs for all 24 with matched hard guards and source-span logs; (3) resolve the four old/current C2 prompt hash differences; (4) complete independent evidence requirements for all 24. Until then, mechanism selection and native evaluation are blocked.

Offline evidence availability does not measure answer accuracy, Official Score, citation quality, or hidden-test generalization.
