# Regression checks

- Focused Stage 10A suite rerun in the pinned project environment: **5 passed**.
- Audit artifact integrity suite: **4 passed**; combined pinned-environment run: **9 passed**.
- Current Stage 10A implementation hashes exactly match its completion receipt. Current report/data hashes also match that receipt.
- Current C2 recovered request hashes match the previous parallel-audit C2 rows for **20/24** questions; mismatches are `q244`, `q286`, `q478`, and `q568`. Those four prior comparisons are excluded.
- Current C2 itself records **24/24 exact baseline prompt prefix and frozen answer-contract tail preservation**, zero provider calls, and two selected source spans. This verifies prompt preservation, not all-question evidence completeness.
- The previous parallel audit reports zero baseline prompt displacement under its historical C1 and C2 builders, but its four-row C2 mismatch means that global comparison is not accepted as a current matched regression result.
- The historical C1 page-parent policy failed to recover q516 and q482 with 10,000 added bytes; q516 added 9,881 bytes and q482 added 1,996 bytes. It is not the requested direct-candidate-neighbor policy.
- No N or K output has been fed through an authenticated, frozen downstream serializer/packer. Therefore baseline retention, displacement, irrelevant/duplicate additions, final request hash, and regressions for those controls are **not measured**.
- `q220` is retained as a reasoning/proof-policy control; q565 remains a separate figure-geometry case.
- No thresholds were tuned against development labels; no labels were read by the control code.

Exact input and implementation hashes are in `FROZEN_IMPLEMENTATION_RECEIPT.json`.
