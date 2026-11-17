# Reproducibility and research status

This checkpoint preserves current source on 2026-11-18. Existing application logic, tests and production configurations received no packaging edits.

| Element | Status |
| --- | --- |
| Source and fixture identity checks | VERIFIED ON GPU154 |
| Python/package metadata and pip freeze | VERIFIED ON GPU154 |
| Conda installed records | Reconstructed from 32 conda-meta records, CLI version UNVERIFIED |
| Safe core imports | VERIFIED ON GPU154, exit 0 |
| MIT helper hashes and existing sibling copies | VERIFIED ON GPU154, exit 0 |
| Packaging smoke | VERIFIED ON GPU154, 3 passed in 0.10s, exit 0 |
| Portable/minimal dependency installation | NOT YET VERIFIED |
| Windows 11/WSL2 runtime | NOT YET VERIFIED |
| Original PDF/native.db rehash | UNVERIFIED during packaging |
| Full corpus/index reproduction | REQUIRES EXTERNAL ASSETS |
| Live model inference/accuracy | Requires separate authorization, UNMEASURED |

Step 01 typed requirements exist with live semantic planning unmeasured. Step 02 has historical deterministic source-grounded tests. Step 03 remains PARTIAL.

Step 04 retains its reported offline PASS with 142 focused tests and 765 full passes/six skips. Step 05 subsequently changed shared matchers. Those changes still require the pending full regression. Packaging does not refresh scientific acceptance.

Step 05 remains BLOCKED_BY_NFS_IO. Its historical record reports 41 adversarial passes, 0/20 false-supported negative fixtures and 1/7 unresolved positive fixtures. Operational/replay/canonical/ablation/full-regression gates remain pending. The pending replay-integrity tests are included unchanged and may fail.

Step 06 remains NOT STARTED. Live semantic accuracy and Citation F1 improvement remain UNMEASURED. Source preservation does not supply licensed external assets or complete the research program.

A normal fast-forward update of private main is preferred if the remote still matches the verified parent. A separate temporary index isolates checkpoint creation. Original local HEAD/worktree/index are retained. Preexisting deleted tracked files remain inherited. TEST_SELECTION.json captures the active on-disk research test set.

The final commit is verified against GitHub's remote ref/tree and reported by the publication operation. A post-publication local receipt can record the resulting SHA without a self-referential commit-hash requirement.
