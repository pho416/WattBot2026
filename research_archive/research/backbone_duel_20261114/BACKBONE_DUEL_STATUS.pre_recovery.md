# Faithful backbone duel — runtime continuation, 14 November 2026

**Paid evaluation is blocked by fidelity/runtime prerequisites, not by API-key availability. No backbone winner has been established. Keep the repaired WattBot control.** The key is accessible in the current Python interpreter and its actual spawned HTTP-worker boundary; only Boolean presence, paths and process IDs were recorded. New paid requests: **0**. New API spend: **$0.00**.

## Preserved state and comparison protocol

The pre-edit [source snapshot](backbone_source_snapshot_20261113_193624.zip) preserves 51 existing source, test, fixture and project files, including untracked files. Its [hash inventory and original Git status](backbone_source_snapshot_20261113_193624.json) establish recovery independently of Git history. UTC timestamps explain the archive's previous-calendar-day date. Existing datasets, original PDFs, indexes, predictions, checkpoints and benchmark artifacts were preserved. No active code was deleted; no commit or push occurred.

The [immutable protocol](backbone_duel_20261114/protocol.json) freezes eight permitted development IDs before predictions: q562, q516, q470, q514, q338, q301, q085, q215. Selection uses a fixed SHA256 seed and excludes documented protected IDs, historical prediction filenames and previously selected working inputs. Undocumented historical exposure cannot be certified. [Question-only inputs](backbone_duel_20261114/inputs.json) and their [identity receipt](backbone_duel_20261114/input_receipt.json) were frozen without exporting answer labels or gold references. Locked development/frozen validation question text and answers were not inspected.

Candidates are repaired WattBot, Kohaku source-native, and PaperQA source-native. Any pre-inference budget reduction must use the same predetermined prefix for all three. Operational errors remain errors, never manufactured abstentions or dropped rows. The official scorer remains SHA256 `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`; it was neither modified nor used to produce a new answer-accuracy result. Official score, answer correctness and document-citation F1 remain separate metrics; the scorer's row-level reference Jaccard diagnostic is not F1.

## Gate status

- **Gate 1 passed:** recoverable source snapshot and frozen question-only comparison protocol.
- **Gate 2 blocked:** PaperQA has an executable native orchestration adapter and successful synthetic full-corpus wiring receipt. Real-model equivalence remains unverified. Kohaku fails at its actual package import.
- **Gate 3 blocked:** existing numerical/provenance contracts pass targeted tests, but candidate-specific output adaptation, actual summary operand retention, and two PDF structural failures remain uncertified.
- **Gate 4 blocked:** no equal, source-native supporting-passage/operand comparison for both candidates. Correct-document retrieval and mocked contexts cannot substitute for this gate.
- **Gate 5 blocked:** no paid inference or paired grading. Budget sufficiency for a meaningful real duel has not been established; this is a fidelity/runtime blocker, not a measured insufficient-budget result.
- **Steps 6–8 not completed:** no empirical winner, no selected-backbone hybrid/specialized integrations, no new generalization estimate or 90% claim.

## PaperQA: actual native execution, synthetic inference

Pin: `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`. This is the inspected public package, not a claim to reproduce the 2024 paper's original release/models or published accuracy. The [thin native adapter](../../wattbot/paperqa_agent.py) delegates to actual upstream code. Installed bytes again matched 48 source/resource files; generated build-version metadata retains the previously disclosed packaging exception.

The [latest successful wiring receipt](backbone_duel_20261114/paperqa_wiring_resources/native_agent_wiring.json) contains source-mapped functions, caller edges, model boundaries, full native tool requests, synthetic session/citations, configuration and resource measurements. The prepared upstream search index was copied into a new output directory. It contains **122 documents and 10,765 original chunks**; the historical index was not reused as a writable target.

Executed native path:

1. `paperqa/agents/main.py`: `agent_query → run_agent → run_aviary_agent`, using real Aviary `ToolSelector` and its native model/tool parser.
2. `paperqa/agents/tools.py`: `PaperSearch.paper_search`, with actual `SearchIndex.query` and `Docs.aadd_texts` ingestion of retrieved documents.
3. `GatherEvidence.gather_evidence → Docs.aget_evidence → VectorStore.max_marginal_relevance_search → NumpyVectorStore.similarity_search → core.map_fxn_summary`.
4. `GenerateAnswer.gen_answer → Docs.aquery → PQASession.populate_formatted_answers_and_bib_from_raw_answer`.
5. `Complete.complete`, binding the stopping decision to the native session.

