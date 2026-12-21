# Source-bound proof integration audit

Current offline acceptance on 2026-11-18 is `STEP 04 PASS — OFFLINE SOURCE-BOUND PROOF INTEGRATION VERIFIED; LIVE ACCURACY UNMEASURED`.

## Trust and source reconciliation

The consumer requires typed Step 01 contracts and nested Step 02 rows, chains and anchors. Exact question/unit hashes and complete requirement membership are checked. The existing Step 02 _build_chains function reconstructs required membership, directed edges and bridge identities. Supported rows also require successful processing and explicit/grounded support states. Contradictions, candidate identities, unavailable semantics and missing bridge members retain their diagnostic outcomes.

Every mapped anchor binds the native evidence ID, actual proof packet ID, document, chunk/node, page, source kind, original document SHA-256, exact text, source spans and Unicode codepoint quote. The view retains supplied section/hierarchy information. Legacy native_packets discards section metadata during its existing conversion. Supplied actual packet metadata must agree with the typed anchor. Character coordinates refer to packet text. Lines come from scientific.source_lines, including CR and Unicode separators.

Distinct native nodes with equal text can be collapsed by native_packets. Anchors pointing at an absent node are omitted. Duplicate actual proof IDs suppress optional navigation. Table contexts are recomputed with the existing Step 02 table binding function and checked against original row/header/value/caption/footnote coordinates. The existing proof table validator and candidate operand guard still govern accepted facts.

## Mutable objects and proof attempts

ProofNavigationView retains bounded evidence references and immutable packet/group digests. Mutating nested table metadata, caption, source text, section or anchor context after view preparation invalidates the prepared mapping. Actual packet replacement is reconciled again for every proof prompt. The evaluator also checks that its actual packet list matches the list bound at prompt construction.

A changed second-attempt packet can remove a formerly admitted recovered source when the supported chain becomes unmappable. The shared prompt/evaluator list reflects that removal. plain_source_control conservatively bypasses an earlier diagnostic replay whose packet is absent from the final list.

## Recovery admission

A complete typed report must match the original question, requirements, coverage and packet IDs. Counts, actual source character totals, node uniqueness, operation bounds, successful status and per-round source provenance are checked. NO_COVERAGE_PROGRESS material is excluded. Required recovered packets must match the loaded corpus document SHA-256 and belong to a supported mapped chain. Whole packets enter both original_sources and the actual evaluator list.

[current_recovered_verifier.json](test_receipts/current_recovered_verifier.json) captures the real evaluate_source_bound arguments and accepted bridge fact. Its original quote is “Benchmark X evaluates Model A.” The final citation IDs are model-paper and study-paper. The test removes study-paper from evaluator inputs and observes rejection of the same source-bound proof. [current_wrong_source_verifier.json](test_receipts/current_wrong_source_verifier.json) records rejection of a navigation-section citation on both attempts.

## OFF behavior and request limits

All four current mode system, user and normalized-request hashes match their historical fixture hashes exactly. Baseline also equals the existing source_prompt output. Request count, source membership, evaluator inputs, fallback and citation serialization have current capture evidence in [current_off_invariance.json](test_receipts/current_off_invariance.json).

The actual 8192-byte navigation and 512000-byte normalized-request boundaries have exact and one-byte-excess tests. Packet/recovery caps, whole-group omission and existing two-attempt/fallback/operand restrictions passed the final regression.

## Integrity and limitations

The session-start manifest covers 147 source/configuration/report files. The five changed existing files and one new test file are recorded with hashes and a source diff. The 167-file protected check reports zero changes. Large PDFs and native.db use size and nanosecond-mtime comparison to bound NFS I/O. Small manifests, the scorer, submission file and sampled historical reports/receipts use SHA-256. The Step 01–03 report hashes match their session-start hashes.

The pinned KohakuRAG revision remains f3d27c8d24616b75508795766355632640979e5b. Its working tree reports no tracked changes. The reference resolves to outputs/research/linux_migration_20261115/upstream/kohaku.

These results establish offline source-bound integration behavior on injected and permitted replay inputs. General semantic inference and live answer accuracy remain unmeasured. The existing verifier explicitly retains model-assessed semantic scope selection. Step 03 remains PARTIAL. [current_worktree_preservation.json](test_receipts/current_worktree_preservation.json) records the integrity method and worktree state.

## Preserved historical record from 2026-11-17

# Source-bound proof integration audit

## Trust and packet identity

`prepare_view` accepts a valid typed question/unit-hash contract, typed coverage with matching hash and successful processing, and verified original `KohakuEvidence`. Supported chain members need `SUPPORTED / SUCCESS`, an explicit or grounded support state, exact source anchors, exact entity identity, directed relation edges, and successful required source-role rows. A conflicting row or contradictory anchor suppresses positive navigation. Candidate, unresolved, unassessed and technical rows are not promoted.

Step 2 retains native node identities. Legacy `scientific.native_packets` may collapse distinct same-text nodes and gives the final proof packet IDs. Every anchor therefore reconciles against the **actual** attempt packet list using packet ID, node/chunk ID, document, page, source SHA-256, source kind, text, exact Unicode codepoint quote offsets, section path and hierarchy. A missing or collapsed node is omitted; it is never mapped by nearby text. Codepoint start/end become inclusive one-based lines using original packet newlines. Shared anchors have one SHA-256 ID in `source_anchors`; chains reference it by `anchor_ids`. Navigation has no citable source text of its own.

Recovered evidence is accepted only from the controller's typed `EvidenceGapRecoveryReport` with matching initial/final bindings, unique recovered IDs, successful execution and complete operation/request counts. The existing 24 recovered-node, 48,000 recovered-character, 256 packet and 240,000 total-character acceptance caps are checked. The recovered packet is source-hash checked against the loaded corpus and appended whole only if a supported group needs it. It enters both model-visible `original_sources` and the `scientific.refine` packet list used by `evaluate_source_bound` and `evaluate_proof`. The prompt wrapper reconciles against the actual packet list on each proof attempt, including later recovery-added packets. Proof IDs, lines, cells and citations remain governed by the original verifier. Candidate operand binding remains in its existing evaluator wrapper.

The ON navigation is marked `navigation_only_existing_source_bound_verifier_controls`. It names requirement IDs, directed edges and mapped original source anchors; it contains no invented answer value or new proof schema. The proof system message and two-attempt limit are unchanged. Existing source row/table navigation and evidence ordering run before this additive section; diagnostics tracing runs after it. The original Step 2/3 diagnostic receipts remain nonauthoritative.

## Tested boundaries and limits

The injected recovered bridge adds `kohaku:study-paper:s1:p1:s1` to prompt and evaluator packets, while the original model count packet remains. A forged evidence ID is rejected by the existing source-bound evaluator even when semantic navigation is present. Eleven forged source identity/coordinate variants, candidate source-role material, technical coverage, contradiction, stale hash, and raw recovery dictionaries are excluded by focused tests. The 8,192-byte navigation budget has exact and one-byte-over tests; the full serialized API request has exact and one-byte-over tests using `ModelLimit.request` without sending. Whole groups are retained or omitted; no quote or source packet is truncated. A saved q243 Kohaku node is replayed for source mapping only; it is not fresh recovery or a q243 accuracy claim.

The view is a frozen presentation object referencing existing typed evidence objects, whose underlying `EvidencePacket` values are mutable. Reconciliation rechecks source identity at prompt construction. This is a remaining immutability limitation for any caller that mutates typed packets after assembly; the canonical locked route does not do so. Additional table geometry, ambiguous alias and repeated-question stress cases remain to be tested before full acceptance.
