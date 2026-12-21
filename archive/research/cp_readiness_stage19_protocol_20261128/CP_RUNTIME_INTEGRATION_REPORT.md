# CP runtime consolidation — offline progress and readiness

Status: **partial; Stage 19 remains blocked**. No paid inference, reserved-question inspection, Stage 19 execution, baseline/configuration changes or q057 reservation changes occurred.

## Completed

- `repro/cp_runtime/assembly.py` invokes the existing frozen R_v2 table and child-descent recovery implementation, then existing placement correction. It preserves the passed base request and checks selected recovered/visual material is actually included, source identities are retained, and the 256,000-byte wire guard is not exceeded. It stops rather than silently dropping selected or visual evidence. The offline command `python -m repro.cp_runtime INPUT.json OUTPUT.json` assembles a supplied pre-R-v2 base request and receipts; it does not retrieve or dispatch inference.
- Using only existing exposed artifacts and questions extracted from those requests, `repro/cp_runtime/verify_exposed.py` reproduced **60/60 full canonical CP request SHA-256 values**, using the actual saved base/node/visual receipts and local FTS index. See `CP_ASSEMBLY_EXPOSED_EQUIVALENCE.json`. This proves post-retrieval replay equivalence for those artifacts, not fresh retrieval equivalence.
- An actual fresh synthetic call into the local recovery and placement functions completed offline; its request hash was `4ad29688e4fc400a46e96c2845345e5ee8bab7d2b7883b7d62dd44cf1b79de3f`. No model was called.
- Standalone fail-closed helpers verify a rebuilt effective body before resume and check expected IDs, completed predictions, source receipts and cited source membership before export. These are tested, **not yet wired into Stage 17 or an end-to-end CP runner**. Source membership is not evidence entailment.
- Local inventory hashes selected runtime sources, FTS and native index and identifies visual dependencies in `/tmp`. `CP_RUNTIME_LOCAL_ASSET_INVENTORY.json` is a local inventory, not a distributable complete asset bundle.
- Focused tests: 17 passed (adapter, placement, PRV, existing Stage 17 schema/citation/cache/checkpoint contracts), including synthetic lost visual evidence, wire limit, and duplicate/missing/ungrounded export cases. These tests do not execute actual fresh retrieval or a model.

## Readiness gates

| Gate | Status | Evidence / remaining work |
|---|---|---|
| Frozen post-retrieval CP equivalence | PASS for exposed replay | 60/60 exact hashes; real local synthetic execution. |
| Fresh end-to-end retrieval/planner/CP runtime | BLOCKED | Existing Stage 17 runtime does not call the new adapter or frozen PRV planner repair. Build a single path with identical source/recovery/visual policy and compare fresh exposed cases. The Stage 17 data loader reads the complete input dataset before filtering; it must not be used as-is for zero-touch-safe preparation. |
| Visual fresh path | BLOCKED | Replay uses saved receipts; live V1 production of new observations, portability of /tmp model/runtime and the historical visual-test failure are unresolved. |
| Provenance and evidence limits | PARTIAL | Post-retrieval source IDs and no-drop checks implemented; upstream packing, tokenizer/context limits and actual full-pipeline evidence lineage remain unverified. |
| Checkpoint identity, planner cache isolation | PARTIAL | Standalone checkpoint guard only; no integrated cache-bound fresh runner. Legacy planner cache keys do not establish question/config identity. |
| Submission serialization | PARTIAL | Independent fail-closed validator exists and focused tests pass; it is not wired to the official serializer/export path. Exact official submission round-trip with real complete CP output remains to demonstrate. |
| Reproducibility / assets | BLOCKED | Selected assets fingerprinted; dirty/untracked code and local /tmp environment mean no self-contained portable package or complete dependency/model fingerprint. |
| Budget | BLOCKED | Historical M1-only planning estimate available; live planner/visual/model paths and provider usage are not fully specified. No defensible complete end-to-end budget can yet be established. |

The previously accepted four evidence-displacement exceptions remain scoped to their documented cases. q004 remains unwaived. The CP backbone, PRV + R_v2_tbl fallback, original scorer and historical artifacts remain intact. Previous audit and evaluation protocol remain applicable; no authorization to start Stage 19 is implied.
