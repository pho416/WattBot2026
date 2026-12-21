# Next decision

Canonical implementation and offline readiness gates PASS: 522 tests; two zero-cost CLI dry-runs; all 317 schema/input/checkpoint/source contracts and preservation hashes verified. Reusable main-project guide: [configs/inference/README.md](../../../configs/inference/README.md).

**Do not authorize full inference yet.** The next paid validation is the already prepared q222/q243/q133 end-to-end smoke, explicitly exposed diagnostics rather than independent validation. It requires a NEW authorization: at most 12 physical requests, $0.28 working, $0.05 reserve, $0.33 total. No spending is granted by its disabled template.

A future full candidate invocation uses the identical canonical runner and matching source/profile/index digest. It requires a successful real E2E smoke receipt, fresh authenticated credit/route/liability checks and a NEW run-specific authorization. Worst-case bound: 1,268 physical requests; $28.960227328 reserved inference cost; $28.97 working plus $0.05 reserve = $29.02 total. The last verified balance cannot cover this strict quota. Actual spend may be much lower, but the proof-head pilot is not a full end-to-end worst-case funding estimate.

No production flags were activated, no new allocation ledger was initialized, and all historical artifacts remain unchanged. Exact commands, resume semantics and cost derivation: [RUN_PREPARATION.md](./RUN_PREPARATION.md).