The default five tools remained available: paper_search, gather_evidence, gen_answer, reset, complete. Four were selected by the fixture; Reset was available but not executed. No WattBot planner, flat retriever, verifier or abstention policy was inserted into this path.

Latest run: **15 synthetic transport calls**, ten upstream contexts with validated original source/page/hash sidecars, native citation binding, and native completion. Runtime: **7.064 seconds**; 12 logical CPUs; about **3.55 GiB** RAM available at entry; Windows process peak working set **271,048,704 bytes (258.49 MiB)**. These measurements cover mock orchestration with local sparse vectors, not real model inference or GPU requirements. Call-graph `call_events` include coroutine resumptions and are not API-call counts.

Explicit deviations:

- Transport responses and decisions are synthetic fixtures; success means orchestration completed, not autonomous planning or correct scientific answers.
- Upstream's supported 256-dimensional sparse embedding is used only for this offline check. NumPy similarity/MMR ran, but equivalence to a real dense embedding configuration is unverified.
- Original pre-chunked ingestion uses the preserved sidecars; native PDF reading, table/formula repair and `Text.media` vision were not established.
- Configuration bounds the native loop to eight steps/120 seconds and disables LiteLLM transport retries. Native malformed-action retries and upstream error/fallback behavior remain source-owned. Those attempts would all require budgeted transports before live use.
- Candidate-specific WattBot value/unit submission adaptation is not complete. Native context citations alone do not certify numerical answer formatting.

The first new wiring attempt failed because the synthetic fixture incorrectly assumed summary requests always carried `response_format`. The fixture was corrected without changing upstream summarization or prompts. Its [failure receipt](backbone_duel_20261114/paperqa_wiring/failure.json) and later successful receipts were retained. Earlier receipts count as debugging evidence, never predictions or NA rows.

## Kohaku: exact source-native blocker

Pin: `f3d27c8d24616b75508795766355632640979e5b`. The [runtime check](../../wattbot/kohaku_runtime.py) attempted the original package, not a rewritten substitute. The [receipt](backbone_duel_20261114/kohaku_runtime/native_runtime.json) records actual import trace, requirements/installed versions, original source hashes and separately labeled static function definitions.

Actual trace reaches `kohakurag/__init__.py → kohakurag/datastore.py`, then fails with **`ModuleNotFoundError: No module named 'kohakuvault'`**. Unsatisfied declared distributions: einops, kohakuvault >=0.7.1, openrouter, torchvision, peft, umap-learn. Native hierarchy, embeddings, retrieval, context reconstruction and generation were not executed. Static source inspection is not promoted to runtime evidence.

The pinned text-only configuration requires Jina v3; its upstream `JinaEmbeddingModel._ensure_model` calls `AutoModel.from_pretrained(..., trust_remote_code=True)` lazily. No validated Jina assets/native index were established. The existing BGE-small/MiniLM control assets are not Jina equivalents. No synthetic kohakuvault module, flat-chunk substitute, generic RRF or MiniLM replacement was introduced. Apache-2.0 is declared in packaging, but root license/notice packaging remains unresolved before copying any upstream code; implementation files were not copied.

Required continuation is the actual document/section/paragraph/sentence construction and embedding propagation, native KVault/BM25 configuration, planner multi-query aggregation, tree-aware context reconstruction/order, and native structured-answer/retry behavior, with original document/page evidence contracts. Full reproduction remains blocked rather than approximated.

## Numerical, PDF and evidence fidelity

The existing [PDF receipt](paperqa_fidelity_20261114/fidelity.json) and [native block review](paperqa_fidelity_20261114/native_block_review.json) remain unchanged: 12 visually reviewed original pages, 24 evidence elements, 24/24 adapter contracts retained, 24/24 token availability after the block follow-up. The initial sorted-text 21/24 receipt remains preserved. Token availability is not proof of correct table relationships, mathematical structure or exact figure values.

Two material failures remain: **Xia Figure 4 has no printed exact bar totals**, and **Strubell equation 1 loses fraction/subscript relationships in parsed text**. Table-cell coordinates, merged headers/footnotes and figure/caption associations remain incompletely certified. The new synthetic summaries contain no numerical evidence and cannot pass operand/qualifier-retention evaluation.

Targeted existing tests exercise Decimal arithmetic and units, source scales, citation offsets, table-column unit binding, scope isolation, pairs/ranges, categorical/Boolean answers, malformed output and scientific refusals. Passing those tests does not establish both native candidates' equivalent numerical handling. Existing BGE and reranker window controls were inspected; their real limits/retention are not extrapolated to Jina or PaperQA's future embedding model. No new paired supporting-passage recall, complete operand coverage, context-order metric or truncation measurement is reported.

