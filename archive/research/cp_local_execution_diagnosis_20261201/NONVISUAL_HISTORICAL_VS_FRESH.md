# Fresh vs historical, nonvisual cohort (zero paid calls; compares saved fresh receipts to REQUEST_LINEAGE_59Q.json)
| qid | base hash vs historical | final CP request hash vs historical cp_unpinned | classification |
|---|---|---|---|
| q189 | match | MATCH | exact fresh reproduction |
| q176 | match | MATCH | exact fresh reproduction |
| q029 | match | MATCH | exact fresh reproduction |
| q061 | match (fdecc131) | differs | recovery picks 1 of 2 nodes differently (iea2025:sec240:p357 same; li2025b:sec4:p15:s128 hist vs ebert2024:sec3:p3:s112 fresh). Historical node IDs were not recorded on the B5 fixture -> missing historical metadata (same class as q015). |
| q156 | differs (P_rebuilt branch) | differs | prv_planner receipt shows p1_cache_miss=true: the fixture lacked the P1 repaired-query candidate, so the guarded repair used deterministic_clause_fallback instead of the historical eligible_p1_receipt_guarded. Input/fixture omission, not a runtime defect. Recovery also differs downstream. |
| q015 | match | differs | historical empty visible-ID list (see Q015_*). |
q156 null hash: previsual_request_sha256 is None for all five because the diagnostic harness read a field the receipt never carries; the real values are receipt.final_request_sha256 (post-CP assembly, empty visual fixture). Harness bug, not a build failure.
q410 (visual) not yet compared.
