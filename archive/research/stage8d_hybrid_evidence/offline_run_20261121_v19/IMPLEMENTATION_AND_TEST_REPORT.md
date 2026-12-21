# Implementation and validation report

## Implementation

- `wattbot/stage8d_sources.py`: authentic parsed-span extraction, strict text page-boundary adjacency, PDF table-cell geometry cross-checking, repeated-header table-continuation validation and pairing.
- `wattbot/stage8d_hybrid.py`: deterministic bounded dense-preserving lexical union with exact authenticated span deduplication, query lexical ranking, 20,000 serialized-request-byte supplement cap, 16-span cap, and explicit omission reasons.
- `repro/stage8d/run_evidence_quality.py`: offline A/U/BU/Completion/BU+Completion replay on frozen planner queries and source evidence, local source sidecars, prompt-visible evidence hashes, source-boundary controls, and future fresh-cohort proposal. No answer generation, labels, proof, index writes, or provider calls.
- `tests/test_stage8d_hybrid.py`, `tests/test_stage8d_sources.py`: focused contract and negative-control coverage.
- `EVIDENCE_COMPLETENESS_MATRIX.csv`: source-annotated completeness for q153, q085, q389, q214, q014 and q416; cases outside the frozen 12-question cohort are explicitly marked not run.
- `SOURCE_CODE_HASHES.json`: SHA-256 identities of the exact implementation and focused-test files used for v18.

The candidate-level RRF comparison remains unavailable: the frozen Stage 8C artifact has final prompt-visible dense snippets, not raw dense rank lists. Reconstructing rank lists would require query embeddings and the embedding model. Stage 8D H remains the earlier separately labeled context-level fusion diagnostic, not genuine candidate-level RRF.

## Focused checks

Command:

```powershell
.step5-local-env\Scripts\python.exe -m pytest -q tests\test_stage8d_hybrid.py tests\test_stage8d_sources.py
```

Result: **13 passed**, one PyMuPDF deprecation warning, exit code 0. Tests cover dense preservation, exact-span deduplication, query relevance, bounded additions, hash mismatch rejection, source/page slice authentication, excluded classes, open-sentence continuation, repeated table headers, adjacent pages, same source identity, page-boundary geometry, and prompt serialization that keeps authenticated table parts separately identified.

Offline replay command:

```powershell
.step5-local-env\Scripts\python.exe repro\stage8d\run_evidence_quality.py
```

Result: exit code 0; immutable output `offline_run_20261121_v19`. Receipt verifies 12 questions; five variants; zero provider calls, native generations, proof calls, and label reads; canonical index unchanged. Frozen Stage8C cohort, original native index manifest/database, Stage8D v13 receipt, and authenticated BM25 sidecar hashes match prior receipts.

## Measured context comparison (retrieval only)

| Variant | Mean serialized request bytes | Mean increase vs A | Mean novel visible IDs | Baseline IDs displaced | Total exact-source-span duplicates in packed contexts |
|---|---:|---:|---:|---:|---:|
| A dense | 119,498 | 0 | 0 | 0 | 94 |
| U original union | 164,218 | 44,720 (+37.4%) | 31.17 | 0 | 95 |
| Bounded U | 136,883 | 17,384 (+14.5%) | 9.83 | 0 | 94 |
| Completion | 124,696 | 5,197 (+4.4%) | 6.67 | 0 | 94 |
| Bounded U + Completion | 141,596 | 22,097 (+18.5%) | 15.67 | 0 | 94 |

Duplicate totals include duplicates already present in the dense baseline. Bounded U does not add authenticated exact-span duplicates against dense evidence; the existing dense duplicate count is not silently removed. Request-byte sizes are exact under the locked Stage 8C serializer. No model tokenizer was loaded, so tokenizer counts and model latency are unavailable; local PDF/sidecar processing is not presented as inference latency.

For q153, Completion and Bounded U + Completion place the complete authenticated p249→p250 relation in the final context; A, U and Bounded U do not. No generation was run, so no answer accuracy or Official Score effect is measured. The completion arm offers four pairs (one directly relevant to the asked relation and three lexical distractor pairs); this is a known precision limitation. The case-by-case entity/metric/value/unit/scope/relation/table-binding annotations and the separation between cohort-tested evidence and source-only diagnostics are in `EVIDENCE_COMPLETENESS_MATRIX.csv`.

## Candidate-level RRF

Not run. The available frozen retrieval records do not contain raw dense rank lists, and generating embeddings offline was not supported without loading/downloading the relevant model. No expensive reconstruction was attempted.

## Fresh native evaluation preparation

`PROPOSED_NATIVE_AB_COHORT.json` contains 24 deterministically ordered questions not found in the recorded prior question-ID manifests/CSV IDs. Selection reads question ID, text and declared `answer_unit` only. Cohort SHA-256 is recorded in `NATIVE_EVALUATION_PLAN.md`. No answer labels are used in retrieval or generation.

Proposed single comparison: frozen dense A versus Bounded U + Completion. This keeps the best evidence additions while preserving every baseline-visible node and ordering. It remains an experimental proposal, not a score improvement.

## Future paid-run boundary

The exact validated command for this offline replay is the command above. The existing Stage 8C paid command is locked to its original 12-question A/B/C cohort and is **not** a valid command for this new 24-question A/B comparison. No exact paid command is supplied or armed because a compatible RunBudget-backed two-arm runner/run-specific authorization does not yet exist. Before any paid execution, create that isolated runner from existing production budget/call adapters, lock the cohort/config/source hashes, refresh provider availability/pricing/credit/shared liabilities and single-writer state, then obtain fresh explicit authorization. The old Stage 8C protocol is not authorization for this experiment.
