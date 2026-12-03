# PaperQA public runtime gate — 14 November 2026

**Latest continuation:** the API key is now available in the intended Python interpreter and its spawned HTTP worker. The actual upstream ToolSelector/search/evidence/MMR/summary/synthesis/citation/Complete orchestration executes with synthetic transport responses: 15 mock calls, ten provenance-checked contexts, zero paid calls. See the [backbone duel status](BACKBONE_DUEL_STATUS.md) and [latest native wiring trace](backbone_duel_20261114/paperqa_wiring_resources/native_agent_wiring.json). This does not demonstrate faithful real-model inference or accuracy. Kohaku's native import and the shared PDF structural fidelity gates remain blocked; no paid comparison is allowed until Gates 1–4 pass for both candidates. The earlier boundary-only stage mapping below is retained as historical evidence of that earlier run.

**Native ingestion and document search execute. Faithful end-to-end inference has NOT been demonstrated. Stop before any live comparison.** This is the public source at `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`, not a reproduction of the 2024 paper's published accuracy or original model configuration.

## Preserved control and changes

The pre-edit baseline is recoverable from [the source snapshot](../baseline_source_snapshot_20261114_012405.zip), SHA256 `966b40c7e683970330bf39a37bf4a223e845b5abde3267784e0a73b55ed2b59e` (79 files, including untracked source). Existing baseline inference, checkpoints, predictions, PDFs and indexes were retained. Only an offline subcommand was added to [the official CLI](../../wattbot/cli.py). Its `run` command still executes the repaired WattBot control.

Added [lossless source adapter](../../wattbot/paperqa_sources.py), [PDF boundary check](../../wattbot/paperqa_fidelity.py), [native runtime gate](../../wattbot/paperqa_runtime.py), [targeted tests](../../tests/test_paperqa_sources.py), and [PDF-only fixture](../../tests/fixtures/paperqa_fidelity.json). No custom planner, retriever, summarizer, generator or verifier was substituted for PaperQA.

## Executed evidence

- **15 contract tests passed; 0 failed.** Then **3 actual-upstream serialization/citation tests passed; 0 failed; 15 deselected.** These are 18 distinct passing tests, not a live inference experiment. The citation test uses a synthetic answer to test binding only.
- [Native boundary receipt and trace](paperqa_native_boundary_20261114/native/native_boundary.json): 122 original documents / 10,765 source chunks ingested through actual `Docs.aadd_texts`; all original text/provenance roundtripped through the storage used by upstream `SearchIndex`. Native Tantivy indexed 122 documents. Two PDF-content probes returned eight documents each. No QA inputs or labels were used. These probes do not measure supporting-passage coverage.
- Installed files were checked byte-for-byte against **48 upstream source/resource files**, including the pypdf reader and bundled configuration. Generated version metadata is the disclosed build-only exception.
- [PDF fidelity receipt](paperqa_fidelity_20261114/fidelity.json): 12 original pages, 24 evidence elements, **24/24 adapter contracts retained**, 21/24 initial sorted-native token checks. [Block-based visual follow-up](paperqa_fidelity_20261114/native_block_review.json) finds all tokens in native blocks (24/24); four phrases were split by sorted two-column reading order. All 12 rendered pages were visually inspected. The first receipt is retained.
- **Two structural failures remain:** Xia Figure 4 has no printed exact bar totals; Strubell equation 1 loses fraction/subscript relationships in current parsed text. Table-cell coordinates, merged headers/footnotes and figure-to-caption associations are not fully certified. Sidecar retention preserves current extraction limitations; it does not repair them or establish numerical reasoning accuracy.

## Upstream stage mapping

Executed functions are recorded with file, qualified function and source line in the native trace. Coroutine `call_events` include resumptions; they are not invocation counts or API requests.

- [types.py](../../../ref_repos/paper-qa/src/paperqa/types.py): actual `Text`, `DocDetails`, `Context` and `PQASession.populate_formatted_answers_and_bib_from_raw_answer` (the latter in a unit test).
- [docs.py](../../../ref_repos/paper-qa/src/paperqa/docs.py): `Docs.aadd_texts`.
- [agents/search.py](../../../ref_repos/paper-qa/src/paperqa/agents/search.py): `SearchIndex.add_document`, native compressed-pickle storage, `save_index`, `get_directory_index(build=False)`, and `query`.

**Not executed:** [agents/main.py](../../../ref_repos/paper-qa/src/paperqa/agents/main.py) `agent_query → run_agent → run_aviary_agent`, real Aviary `ToolSelector`; [agents/tools.py](../../../ref_repos/paper-qa/src/paperqa/agents/tools.py) `PaperSearch`, `GatherEvidence`, `GenerateAnswer`, `Reset`, `Complete`; [docs.py](../../../ref_repos/paper-qa/src/paperqa/docs.py) dense/MMR evidence retrieval and `aquery`; [core.py](../../../ref_repos/paper-qa/src/paperqa/core.py) model-based `map_fxn_summary`; answer-conditioned citation binding and WattBot submission adaptation. The actual default tool list at this pin is paper_search, gather_evidence, gen_answer, reset, complete. No agent stage was disabled and counted as executed.

