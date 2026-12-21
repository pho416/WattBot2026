# Stage 03 acceptance

## Overall status

**PARTIAL — REQUIRED RECOVERY BEHAVIOR MISSING**

The missing KohakuVault runtime blocker is resolved, and actual pinned-index retrieval executes. A final one-case experiment now demonstrates an authentic initial source gap and real controller-driven retrieval of additional source context. However, reassessment remains `UNRESOLVED → UNRESOLVED`; no supported requirement-coverage gain was established. Full PASS remains unmet. See [FINAL_MISSING_SOURCE_EXPERIMENT.md](./FINAL_MISSING_SOURCE_EXPERIMENT.md).

## Acceptance matrix

| Requirement | Result | Evidence |
| --- | --- | --- |
| Isolated dependency authorization and non-disruptive install | PASS | [DEPENDENCY_RESOLUTION_AUDIT.md](./DEPENDENCY_RESOLUTION_AUDIT.md): historical pins; required Vault imports; no replacement of critical packages; `pip check` clean. |
| KohakuRAG pinned import and canonical retrieval-only execution | PASS | Actual `recover_gap_queries` invocations used the pinned `RAGPipeline.retrieve`, local cached Jina, deterministic query planner and temporary index copy. No `run_qa`, model planner or chat call. See [REAL_KOHAKURAG_RECOVERY_RECEIPT.md](./REAL_KOHAKURAG_RECOVERY_RECEIPT.md). |
| Returned native node provenance and immutable index | PASS | Native node IDs/text/document/page are in receipts; document hashes match the corpus manifest and source PDF; native index SHA remains `3ce039bb8c166f3aa5c306135197d10b2b5dd277b651976801b20ff3e54edc14`. |
| Explicit source support plus wrong-dataset counterfactual | PASS — RETRIEVAL RECEIPT REPLAY | Exact LIDC source passage assembles as `SUPPORTED`; the DRIVE-only source passage remains `UNRESOLVED` for LIDC. This validates source-faithful assembly but not a recovery transition. See [real_kohaku_saved_node_assembly.json](./test_receipts/real_kohaku_saved_node_assembly.json). |
| Genuine missing bridge/source role through pinned index with before/after coverage gain | FAIL — REQUIRED FOR FULL PASS | Final authentic initial batch: 12 unrelated nodes. Controller generated one query and added 9 validated nodes. Fact remained UNRESOLVED; source/semantic progress metrics were both zero and stop was NO_COVERAGE_PROGRESS. See the final experiment report. |
| Hierarchy accounting through controller aggregate and returned-batch budget enforcement | PASS — OFFLINE REGRESSION | Index batches now increment the shared hierarchy counter before status checks, and over-budget batches are rejected before merge. Six regression cases verify receipt shape, exact limit, excess and failure counts. Historical 12-versus-0 receipt remains unchanged; no fresh retrieval is claimed. This is batch-boundary enforcement, not preemption of in-flight reads. See [HIERARCHY_ACCOUNTING_CORRECTION.md](./HIERARCHY_ACCOUNTING_CORRECTION.md). |
| `_progress` candidate/distractor defect | PASS | New candidate anchors are tracked separately and cannot alone count as source coverage or semantic progress. Wrong-benchmark and wrong-model controls stop at `NO_COVERAGE_PROGRESS`; explicit support and mixed-gap tests pass. Source: [evidence_gap_recovery.py](../../../../wattbot/evidence_gap_recovery.py), tests: [test_evidence_gap_recovery.py](../../../../tests/test_evidence_gap_recovery.py). |
| Semantic pending mixed with an independently verifiable gap | PASS — FIXTURE TEST | The controller can target only the separate source gap while retaining another relation's `MODEL_UNAVAILABLE` state. Already-present semantically pending source context causes zero retrieval. This remains deterministic fixture evidence, not semantic-model inference. |
| Real semantic model runtime | PENDING | No semantic model or provider was invoked. Paraphrase interpretation and general multi-passage inference remain unproven. |
| Focused safe offline suite | PASS | 157 passed, 0 failed, 0 skipped after accounting correction. Exact command and interpreter in [STEP3_TEST_RESULTS.md](./STEP3_TEST_RESULTS.md). |
| Full safe offline suite | PASS | 665 collected / 659 passed / 0 failed / 6 optional skips; 3 existing warnings. Six new accounting cases; compared with Step 02: +37 collected and passed, skips unchanged. |
| No changes to index, PDFs, protected labels, checkpoints, provider or verifier | PASS | Native index hash and source PDF hash checks passed; no inference/provider calls, no reindex, no protected labels, no verifier/default proof modification, no commit/push. |

## Dependency and retrieval findings

- Historical `kohakuvault==1.1.0` exposes the `KVault`, `TextVault`, and `VectorKVault` APIs imported by the pinned source. Its import was missing before authorization and is now verified.
- KohakuRAG's canonical live path imports this native store, so it was a dependency of that path as well as the recovery adapter. The `openai` client import is needed for package import, but no client request was made.
- Missing historical `openai==2.29.0` dependency closure and `einops==0.8.2` were added only after confirming the dedicated environment lacked them; no critical package version changed. `pip check` is clean.
- Actual single-query retrieval returned 12 nodes / 10,318 characters; the targeted U-net/LIDC query returned 11 nodes / 23,883 characters. A two-query batch returned 24 nodes / 52,432 characters and was rejected at the 48,000-character cap without truncation. Retrieval operation counts were one, one, and two dense operations respectively; all provider counts were zero.

## Remaining gate

The final experiment was stopped after one case and one recovery query. It establishes source retrieval without typed fact resolution, not the full positive transition. The open-ended non-numeric fact evaluator does not bind the recovered trained-on wording to its generic training-dataset attribute; the question also leaves the U-net study/instance unspecified. No support rule was relaxed to force a result. A wrong-model counterfactual remains unsupported. The latest regression was not repeated because no production code/tests changed and the experiment did not achieve the conditional success gate.

Full acceptance requires a new controlled real-index case whose initial canonical evidence includes a valid part of a relation chain but demonstrably lacks a required bridge, followed by a targeted retrieval through the same pinned index that adds the validated bridge and improves assembler coverage. A matched wrong-identity/wrong-benchmark run must remain unsupported. Until that evidence exists, retain the feature as an experimental opt-in and do not claim full STEP 03 PASS.
