> Moved from `repro/README.md` on 2026-12-21. This folder holds the manifests and receipts of the 2026-11-18 reproducibility checkpoint;
> paths inside them are as they were then (root-level `repro/…`).

# WattBot2026 reproducible research checkpoint

This checkpoint preserves the current Step 01–05 implementation, tests, configurations and selected research evidence on 2026-11-18.

Start with [LOCAL_REPRODUCTION.md](LOCAL_REPRODUCTION.md). Read [REPRODUCIBILITY_STATUS.md](REPRODUCIBILITY_STATUS.md) before interpreting test receipts.

## Reproduction levels

- Level A covers included source, synthetic fixtures, pinned MIT pure helpers and selected deterministic offline checks.
- Level B additionally requires authorized original corpus, parse outputs, native/BM25 indexes and permitted saved-source fixtures.
- Level C additionally requires separately authorized models, provider credentials and budgets, with unresolved Step 05 gates completed before promotion.

The packaging smoke passed three existing deterministic tests on GPU154. Full Step 05 validation remains blocked as recorded in its handoff. Windows/WSL2 setup and fresh dependency installation remain unverified.

Current production Python files and tests were preserved byte-exactly. Preexisting tracked deletions were excluded from staging, so obsolete parent-tree files remain in the published history/tree. [TEST_SELECTION.json](TEST_SELECTION.json) captures the actual current research test set and excludes those absent legacy test files explicitly.

[FILE_ALLOWLIST.json](FILE_ALLOWLIST.json) defines publication paths. [ARTIFACTS_MANIFEST.json](ARTIFACTS_MANIFEST.json) records payload identities. [EXTERNAL_ASSETS.json](EXTERNAL_ASSETS.json) defines restoration requirements. [PUSH_MANIFEST.md](PUSH_MANIFEST.md) records strategy and exclusions.