## Disclosed setup and deviations

Python: `E:/WattBot2026/.venv-phase2/Scripts/python.exe`, 3.11.9. [Dependency/build receipt](paperqa_native_boundary_20261114/native/dependency_receipt.json) records exact installed versions and wheel SHA256s. PaperQA and its pinned pypdf reader were built from narrow temporary source staging, keeping runtime bytes unchanged. The only staging configuration addition is SCM `fallback_version = '0.0.0+gc692d0dfeac4'`; the shallow reference has no release tag/generated version module. Reference source was not modified.

Dependency availability was confirmed on PyPI. Sandbox sockets initially failed with WinError 10013. Unbounded dependency resolution backtracked across packaging/coredis; compatible pins use setuptools-scm 8.3.1, coredis 5.7.0, packaging 25.0, fhaviary 0.37.0, fhlmi 1.11.0 and LiteLLM 1.84.1. The installation tool reported success but installed into active `.venv`; direct, explicit `.venv-phase2` installation from local wheels corrected the interpreter mismatch. Torch, Transformers, BGE/FAISS and baseline indexes were not upgraded/rebuilt.

Offline configuration uses supplied WattBot parsed chunks and original bibliographic metadata via the upstream supported pre-chunked entry point. IDs are kept stable; metadata overwrites are opted out. Embedding is **deferred**, so default cloud embeddings are not called. No embedding model has been validated for the reference pipeline. `rebuild_index=False` and directory sync false preserve the prepared audit index. `PQA_HOME` points to the audit output; LiteLLM's cost map uses local package data. Existing text/captions and provenance are carried; no `Text.media` vision path is established. These are explicit ingestion/configuration differences, not a claim to reproduce the original PDF reader preset.

Two first native-gate failures were adapter API misuse and were fixed: `get_directory_index(build=False)` requires an already prepared index; generic `Docs.model_validate_json` cannot reconstruct abstract VectorStore. Preparation now uses real `SearchIndex`, followed by its actual compressed-pickle storage. Failure receipts remain in the parent audit directory and its `completed` child. No failed execution became an NA prediction.

## Remaining gate and exact next step

The default runtime selects cloud models for planning, summary, synthesis and embedding. Paid evaluation is conditionally authorized up to **$2.00 across all candidates**, but the required Gates 1–4 have not passed. A new native adapter and synthetic upstream agent trace now exist, together with a shared tool-request/concurrent-reservation budget library. Real model/embedding/provider pricing, candidate output adaptation and baseline/Kohaku transport integration remain incomplete. No faithful live comparison command can yet be supplied. The older baseline transport alone remains insufficient for a complete guarded native duel.

Next: select explicitly configured models/endpoints, implement budget reservations/raw-response accounting at **all actual upstream transport boundaries**, then execute one source-native question through agent planning, paper search, evidence gathering/scoring, synthesis, citation binding and Complete. Keep native tool/agent stages and record model/config differences. Only after that trace and source fidelity checks should a paired benchmark be authorized. No baseline planner/retriever/verifier should be injected into this path.

Planning estimate only: with high-quality `evidence_k=20`, one gather may issue up to 20 summary calls; a simple search→gather→generate→complete trajectory adds approximately four agent decisions and one synthesis (about 25 generation calls/question, excluding embedding, additional search rounds, retries and WattBot formatting). This is **not an enforced ceiling**. Defaults have no max_timesteps, malformed-action retries and timeout-triggered generation. No dollar estimate is reliable until models, token caps, pricing and retry/call bounds are fixed. CPU native Tantivy is operational; full dense embedding resources and generation resources remain configuration gates. The inherited $5/48-call baseline budget cannot be assumed sufficient for 16 full PaperQA trajectories.

To rerun the offline native boundary check, use an unused output directory:

```powershell
cd E:\WattBot2026
& .\.venv-phase2\Scripts\python.exe -m wattbot paperqa-check `
  --reference E:\ref_repos\paper-qa `
  --output outputs/research/paperqa_native_boundary_repeat
```

This command performs ingestion/document search only and never submits model inference. Current inspected result is already saved; rerunning is optional. Official scorer SHA256 remains `73f3099ae1e680f71abddc5be8a6fd462c693ad021289acf3022f261c7edd5c4`. No locked/frozen evaluation access, paid inference, scoring, commit or push occurred. Historical 0.40625 remains the only complete live score cited for the control; offline repairs are not a new score.
