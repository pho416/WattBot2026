# WattBot Linux continuation: verified implementation, not a new accuracy claim

## Status as of 2026-11-15

The actual workspace is on `gpu154-4029GPTRT2`, branch `main`, HEAD `fc986c19a2c3853b58e331f41a86af065518977c`. The existing migration and research work is preserved. No Git reset, clean, commit, push, scorer edit, index rebuild, protected-label access, or paid inference occurs in this continuation.

**The OpenRouter key is available in both Python and its spawned HTTP worker and is accepted by OpenRouter's free authentication endpoint (HTTP 200).** Its file remains Git-ignored and owner-only mode 600. No key value, label, or prefix is logged or included in snapshots. There were four free metadata GETs: authentication, models, and two endpoint-catalog checks. Paid inference spending in this continuation is **$0.00**.

The previous [migration report](./MIGRATION_AND_CONTINUATION.md) is historical. Its credential-unavailable statement is superseded by [authentication verification](./openrouter_metadata_check.json). Its successful native CPU/index verification remains relevant; its ZIP-only PaperQA corruption findings were already superseded by the valid zlib audit, not an index rebuild.

## Migration, sources and preservation

- The prior migration verified 122 PDFs, 122 Kohaku checkpoints / 91,339 nodes and vectors, and PaperQA's 122-document / 10,765-chunk native source store. Genuine CPU retrieval and source identity passed for both candidates without rebuilding. This continuation does not repeat those broad audits or claim a new CUDA result.
- [Continuation verification](./continuation_verification.json) authenticates all 24 original and 54 confirmation predictions against their freezes, validates submission schemas and preserves the existing score receipts. The confirmation is complete and already scored; no prediction is retried or score overwritten.
- All nine transferred reference directories exist without `.git` history. Counts differ from the original manifest, which is provenance rather than a complete content proof. Kohaku's tracked files match the pinned Git-backed reference after CRLF normalization; there are no missing tracked Kohaku files or substantive content differences.
- PaperQA's present tracked files likewise match after newline normalization, but its transferred snapshot lacks 27 pinned tracked files. These include `journal_quality.csv`, type markers, notebooks and test fixtures. **Do not treat the transferred PaperQA snapshot as a complete installable checkout.** The existing complete Git-backed pinned recovery checkout remains available and is the installed editable reference.
- Pins remain Kohaku `f3d27c8d24616b75508795766355632640979e5b` and PaperQA `c692d0dfeac4a0296599f7fe21a253a58b7ac12a`. The other seven snapshots are inventoried, not cryptographically certified against their reported commits.
- [Final verification](./step7_final_validation.json) checks 401 protected/corpus/index metadata records. Protected metadata is unchanged and contents are not read. One SQLite `native.db-shm` timestamp differs from the original migration manifest, but its original SHA-256 and size match exactly; this is disclosed, not classified as index corruption. Scorer and canonical ledger hashes remain unchanged.
- [Before snapshot](./source_before_step7.zip), [after snapshot](./source_after_step7.zip), and [implementation-only patch](./step7_implementation.patch) preserve this continuation separately from prior Git changes. Restore into a separate recovery directory after review, never over the authoritative checkout.
- Live Windows source parity and Windows worker state remain unverified. No Linux WattBot inference worker was active at inspection.

## Environment

The dedicated Linux environment remains Python 3.11.16 / Torch 2.9.1+cpu. The prior pinned Jina, BGE, reranker, KohakuVault and Tantivy compatibility checks remain intact. No system/shared Python modification, model substitution, checkpoint download, or re-embedding was required.

The eight shared RTX 2080 Ti devices are not allocated. GPU permission remains unknown; CPU tests set `CUDA_VISIBLE_DEVICES=''`. CUDA-enabled PyTorch, FP16 execution and GPU memory use are **not validated**. Free VRAM is not authorization, and multiple devices are not treated as a shared memory pool.

## Completed Step 6 and provisional backbone

These are existing exposed-development measurements, not new Linux inference or hidden-test estimates:

| Candidate | Confirmation correctness | Official score | Citation F1 | False abstentions |
|---|---:|---:|---:|---:|
| Repaired WattBot | 4/18 | 0.283333 | 0.333333 | 12 |
| Native PaperQA | 10/18 | 0.594074 | 0.637037 | 2 |
| Native Kohaku | 10/18 | 0.594074 | 0.637037 | 3 |

