# Append-only request-bound amendment 2

The first request-bound correction made q203 fit (130,108 bytes), but full-cohort local preflight then exposed q054, whose unchanged A and B requests serialize to 200,772 and 201,126 bytes. The execution stopped before any new A/B answer call. q054's planner was already successfully archived; no retry was sent.

The internal request ceiling is therefore amended from 160,000 to 256,000 bytes, a bounded infrastructure limit supported by the measured 201,126-byte maximum among the six planner-complete questions and 54,874 bytes of headroom. The independent model-context guard remains active; q054's byte-plus-8,192+4,096 reservation bounds are 213,060 (A) and 213,414 (B), compared with the selected route's 1,048,576-token context. Exact tokens remain unavailable. This byte-derived quantity is a conservative reservation heuristic, not tokenization.

The absolute all-requests-at-the-256KB-guard ceiling is above the run working cap. Therefore this amendment does **not** authorize answer dispatch by itself: the runner now freezes all planner results and exact serialized A/B requests first, sums their per-request worst-case reservations, and dispatches no answer unless that exact remaining schedule fits the current run cap, hard cap, account headroom, and shared headroom. RunBudget still reserves each request immediately before dispatch. Prompt text, question set, evidence, retrieval, model, answer contract, scorer and physical request ceiling do not change.

Protocol SHA-256: `c864d4708a931616c70d8b715472e8b2a6af30b30bd78b3cd03d5a7d354aab24` → first amendment `bf858e60118ee56857713ab46d74aa2ea5c535062e22c53659245cad106508a0` → current amended protocol `05c70fbad5bb6c38e547151ac288d5f216e0365109efd5607338a2c60ec5a27d`.

The request-bound change is separately hash-linked in `PROTOCOL_REVISION_010.json` and `AUTHORIZATION_REVISION_007.json`; earlier files remain unchanged.