The licensed Benson source `E:/ref_repos/wattbot-2026`, pin `78d552437c33b8ee351b2e1e5cc06a67e02849d4`, was inspected for reusable numerical/output handling. `normalise_value` uses floating point and interprets two-element JSON lists as ranges. That is not a demonstrated replacement for the control's Decimal/source-anchor and pair/range semantics. No such utility was transplanted into either backbone.

## Budget guard and verification

[Shared budget implementation](../../wattbot/api_budget.py) uses the canonical [workspace ledger](backbone_api_budget/global_budget.json) for future candidates, with **$2.00 hard cap / $1.80 working ceiling / $0.20 safety reserve**. Historical request ledgers were imported conservatively: completed known costs are carried; uncertain/failed requests retain worst-case reservations. This sets aside **$0.192560432**, leaving **$1.607439568** under the working ceiling. That carry is not a claim that uncertain historical requests actually spent their reserved amount. New actual spend remains zero.

Reservations are persisted before dispatch under thread/process locks. All concurrently dispatched requests remain charged; successful reservations are retained conservatively. Requests preserve text/tool schemas and reject streaming, multiple choices, media, unapproved models, excessive context/output and unknown pricing. Full parsed response objects and usage are retained before interpretation, sanitized against credential echo. Failed/missing/excess charges halt all new dispatch; crash-unknown reservations cannot automatically resume. Model-call deadlines use the existing killable spawned HTTP transport. Historical-ledger changes invalidate the carry-forward accounting.

Real HTTP dispatch additionally requires immutable passing Gates 1–4 tied to the protocol and current source hashes. The current gate receipt is explicitly blocked. The [PaperQA budget binding](../../wattbot/paperqa_agent.py) can route native planning/summary/synthesis through this ledger; **the baseline and Kohaku live paths have not yet been integrated into a complete guarded duel**. Current model/provider pricing was not fetched or certified for live use, and no live command is offered. A shared ledger library alone is not a claim that every candidate's missing transport integration has been completed.

**91 distinct targeted tests passed**, covering budget failure/concurrency, native transport parsing, original source sidecars, numerical/scorer contracts, acceptance, retrieval and indexing. The two native transport tests were subsequently rerun successfully with actual Aviary Tool objects, resolving the earlier fixture serialization warning. VS Code had no matching discovered tests, so the repository's configured pytest command was used. Editor diagnostics found no errors in changed/new Python files. Repository-wide `git diff --check` reports pre-existing trailing blank lines in fusion/reranking; those unrelated files were not edited in this continuation.

## Research decision and next steps

Historical **0.40625** remains the only cited complete control live score. Its previously diagnosed seven scale/unit verifier failures, two generator fact/text violations and one chart-fidelity failure remain historical debugging evidence, not new candidate results. There are no new paired per-question scores, official-score differences, citation F1 differences or uncertainty intervals. None of the three candidates can be declared superior from this continuation.

Preserve the repaired control provisionally. TableRAG, TAT-QA/Program-of-Thoughts, visual retrieval, HippoRAG and ensemble/voting integration remain deferred until a valid backbone comparison identifies a failure they can address. No competing retrieval systems were combined or retained on theoretical appeal.

Concrete continuation order:

1. Establish Kohaku's actual missing dependencies, validated Jina assets and original native hierarchy/index with source/page mapping; resolve notice packaging before copying source.
2. Configure and validate PaperQA's real supported embedding/model endpoints and task-output adapter, retaining source-native agent/tools/summary/citations and documenting differences.
3. Certify original table/footnote/figure/formula relationships and reject unsupported exact chart values; validate scope/operand/scale handling for both native candidates.
4. Run the same frozen permitted inputs against both full-corpus native retrievers and freeze supporting spans, all operands, coordinates and context ordering before separate evaluation.
5. Route all three architectures' actual remote boundaries into the canonical ledger; verify current model/provider prices, token caps and worst-case trajectories. Reduce the question count equally before predictions if needed, otherwise report INSUFFICIENT_BUDGET.
6. Only when Gates 1–4 pass, perform the balanced paid comparison and unchanged official scoring. Select a backbone from paired evidence, then run one justified compatible improvement when remaining budget permits.

The 90% correctness/Top-1 target remains an unmeasured research objective. This continuation preserves executable progress and reports the essential blockers instead of presenting partial frameworks as a selected final system.
