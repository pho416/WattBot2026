# WattBot research inventory

Storage consolidation audit, 2026-11-26. Existing research artifacts and active paths were retained; no historical experiment directory, scorer result, prediction, request, or budget ledger was removed or recompressed. The external migration ZIP was removed after all 11,056 extracted files matched its entry sizes and CRCs; the extracted `WattBot2026_GPU154_Update/` remains.

| Stage / objective | Decision and primary retained artifacts | Reproduction |
| --- | --- | --- |
| Stage 8: hybrid retrieval and native baseline | `stage8d_hybrid_evidence/offline_run_20261121_v13/OFFLINE_ABLATION_RESULTS.md`, `stage8f_validation_closure/FINAL_DECISION.md` | Keep authenticated index, source receipts, context builders, and configs. |
| Stage 9: answer contracts and native comparison | `stage9_answer_contract_repair/FINAL_DECISION.md`; `stage9_b_bd_bf_native/stage9_b_bd_bf_253cc83f_666bd47f/OFFICIAL_SCORES.json` | Keep frozen manifests, request bodies, scorer, model route and budget ledgers. |
| Stage 10–11: source and figure evidence | `stage10a_mechanism_selection/final_replay/FINAL_MECHANISM_DECISION.md`; `stage10b1_vector_generalization/`; `stage11a_bd_c2_native/` | Keep source hashes, authenticated corpus, and opt-in evidence builders. |
| Stage 12: C2 and scoped figure ties | `stage12_evidence_recovery/stage12_20261124/IMPLEMENTATION_DECISIONS.md` and `NATIVE_EVALUATION_READINESS.md` | Preserve native builder, question requirements, scorer, references. |
| Stage 13 / native20: retrieval and geometry | `stage13_table_raster_research/stage13_20261124/IMPLEMENTATION_DECISIONS.md`; `native20_eval/native20c_9a3eef17_3f534b73/NATIVE20_RESULTS.md`, `OFFICIAL_SCORES.json` | BD_C2_V is experimental; preserve archived requests, responses, planner, index and scoring. |
| Stage 14: visual model validity, fusion and evidence | `stage14_raster_visual_understanding/validity_audit_20261125/FINAL_VALIDITY_DECISION.md`; `fusion_20261125/RESULTS_AND_RECOMMENDATION.md`; `evidence_reasoning_20261126/H1_AND_STAGE15_HANDOFF.md`; `structural_first_20261126/STATUS.md` | Qwen FP16 no thinking; preserve exposed holdouts and separate untouched validation. Specialists are experimental. |
| Stage 15 | `../../repro/stage15/` and any Stage 15 output directories | Preserve native request comparison inputs and separately authorized budget; no cleanup calls were charged. |

Compressed artifacts: none newly compressed. Removed research categories: none; index snapshots and model caches remain because dependencies and writable SQLite semantics were not sufficiently established. Future cleanup should inspect exact runner references before changing them.
