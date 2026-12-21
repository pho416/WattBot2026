# Verifier integration: offline validation (zero paid calls; cumulative spend USD 0.912354 unchanged)
Coverage: 59 exposed dev questions. 28 contexts already authenticated; 31 rebuilt locally from saved final planner queries + RAFR cache (no planner/retrieval config change). 57/59 match their recorded request_sha256 and were replayed through E5 -> verifier -> Layer 2 with a cache-only transport. Unverifiable: q264, q410 (rebuilt request identity mismatch; not treated as production contexts, scores unchanged).
Replay fidelity: verifier-off replay equals the recorded production answer and score for 57/57.
Verifier-on: KEEP 53, CORRECT 2 (q029 10->17.4, refs talukder2026+amazon2023 -> amazon2023+li2025b, 0.15->1.0; q052 2.907->2.9, 0.25->1.0), UNRESOLVED 2 (q015, q444; answers preserved, both 1.0). Regressions 0. Extra dispatches 0.
Layer 2: q029's corrected answer yields a new Layer 2 request with no recorded response (not replayable offline; pre-correction Layer 2 output was NOT reused); the offline q029 score uses the verifier's grounded citations. Live, it costs 1 Layer 2 call.
Offline mixed score (NOT a live evaluation): 0.933219 + (0.85 + 0.75)/59 = 0.960338.
Files: REPLAY_RESULTS.json (per-question), replay_offline.py, build_*/ (reconstructed contexts), IN_*.json.