The predeclared confidence gate does not establish an accuracy winner. **Kohaku remains the provisional engineering backbone**, based on tied accuracy and lower recorded cost/latency. Both native controls and repaired WattBot remain reproducible controls. PaperQA step-limit truncation is not reclassified as a wall-clock timeout.

Existing 26-question answer-head results remain: native 14/26, checked head 15/26, corrected saved-response replay 16/26, score 0.658718 for the latter. The final offline replay reproduces all 26 prior corrected submissions unchanged. These are already-exposed results; no new official accuracy improvement, independent validation, or 90% result is claimed.

## Actually implemented Step 7 mechanisms

### Portable saved checkpoint recovery

[workspace_path](../../../wattbot/common.py) now handles genuine relative Windows checkpoint paths containing backslashes. The first saved-proof replay demonstrated the previous failure on `outputs\research\...`. The fix preserves authenticated metadata and rejects relative traversal, unknown rooted Windows paths and escaping symlinks. Native absolute paths retain their prior behavior. New tests cover both successful migration and confinement failures.

### On-demand original-PDF table evidence

[pdf_tables.py](../../../wattbot/pdf_tables.py) adds bounded, source-hash-checked recovery on a retrieved PDF page. It uses the actual installed `pymupdf.Page.find_tables` interface for geometry and `Page.get_textbox` at those coordinates for original PDF text. Detector text remains separately preserved. It is not a copied or simplified TableRAG/MinerU implementation and does not replace either backbone's retrieval.

The transferred PyMuPDF4LLM snapshot records pin `1200f2aea92939a267eb0dbd7a0701c49b5084c5`. Its `src/helpers/pymupdf_rag.py` invokes native table detection and preserves table/header bounds; `src/helpers/document_layout.py` preserves cell geometry and extracted cell contents. This adapter follows those real public contracts, but does **not** claim exact snapshot/package content parity or reproduction of the complete layout pipeline. No upstream code is copied or extra dependency introduced.

Evidence retains document ID, page, PDF SHA-256, table/header/cell bounds, one-based source-line spans, zero-based cell references, missing/merged-cell markers, external-header status, detector version, extraction methods and explicit uncertainty. Coordinates are unrotated PDF points. Serialized cell text is not falsely called a contiguous verbatim page-text span. Captions and footnotes are not guessed or automatically attached from a nearby region.

Integration is through [Corpus.recover_tables](../../../wattbot/corpus.py), optional `native_packets(..., pdf_tables=True)` and offline `table-evidence`. **The option defaults off.** Native evidence order and the existing frozen answer-contract protocol remain unchanged; no retrieval fusion or new production architecture is introduced.

### Checked cell binding and transcription

[scientific.py](../../../wattbot/scientific.py) retains exact selected cell, column header, row label, geometry, detector quotation and source-text method in each proof. Ragged, missing or changed cell/header bindings fail closed. Categorical facts cannot borrow a term from a different column of the cited row. Collapsed multiline row/value associations and detached decimal separators require original-page review; no number is repaired by rearranging punctuation or guessing.

The original-source review found a concrete detector failure: Algeria's PUE is printed **2.3**, but detector text was `23\n.`; Namibia's printed **2.1** became `21\n.`. Direct original-PDF text at the **same** cell bounds returns `2.3` and `2.1`, without OCR, visual estimation or a hand-coded numeric replacement. Both representations are retained. This validates a source-transcription recovery, **not newly measured answer accuracy**.

## Controlled offline results and limits

- **169 tests pass**, with three existing scorer deprecation warnings. [Full log](./pytest_step7_final.log). `pip check` remains clean; existing EOF whitespace warnings in unrelated fusion/reranking files are not changed.
- Native in-memory/PDF tests exercise real extraction, Decimal conversion, source quotation/geometry, citation serialization, opt-in evidence flow, missing cells, external headers, wrong-column units, categorical borrowing, collapsed rows, detached decimals, tamper failures and native fallback.
- All 26 authenticated paid proofs replay to the same saved submissions; no new inference or gold-answer read occurs. Eight obtain a checked proof; unsupported cases retain their native fallback. This checks no-regression on saved outputs, not fresh model behavior.
- Four genuine saved-native corpus pages are probed. The detector produces **five candidates**, not five certified faithful tables: one author-layout false positive, two collapsed dataset tables, and two Shumba table regions. One page has no native table detected. The false positive is disclosed rather than counted as supporting table retrieval.
- Direct source-cell text fixes the demonstrated decimal transcription, while the collapsed dataset row mappings remain unsafe. Table headers/footnotes/scenario alignment still require semantic/source review; the adapter is not promoted as an accuracy improvement without a controlled ablation.
- Synthetic PDF → table geometry → source-bound proof → Decimal conversion → competition submission succeeds without an LLM. The native-index → saved evidence → saved-proof replay also succeeds. This is **not** a fresh full-corpus model-evaluated PDF-to-answer run.
- Exact numeric chart/figure reading, equation reconstruction, merged/header hierarchy and multi-document semantic sufficiency remain unresolved. No precise figure value is inferred from OCR/captions or visual estimates. Original 64 locked development and 49 frozen validation sets remain untouched.

