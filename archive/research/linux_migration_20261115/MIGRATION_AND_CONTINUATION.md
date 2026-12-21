# Linux migration and research continuation — 2026-11-15

## Outcome

- Verified the actual Linux workspace on `gpu154-4029GPTRT2` as `utrg-tribc`.
- Migration integrity passes against transferred snapshots and manifests. Live Windows parity is **unverified**; the Windows checkout remains a frozen backup.
- Existing Kohaku, PaperQA, and repaired WattBot indexes execute native CPU retrieval without rebuilding. Genuine PaperQA agent orchestration also passes an explicitly synthetic transport check.
- The full local test suite passes: **142 passed, zero skipped, three existing scorer deprecation warnings**.
- No new paid inference, no GPU allocation, no Git reset/clean/commit/push, no protected dataset access, no scorer edits, and no historical prediction/response replacement.
- The prepared answer-contract ablation remains **unexecuted**. API credentials are unavailable in both the real Python process and its spawned HTTP worker; historical live authorizations must not be treated as valid after migration/source changes.

## Preservation and integrity

Initial preservation precedes implementation. [preservation.json](./preservation.json), [source_before.zip](./source_before.zip), [working_tree.patch](./working_tree.patch), and [staged.patch](./staged.patch) preserve the original working tree and configuration. The initial status contains 73 entries; original deletions and untracked research implementation remain intact.

[final_integrity.json](./final_integrity.json) checks 8,393 original files: 8,375 have unchanged authenticated bytes, eight contain intentional compatibility/safety edits, and ten protected files are checked by metadata only. There are zero unexpected changes, missing original files, or protected metadata changes. Git remains on `main`, HEAD `fc986c19a2c3853b58e331f41a86af065518977c`, with no staged changes.