## Global budget and pricing

| Item | USD |
|---|---:|
| Preserved completed actuals | 0.250566942 |
| Preserved conservative legacy liability | 0.192560432 |
| Total accounted liability | 0.443127374 |
| Remaining operational allowance | **1.356872626** |
| Hard ceiling / operational ceiling | 2.00 / 1.80 |
| Safety reserve | 0.20 |
| **New paid inference** | **0.00** |

The 1,751-call canonical ledger is unchanged. Its `new_*` field labels describe the transferred historical accounting epoch, not new Linux spending. q565 and earlier uncertain liabilities remain carried; no request is retried or reservation erased.

The free model catalog advertises $0.15/$0.60 per million input/output tokens. At those general rates the original 52-call full quota would be $4.313088, which is unaffordable. A 100,000-byte proposal is also unsuitable because the largest real first request is 298,158 bytes. These early conservative findings are retained in [catalog-rate preflight](./answer_contract_linux_preflight.json), not overwritten.

**Provider-specific verification changes the budget conclusion:** [provider preflight](./answer_contract_provider_preflight.json) shows Particle AI at $0.03/$0.25 and Wafer at the original $0.038/$0.50 ceiling, each reporting a 1,048,576-token context and required request parameters. The original worst quota **$1.240891392** therefore fits the verified allowance **if routing actually satisfies the original enforced provider-price caps and all other gates**. Do not raise price caps to the general catalog price, silently change providers/configuration, truncate evidence, or reduce the frozen denominator/attempt count.

Endpoint records omit an explicit per-request fee field; quantization is unknown for one endpoint and `mxfp4` for Wafer. Their implications and any extra charges need a verified dispatch contract before live authorization. Metadata alone does not prove routing availability, scientific fidelity or account credits. The alternative one-attempt/300,000-byte proposal in the final receipt is only a contingency requiring a new predeclared protocol; the existing two-attempt protocol is not modified.

## Remaining acceptance gates and next experiment

Paid execution remains blocked by unconfirmed **Windows single-writer status**, stale source/protocol live authorization, and uncompleted provider fee/routing/fidelity checks. The key itself is no longer a blocker. GPU acceleration separately needs an authorized device and validated CUDA runtime.

After those gates pass, prefer the already-prepared 26-question **answer-contract-only** experiment, retaining its immutable native controls, source evidence, denominator, retention/no-regression rule and prediction freeze before grading. Keep the new table option off in that experiment to avoid confounding answer-contract changes with new evidence. Reserve every physical request through the existing canonical guard and stop on uncertain charges or oversize requests; never retry already-paid work.

Only after that result and source review should a separately predeclared table-recovery ablation be considered. New independent measurements must use permitted, genuinely unexposed material rather than the locked/frozen sets. The current evidence does not establish the aspirational 90% target.

## Reproduction and rollback

From the authoritative project directory:

```bash
CUDA_VISIBLE_DEVICES='' LITELLM_LOCAL_MODEL_COST_MAP=True \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -m pytest -q
.venv/bin/python -m pip check
set +x
. ./.env.openrouter
.venv/bin/python -m wattbot inference-environment
CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
.venv/bin/python -m wattbot table-evidence --doc-id shumba2024 --page 4
```

These commands do not perform paid inference. Verification/probe scripts refuse existing receipt names: use distinct scratch outputs for repeats, not historical overwrites. The new table path is rolled back operationally by leaving `pdf_tables=False`; native controls are unchanged. Review the implementation-only patch and recovery snapshots for any source rollback into a separate directory. Do not use Git reset/clean or overwrite the preserved checkout.