- 122 PDFs match the migrated parse manifests and native document checkpoints.
- All 122 Kohaku document digests match the pre-migration audit; all 91,339 vectors are finite and 1,024-dimensional, hierarchy links are reciprocal, and exact source-fragment offsets remain valid. See [kohaku_native_integrity.json](./kohaku_native_integrity.json).
- PaperQA source bodies match 122 documents / 10,765 original chunks. See [tantivy_source_integrity.json](./tantivy_source_integrity.json).
- Native Tantivy indexes open on Linux. Fresh pinned PaperQA queries additionally validate the original boundary index via a disposable copy.
- BGE/reranker checkpoint manifests and Jina weight/code pins validate. Jina weight SHA-256 matches its Git-LFS identity.
- Both transferred migration archives pass `gzip -t`.
- **Audit correction:** the initial ZIP-only audit incorrectly labeled native PaperQA `.zip` storage as `BadZipFile`. These are intentionally zlib-compressed pickles. [native_storage_integrity.json](./native_storage_integrity.json) supersedes that classification: seven genuine ZIP archives, 867 valid zlib storage files, **zero failures**. This is not an index corruption or rebuild justification.
- [Score.py](../../../Score.py) retains SHA-256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`.

[source_after.zip](./source_after.zip) and [implementation_delta.patch](./implementation_delta.patch) preserve the completed implementation separately from the original snapshot. Restore only into a separate recovery directory after reviewing the recorded HEAD and patches; never reset the authoritative working tree.

## Linux environment

The dedicated project environment uses Python **3.11.16** and PyTorch **2.9.1+cpu**. System Python and shared Conda environments were not modified. [final_environment.json](./final_environment.json) records actual versions, host, GPU inventory, dependency verification, and the spawned execution boundary. `pip check` reports no broken requirements.

| Component | Installed version / source pin |
|---|---|
| Transformers / Sentence Transformers | 4.57.6 / 5.1.2 |
| Tokenizers / NumPy | 0.22.2 / 2.4.6 |
| FAISS / KohakuVault / Tantivy | 1.13.2 / 1.1.0 / 0.27.0 |
| KohakuRAG source | `f3d27c8d24616b75508795766355632640979e5b` |
| PaperQA source | `c692d0dfeac4a0296599f7fe21a253a58b7ac12a` |
| PaperQA local package label | `0.0.0+c692d0d` — packaging label, not a claimed release version |
| Aviary / LMI / LiteLLM | 0.34.0 / 1.10.0 / 1.84.1 |

Exact upstream checkouts are [upstream/kohaku](./upstream/kohaku/) and [upstream/paperqa](./upstream/paperqa/). Tracked upstream implementation files are unmodified. PaperQA and its PyPDF reader are installed editable from the exact restored pin; installed implementation bytes validate against that reference. Upstream licenses remain in their checkouts. Dependencies needed resolver constraints derived from the pinned PaperQA lock; see [native_constraints.txt](./native_constraints.txt) and the complete [runtime_freeze.txt](./runtime_freeze.txt).

The server exposes eight RTX 2080 Ti devices (11,264 MiB each), driver 535.161.07, with active shared workloads. GPU allocation permission is **not established**. All probes use CPU/FP32 and disable CUDA visibility. No CUDA-enabled PyTorch readiness, BF16 support, or multi-GPU execution is claimed. A scheduled GPU assignment and separately validated CUDA environment are prerequisites for acceleration, not blockers for verified CPU retrieval.

NFS storage reports approximately 81 TB free. Applicable quota could not be verified: quota service connection refused. The attached sandbox may expose a different Python/GPU view; the recorded validations use the real server process and project environment.

## Implementation changes

These are migration/runtime-safety changes, not a new architecture:

- [workspace_path](../../../wattbot/common.py) safely rebases only preserved `E:/WattBot2026` paths onto the Linux workspace, rejecting foreign Windows roots, traversal, and escaping symlinks. Authenticated historical metadata is not rewritten.
- [api_budget.py](../../../wattbot/api_budget.py) resolves migrated historical ledger paths through that helper while retaining original SHA-256 validation, cumulative liability, and hard/working caps. Missing or changed history fails closed.
- [kohaku_live.py](../../../wattbot/kohaku_live.py) locates the pinned migrated Jina snapshot and refuses implicit downloads when it is absent.
- [paperqa_agent.py](../../../wattbot/paperqa_agent.py) and [backbone_live.py](../../../wattbot/backbone_live.py) rebase the prepared Tantivy location before making an isolated copy; a missing original index is a blocker, not an instruction to rebuild.
- [generation.py](../../../wattbot/generation.py) blocks the legacy production paid client with `GLOBAL_BUDGET_REQUIRED` before dispatch. Test-injected offline transports remain available; legacy `run`/`submit` are not authorized paid paths.
- [neural_backend.py](../../../wattbot/neural_backend.py) and [dense.py](../../../wattbot/dense.py) require exact versions of active encoder libraries. The Torch index previously refused startup solely because unused ONNX libraries differed or were absent. Torch/Transformers/Sentence Transformers/Tokenizers remain strictly checked; ONNX execution still additionally checks its ONNX dependencies. Original manifests and vectors stay unchanged.
- [test_migration.py](../../../tests/test_migration.py) covers confinement, immutable migrated accounting, tamper/missing-history failures, canonical budget enforcement, no legacy paid dispatch, no implicit PaperQA rebuild, and active-backend version checks.

## Fresh offline runtime evidence

All native probes disable outgoing socket connections and run from pinned local assets. Index constructors that may write run against disposable copies, not original indexes. These timings are CPU smoke-query measurements after model initialization, **not accuracy comparisons or production latency claims**. Process RSS is a final observation, not peak memory; cold NFS/import/model load accounts for most elapsed time.

| Candidate / probe | Measured result |
|---|---|
| Kohaku `RAGPipeline.retrieve` | Two genuine Jina queries; 16 matches / 32 expanded snippets each; 1.049 s and 0.876 s; final RSS ~3.15 GB |
| PaperQA `SearchIndex.query` | Two native queries; eight documents each; 850 / 684 restored chunks; 0.247 s and 0.147 s; final RSS ~490 MB |
| WattBot BM25+BGE+reranker | Two bounded smoke queries; 26 / 31 source-grounded chunk results; 1.976 s and 2.144 s; final RSS ~947 MB |
| PaperQA native agent | `paper_search → gather_evidence → gen_answer → complete`; native success; 10 context sources; 15 synthetic model boundaries; zero paid calls |
| Existing BGE document embeddings | Three fresh CPU encodings match preserved vectors; maximum absolute component delta `1.7881393432617188e-07` |
| WattBot full-depth plumbing smoke | Real cached retrieval → literal extraction → checked proof → competition CSV serialization passes; 13.414 s; no LLM generation |

Receipts: [kohaku_linux_retrieval.json](./kohaku_linux_retrieval.json), [paperqa_linux_retrieval.json](./paperqa_linux_retrieval.json), [control_linux_retrieval.json](./control_linux_retrieval.json), [native_agent_wiring.json](./paperqa_agent_wiring/native_agent_wiring.json), [bge_native_embedding_roundtrip.json](./bge_native_embedding_roundtrip.json), [smoke receipt](./offline_smoke/receipt.json).

The repeated historical Kohaku corpus-content query returns **the same top-eight node IDs and exact source texts** as the Windows probe, with maximum score delta `6.109476089477539e-07`: [kohaku_windows_probe_comparison.json](./kohaku_windows_probe_comparison.json). Native frequency reranking, node-kind filtering, parent expansion, snippet order, and source metadata execute through upstream code. The offline `SimpleQueryPlanner` is deliberately not the historical paid LLM planner: `top_k=16`, retrieval deduplication enabled, frequency reranking, parent depth 1, child depth 0, snippet deduplication none, BM25 disabled.

Jina emits a tokenizer regex warning under the preserved Tokenizers version, plus upstream dtype deprecation warnings. No tokenizer rewrite/regex flag or model semantic change was applied. Matched historical results validate these probes only; investigate the warning with tokenizer/source regression evidence before considering any change or re-embedding.

PaperQA synthetic orchestration retains the real upstream agent/tools, similarity/MMR/evidence-summary orchestration, synthesis, citation binding, and stopping. Synthetic decisions and sparse embeddings are wiring fixtures, **not evidence that real LLM planning, default cloud embeddings, or answer accuracy improve**. Fresh retrieval checks validate returned original text/pages/source hashes, not supporting-passage recall or figure-reading correctness.

## Latest research checkpoint and backbone

The current decision is [step6_recommendation.json](../backbone_duel_20261114/step6_recommendation.json), not the older top-level status report:

- On the 18-question exposed-development confirmation, native PaperQA and Kohaku tie at **10/18 correct**, official score **0.594074**, citation F1 **0.637037**. The predeclared paired confidence gate fails: **no confirmed accuracy winner**.
- Kohaku remains the **provisional engineering backbone**, with lower historical measured cost and median latency; preserve PaperQA and WattBot controls. This session does not change that architecture selection.
- The 26-question answer-head checkpoint is complete: saved native control **14/26**, score **0.580513**; checked answer head **15/26**, score **0.622179**; corrected saved-response replay **16/26**, score **0.658718**.
- [scientific_saved_response_replay.json](./scientific_saved_response_replay.json) independently reproduces all 26 already-paid saved-response results with original source evidence, without new inference or reading gold answers.
- Corrected replay retains all previously correct answers, recovers two errors, but turns one former false abstention into a wrong answer. Better aggregate development accuracy is not sufficient evidence of robust operand/scope selection.
- The prepared [answer-contract protocol](../backbone_duel_20261114/answer_contract/protocol.json) contains **zero completed question outputs**. It reuses saved native evidence/control outputs and changes only the answer contract; maximum 52 physical calls, original declared worst-case full quota **$1.240891392**. Its old pricing/source authorization must be revalidated before use.

No new paid duel, independent holdout result, confirmed SOTA outcome, or 90% answer accuracy is claimed. Existing exposed questions are regression/ablation material, not independent validation.

## Scientific and multimodal status

The preserved deterministic scientific layer checks source coordinates, numeric transcription, Decimal arithmetic, units, dimensions, conversions, scale, ratios, percentages, scientific notation, and citation serialization. Saved-response replay and the full tests pass; there is no claim of newly improved model reasoning in this migration session.

Remaining limitations are semantic operand relevance, unit/header/footnote association, year/geography/scenario alignment, exact numeric figure reading, and equation/table geometry. Source membership and correct arithmetic do not formally establish those associations. Existing provenance sidecars preserve coordinates and uncertainty where extraction supplied them; a figure caption is not a numeric reading, and flattened text is not lossless table/equation geometry.

No competing retrieval fusion, large multimodal system, question-specific patch, OCR-derived precise value, or unablated specialist module was introduced. Introduce a specialist only after a diagnosed failure, a complete evidence contract, source-grounded tests, controlled ablation, and rollback criteria.

## Budget and genuine blockers

The canonical ledger remains byte-identical. Receipt labels `new_*` refer to its **transferred historical accounting epoch**, not new spending on Linux:

| Accounting item | USD |
|---|---:|
| Transferred completed-call actuals (1,751 calls) | 0.250566942 |
| Conservative transferred legacy carry | 0.192560432 |
| Existing total accounted liability | 0.443127374 |
| Existing hard / working ceilings | 2.00 / 1.80 |
| Remaining stricter working allowance | **1.356872626** |
| Safety reserve retained | 0.20 |
| **New paid spending this session** | **0.00** |

The user's new authorization does not reset or widen the older ledger. Retaining its stricter cumulative allowance preserves all earlier liabilities. The q565 regression's zero-cost incomplete response retains its conservative `$0.066386` reservation in legacy carry; an older phase-C unknown reservation also remains accounted for. Previously charged checkpoints were not retried.

Paid continuation is blocked by:

1. `OPENROUTER_API_KEY` absent in the real Python process **and spawned HTTP worker**. Do not copy secrets into source or reports.
2. Historical fidelity/live authorizations contain migrated paths and old source hashes. New synthetic/offline checks are not a substitute for real-candidate fidelity gates; do not automatically bless old authorization after changes.
3. The saved pricing catalog is historical. Verify current model/provider pricing and conservative reservation ceilings before paid dispatch.

GPU acceleration additionally requires allocation permission and a separately validated CUDA runtime. Windows live parity and user quota remain unverified, but do not invalidate the successful server-local hash/native CPU checks.

## Reproduction and next experiment

Run from the verified Linux workspace, using its dedicated environment:

```bash
CUDA_VISIBLE_DEVICES='' LITELLM_LOCAL_MODEL_COST_MAP=True \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q
.venv/bin/python -m pip check
.venv/bin/python -m wattbot inference-environment
```

[probe_native_retrieval.py](./probe_native_retrieval.py) documents exact local/native invocations for `kohaku`, `paperqa`, `control`, and `paperqa_agent`; [probe_bge_roundtrip.py](./probe_bge_roundtrip.py) documents the vector comparison. These probes and preservation scripts intentionally refuse to overwrite completed receipts. To repeat them, first give only their new scratch/report outputs distinct paths; never overwrite original evidence or rebuild indexes. Do not run `paperqa-check` to regenerate the already-valid ingestion index.

Fresh synthetic agent checks can also use `paperqa-agent-check` with explicit `--reference outputs/research/linux_migration_20261115/upstream/paperqa` and a **new** output directory. Existing CLI reference defaults still name Windows reference roots. The restored checkout directory names are `kohaku`/`paperqa`, whereas the historical `--reference-root` interface expects `KohakuRAG`/`paper-qa`; do not invoke paid CLI paths with guessed aliases or an invalid authorization.

**Highest-value continuation:** after credentials and all fidelity/pricing/global-budget gates actually pass, resume the already-prepared exposed-development answer-contract ablation using immutable saved retrieval/control predictions. Reserve each physical request under the same canonical ledger, skip completed charged work, freeze all new predictions before scoring, and apply its predeclared retention/no-regression/manual-source-review rule. Focus analysis on source-unit/scenario/header association and false-answer versus false-abstention tradeoffs; do not add retrieval or multimodal changes in that experiment. Only then design a fresh, permitted independent discriminating evaluation.

Validation logs: [full suite](./pytest_linux_final.log), [focused native tests](./pytest_native_focused.log), [initial offline suite](./pytest_offline.log). `git diff --check` with CRLF-aware settings reports only two pre-existing EOF blank lines in unrelated fusion/reranking files; they were not changed.
